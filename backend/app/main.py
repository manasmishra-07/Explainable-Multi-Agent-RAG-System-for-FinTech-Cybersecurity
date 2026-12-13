import json
import secrets
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Header, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from backend.app.config.settings import ROOT, Settings
from backend.app.database.models import connect, Incident, Alert, Feedback, Audit, ResponseAction
from backend.app.schemas.events import SecurityEvent
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.app.services.soc import SOCService


class EventBatch(BaseModel):
    events: list[SecurityEvent] = Field(min_length=1, max_length=5000)


class FeedbackRequest(BaseModel):
    incident_id: str
    verdict: Literal['confirmed', 'false_positive', 'needs_review']
    note: str = Field(default='', max_length=2000)


def create_app(settings=None, index=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine, sessions = connect(settings.database_url)
        knowledge = index or KnowledgeIndex(settings)
        knowledge.index(load_documents())
        app.state.engine, app.state.sessions, app.state.index = engine, sessions, knowledge
        app.state.soc = SOCService(settings, sessions, knowledge)
        with sessions.begin() as session:
            for action in session.scalars(select(ResponseAction).where(ResponseAction.status == 'EXECUTING')).all():
                action.status = 'FAILED'
                action.payload = {**action.payload, 'recovery_note': 'Interrupted delivery. Retry reuses the saved action ID.'}
            for row in session.scalars(select(Incident).where(Incident.status == 'running')).all():
                row.status = 'failed'
                row.payload = {**row.payload, 'error': 'Service restarted during investigation; retry is available.'}
        yield
        if index is None: knowledge.close()
        engine.dispose()

    app = FastAPI(title='FinPay SOC', version='1.0.0', lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=['GET', 'POST'], allow_headers=['Authorization', 'Content-Type'])

    def authorize(authorization: str = Header(default='')):
        if settings.auth_provider == 'django':
            from backend.app.services.identity import verify_soc
            return verify_soc(settings, authorization)
        if not secrets.compare_digest(authorization, 'Bearer ' + settings.analyst_token.get_secret_value()):
            raise HTTPException(401, 'Analyst token required')
        return {'id': 'legacy', 'role': 'LEGACY'}

    auth = [Depends(authorize)]
    from backend.app.services.actions import install_actions
    install_actions(app, settings, authorize)

    def authorize_finpay(authorization: str = Header(default='')):
        token = settings.finpay_sentinel_service_token.get_secret_value()
        if not token or not secrets.compare_digest(authorization, 'Bearer ' + token):
            raise HTTPException(401, 'FinPay service authentication required')

    @app.post('/api/integrations/finpay/events', dependencies=[Depends(authorize_finpay)])
    def ingest_finpay(batch: EventBatch):
        if any(e.source != 'FINPAY_INTERACTIVE' or not e.user_id.startswith('FP-LIVE-') for e in batch.events):
            raise HTTPException(422, 'Only interactive FinPay sandbox events are accepted')
        try: return app.state.soc.ingest(batch.events)
        except ValueError as exc: raise HTTPException(409, str(exc))

    @app.get('/api/health')
    def health():
        return {'status': 'ok', 'service': 'finpay-soc', 'response_execution': False, 'mode': settings.app_mode}

    @app.get('/api/health/ready')
    def ready():
        try:
            with app.state.engine.connect() as connection: connection.execute(text('SELECT 1'))
            app.state.index.client.get_collections()
        except Exception: raise HTTPException(503, 'Database or Qdrant unavailable')
        return {'status': 'ready', 'retrieval_mode': app.state.index.mode}

    @app.get('/api/settings', dependencies=auth)
    def config():
        return {'mode': settings.app_mode, 'workflow_version': settings.workflow_version, 'retrieval_mode': app.state.index.mode, 'provider': settings.llm_provider, 'model': settings.llm_model or None, 'response_execution': False, 'confidence': 'qualitative', 'environment': 'FinPay simulation'}

    @app.post('/api/events', dependencies=auth)
    def ingest(batch: EventBatch):
        try: return app.state.soc.ingest(batch.events)
        except ValueError as exc: raise HTTPException(409, str(exc))

    @app.get('/api/alerts', dependencies=auth)
    def alerts(q: str = '', severity: str = '', status: str = '', page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), sort: Literal['timestamp', 'risk_score'] = 'timestamp'):
        with app.state.sessions() as session: rows = [r.payload for r in session.scalars(select(Alert)).all()]
        rows = [r for r in rows if (not severity or r['severity'] == severity) and (not status or r['status'] == status) and q.lower() in json.dumps(r).lower()]
        rows.sort(key=lambda r: r[sort], reverse=True)
        return {'items': rows[(page-1)*page_size:page*page_size], 'total': len(rows), 'page': page}

    @app.get('/api/alerts/{alert_id}', dependencies=auth)
    def alert(alert_id: str):
        with app.state.sessions() as session:
            row = session.get(Alert, alert_id)
            if not row: raise HTTPException(404, 'Alert not found')
            return row.payload

    @app.get('/api/incidents', dependencies=auth)
    def incidents():
        with app.state.sessions() as session:
            return [{'incident_id': r.id, 'status': r.status, 'alert': r.payload['alert'], 'mode': r.payload.get('mode'), 'agent_trace': r.payload.get('agent_trace', [])} for r in session.scalars(select(Incident)).all()]

    def get_incident(incident_id):
        with app.state.sessions() as session:
            row = session.get(Incident, incident_id)
            if not row: raise HTTPException(404, 'Incident not found')
            return {**row.payload, 'incident_id': row.id, 'status': row.status}

    @app.get('/api/incidents/{incident_id}', dependencies=auth)
    def incident(incident_id: str): return get_incident(incident_id)

    @app.get('/api/incidents/{incident_id}/progress', dependencies=auth)
    def progress(incident_id: str):
        row = get_incident(incident_id)
        return {key: row.get(key) for key in ['status', 'current_agent', 'current_agent_status', 'agent_trace', 'error']}

    @app.get('/api/incidents/{incident_id}/timeline', dependencies=auth)
    def timeline(incident_id: str): return get_incident(incident_id)['events']

    @app.get('/api/incidents/{incident_id}/evidence', dependencies=auth)
    def evidence(incident_id: str): return get_incident(incident_id).get('retrieved_evidence', [])

    @app.get('/api/incidents/{incident_id}/recommendations', dependencies=auth)
    def recommendations(incident_id: str): return get_incident(incident_id).get('recommendations', [])

    @app.post('/api/incidents/{incident_id}/investigate', status_code=202, dependencies=auth)
    def investigate(incident_id: str, tasks: BackgroundTasks):
        try: reserved = app.state.soc.reserve(incident_id)
        except KeyError: raise HTTPException(404, 'Incident not found')
        if not reserved: raise HTTPException(409, 'Investigation already running')
        tasks.add_task(app.state.soc.investigate, incident_id)
        return {'incident_id': incident_id, 'status': 'running'}

    @app.get('/api/knowledge/search', dependencies=auth)
    def search(q: str = Query(min_length=1, max_length=500), source_type: str = '', limit: int = Query(8, ge=1, le=25)):
        return app.state.index.search(q, limit, [source_type] if source_type else None)

    @app.post('/api/feedback', dependencies=auth)
    def feedback(body: FeedbackRequest):
        get_incident(body.incident_id)
        fid = str(uuid.uuid4())
        with app.state.sessions.begin() as session:
            session.add(Feedback(id=fid, incident_id=body.incident_id, payload=body.model_dump()))
            session.add(Audit(id=str(uuid.uuid4()), payload={'action': 'analyst_feedback', 'feedback_id': fid, **body.model_dump()}))
        return {'id': fid, 'saved': True}

    @app.get('/api/knowledge/mitre', dependencies=auth)
    def mitre_catalog():
        with app.state.sessions() as session:
            rows = session.scalars(select(Incident).where(Incident.status == 'completed')).all()
        result = []
        for document in load_documents():
            if document['source_type'] != 'MITRE':
                continue
            mapped = [row.id for row in rows if any(
                mapping['technique_id'] == document['source_id']
                for mapping in (row.payload.get('assessment') or {}).get('mitre_mapping', []))]
            result.append({**document, 'mapped_incidents': mapped})
        return result

    @app.get('/api/overview', dependencies=auth)
    def overview():
        with app.state.sessions() as session:
            alerts_ = [r.payload for r in session.scalars(select(Alert)).all()]
            incidents_ = session.scalars(select(Incident)).all()
        completed = [r for r in incidents_ if r.status == 'completed']
        duration = [sum(t['duration_ms'] for t in r.payload.get('agent_trace', [])) for r in completed]
        return {'severity': dict(Counter(a['severity'] for a in alerts_)), 'threats': dict(Counter(a['alert_type'] for a in alerts_)), 'sources': dict(Counter(s for a in alerts_ for s in a['source'])), 'trend': dict(sorted(Counter(a['timestamp'][:10] for a in alerts_).items())), 'active_incidents': sum(r.status != 'completed' for r in incidents_), 'completed_investigations': len(completed), 'average_investigation_ms': sum(duration)/len(duration) if duration else None, 'total_alerts': len(alerts_)}

    @app.get('/api/evaluation/{section}', dependencies=auth)
    def evaluation(section: str):
        if section == 'external_v4':
            root = ROOT / 'research/results/v4'
            return {phase: json.loads((root / phase / 'summary.json').read_text(encoding='utf-8')) if (root / phase / 'summary.json').exists() else None for phase in ('development', 'test')}
        if section == 'external_v3':
            models = {}
            for domain in ('paysim', 'cicids2017'):
                path = ROOT / 'research/models/v3' / domain / 'benchmark.json'
                if path.exists(): models[domain] = json.loads(path.read_text(encoding='utf-8'))
            path = ROOT / 'research/results/v3/summary.json'
            return {'classical': models, 'live': json.loads(path.read_text(encoding='utf-8')) if path.exists() else None}
        if section == 'external_v2':
            runs, specialists = [], []
            for domain in ('paysim', 'cicids2017'):
                path = ROOT / 'research/results/v2' / domain / 'summary.json'
                if path.exists():
                    runs.append(json.loads(path.read_text(encoding='utf-8')))
                metrics = ROOT / 'research/models/v2' / domain / 'test_metrics.json'
                if metrics.exists():
                    specialists.append({'domain': domain, **json.loads(metrics.read_text(encoding='utf-8'))})
            return {'runs': runs, 'specialist_tests': specialists}
        if section == 'external':
            root = ROOT / 'research/results/external'
            runs = []
            for name in ('paysim_20261201', 'cic_ddos_live_20261201'):
                path = root / name / 'summary.json'
                if path.exists():
                    runs.append({'run_id': name, **json.loads(path.read_text(encoding='utf-8'))})
            return {'runs': runs}
        names = {'summary': 'summary.json', 'detection': 'detection_results.json', 'retrieval': 'rag_results.json', 'research': 'architecture_comparison.json'}
        if section not in names: raise HTTPException(404, 'Unknown evaluation section')
        path = ROOT / 'research/results' / names[section]
        if not path.exists(): return {'status': 'not_run', 'message': 'Run python -m scripts.evaluate to generate measured results.'}
        return json.loads(path.read_text(encoding='utf-8'))

    return app


app = create_app()
