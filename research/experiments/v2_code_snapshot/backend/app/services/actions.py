import uuid
import threading
from datetime import datetime, timezone
import httpx
from sqlalchemy import select
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Literal
from backend.app.database.models import ResponseAction, Incident, Audit

class Decision(BaseModel):
    decision: Literal['APPROVE','REJECT']
    duration_hours: Literal[1,6,12,24] = 12

def install_actions(app, settings, authorize):
    router=APIRouter(prefix='/api')
    lock=threading.Lock()

    @router.get('/incidents/{incident_id}/actions')
    def actions(incident_id:str, identity=Depends(authorize)):
        with lock, app.state.sessions.begin() as session:
            incident=session.get(Incident,incident_id)
            if not incident:raise HTTPException(404,'Incident not found')
            rows=list(session.scalars(select(ResponseAction).where(ResponseAction.incident_id==incident_id)))
            report=incident.payload
            for row in rows:
                expires=row.payload.get('enforcement',{}).get('expires_at')
                if row.status=='APPLIED' and expires and datetime.fromisoformat(expires.replace('Z','+00:00'))<=datetime.now(timezone.utc):row.status='EXPIRED'
            if not rows and incident.status=='completed' and report['alert']['user_id'].startswith('FP-LIVE-'):
                threat=report['alert']['alert_type']
                kinds=['MONITOR_ACCOUNT']
                if threat in ['BRUTE_FORCE','CREDENTIAL_STUFFING','ACCOUNT_TAKEOVER']:kinds=['LOGIN_RESTRICTION','REVOKE_SESSIONS','REQUIRE_MFA']
                elif threat in ['SUSPICIOUS_TRANSACTION','RAPID_TRANSFER_BURST']:kinds=['TRANSFER_RESTRICTION','MONITOR_ACCOUNT']
                if threat=='ACCOUNT_TAKEOVER':kinds+=['RESET_PASSWORD_REQUIRED']
                transaction_id=next((e.get('transaction_id') for e in reversed(report.get('events',[])) if e.get('transaction_id') and e.get('user_id')==report['alert']['user_id']),None)
                if transaction_id and threat in ['ACCOUNT_TAKEOVER','SUSPICIOUS_TRANSACTION','RAPID_TRANSFER_BURST']:kinds+=['HOLD_TRANSACTION']
                sources=[s['source_id'] for s in report.get('retrieved_evidence',[]) if s['source_type'] in ['PLAYBOOK','POLICY']]
                for kind in kinds:
                    row=ResponseAction(id=str(uuid.uuid4()),incident_id=incident_id,status='SUGGESTED',payload={'action':kind,'user_id':report['alert']['user_id'],'duration_hours':12,'reason':report.get('assessment',{}).get('explanation','Review correlated security events.'),'evidence':report['alert']['detected_signals'],'source_ids':sources,'suggested_by':'Response policy adapter','created_at':datetime.now(timezone.utc).isoformat()})
                    session.add(row);rows.append(row)
                    if kind=='HOLD_TRANSACTION':row.payload={**row.payload,'transaction_id':transaction_id}
            return [{'action_id':r.id,'incident_id':r.incident_id,'status':r.status,**r.payload} for r in rows]

    @router.post('/actions/{action_id}/decision')
    def decide(action_id:str, body:Decision, identity=Depends(authorize)):
        if identity.get('role') not in ['SOC_ADMIN','SYSTEM_ADMIN']:raise HTTPException(403,'SOC administrator approval required')
        if not settings.sentinel_finpay_service_token.get_secret_value():raise HTTPException(503,'FinPay integration is not configured')
        with lock:
            with app.state.sessions.begin() as session:
                row=session.get(ResponseAction,action_id,with_for_update=True)
                if not row:raise HTTPException(404,'Action not found')
                if row.status in ['APPLIED','REJECTED','EXPIRED']:return {'action_id':row.id,'status':row.status}
                if row.status not in ['SUGGESTED','FAILED']:raise HTTPException(409,'Action is already being processed')
                if body.decision=='REJECT':
                    row.status='REJECTED'
                    row.payload={**row.payload,'rejected_by':identity['id']}
                    session.add(Audit(id=str(uuid.uuid4()),payload={'action':'response_rejected','action_id':row.id,'actor':identity['id']}))
                    return {'action_id':row.id,'status':row.status}
                # Persist the exact request once: retries cannot change approver or enforcement parameters.
                request=row.payload.get('execution_request') or {'action_id':row.id,'incident_id':row.incident_id,'user_id':row.payload['user_id'],'action':row.payload['action'],'duration_hours':body.duration_hours,'reason':row.payload['reason'],'approved_by':identity['id']}
                if row.payload.get('transaction_id'):request={**request,'transaction_id':row.payload['transaction_id']}
                row.status='EXECUTING'
                row.payload={**row.payload,'approved_by':request['approved_by'],'execution_request':request}
                session.add(Audit(id=str(uuid.uuid4()),payload={'action':'response_approved','action_id':row.id,'actor':identity['id']}))
            try:
                result=httpx.post(settings.finpay_identity_url+'/api/internal/security-actions',json=request,headers={'Authorization':'Bearer '+settings.sentinel_finpay_service_token.get_secret_value()},timeout=10)
                result.raise_for_status()
                output=result.json()
                status=output['status']
                if status not in ['APPLIED','EXPIRED']:raise ValueError('Invalid enforcement status')
            except (httpx.HTTPError,ValueError,KeyError):
                status='FAILED';output={'error':'FinPay enforcement was not confirmed. Retry uses the same action ID.'}
            with app.state.sessions.begin() as session:
                row=session.get(ResponseAction,action_id)
                row.status=status;row.payload={**row.payload,'enforcement':output}
                session.add(Audit(id=str(uuid.uuid4()),payload={'action':'response_result','action_id':row.id,'status':status,'actor':identity['id']}))
            return {'action_id':action_id,'status':status,**output}
    app.include_router(router)
