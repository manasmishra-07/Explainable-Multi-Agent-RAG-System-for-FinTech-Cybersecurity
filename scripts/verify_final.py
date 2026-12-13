"""Audit completed predictions and the running local stack; never print secrets.

Creates one fictional payment account and an ordinary 100-unit test payment.
Requires the existing local services and SOC admin credential in .env.
"""
import json
import argparse
import secrets
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import httpx
from dotenv import dotenv_values
from backend.app.config.settings import ROOT
from scripts.evaluate_v3 import metrics, classify


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--incident-id',required=True,help='Completed live incident from smoke_connected')
    args=parser.parse_args()
    folder=ROOT/'research/results/v3'
    summary=json.loads((folder/'summary.json').read_text())
    records=[json.loads(line) for line in (folder/'predictions.jsonl').read_text().splitlines()]
    assert summary['state']=='complete'
    assert len(records)==768
    assert len({(r['domain'],r['architecture'],r['event_id']) for r in records})==768
    diagnoses={}
    for domain,architectures in summary['datasets'].items():
        diagnoses[domain]={}
        for name,saved in architectures.items():
            rows=[r for r in records if r['domain']==domain and r['architecture']==name]
            assert len(rows)==64 and all(r['status']=='ok' for r in rows)
            assert Counter(r['actual'] for r in rows)=={'SAFE':32,'RISKY':32}
            assert all(classify(name,r['result'])==r['prediction'] for r in rows)
            assert metrics(rows,64)==saved
            if name=='Multi-Agent RAG':
                reasons=Counter()
                for r in rows:
                    result=r['result']
                    assert [t['agent'] for t in result['agent_trace']]==['detection','enrichment','investigation','risk','response']
                    assert all(t['status']=='completed' for t in result['agent_trace'])
                    if r['prediction']=='ABSTAIN':
                        decision=result['decision']
                        if decision['llm_label']=='ABSTAIN':reasons['llm_insufficient_evidence']+=1
                        if decision['specialist_agreement'] is False:reasons['specialist_llm_disagreement']+=1
                        if result['assessment']['unsupported_claims']:reasons['invalid_citations']+=1
                        if not result['investigation']['claims']:reasons['missing_claims']+=1
                diagnoses[domain]=dict(reasons)
    evidence={'at':datetime.now(timezone.utc).isoformat(),'prediction_audit':'PASS: 768 unique outputs, 64 per configuration/domain; metrics recomputed exactly','review_diagnostics':diagnoses,'http':{}}
    config=dotenv_values(ROOT/'.env')
    with httpx.Client(timeout=30) as client:
        for label,url in {'soc_ready':'http://127.0.0.1:8000/api/health/ready','soc_docs':'http://127.0.0.1:8000/docs','django_admin':'http://127.0.0.1:8001/admin/login/','django_admin_css':'http://127.0.0.1:8001/static/admin/css/base.css','soc_frontend':'http://127.0.0.1:5175/','finpay_frontend':'http://127.0.0.1:5176/'}.items():
            response=client.get(url);response.raise_for_status();evidence['http'][label]=response.status_code
        staff=client.post('http://127.0.0.1:8001/api/auth/login',json={'username':'socadmin01','password':config['LOCAL_SOC_ADMIN_PASSWORD'],'portal':'sentinel'})
        staff.raise_for_status();headers={'Authorization':'Bearer '+staff.json()['access']}
        for route in ['/api/overview','/api/alerts','/api/knowledge/search?q=failed+login','/api/knowledge/mitre','/api/evaluation/external_v3']:
            response=client.get('http://127.0.0.1:8000'+route,headers=headers);response.raise_for_status()
            evidence['http'][route]=response.status_code
            if route.endswith('external_v3'):assert response.json()['live']['state']=='complete'
        response=client.get('http://127.0.0.1:8000/api/incidents/'+args.incident_id,headers=headers)
        response.raise_for_status();incident=response.json()
        assert incident['status']=='completed' and incident['mode']=='live'
        assert len(incident['usage'])==2 and len(incident['agent_trace'])==5
        evidence['live_acceptance']={'incident_id':incident['incident_id'],'mode':incident['mode'],'llm_calls':len(incident['usage']),'stages':len(incident['agent_trace'])}
        username='payment_check_'+secrets.token_hex(4);password=secrets.token_urlsafe(24)
        response=client.post('http://127.0.0.1:8001/api/auth/register',json={'username':username,'email':username+'@example.test','password':password});response.raise_for_status()
        response=client.post('http://127.0.0.1:8001/api/auth/login',json={'username':username,'password':password,'portal':'customer'});response.raise_for_status()
        customer={'Authorization':'Bearer '+response.json()['access']}
        base='http://127.0.0.1:8001/api/customer/'
        before=client.get(base+'dashboard',headers=customer);before.raise_for_status()
        beneficiary=client.post(base+'beneficiaries',headers=customer,json={'name':'Local acceptance recipient','demo_reference':'TEST-ONLY'});beneficiary.raise_for_status()
        payment=client.post(base+'payments',headers=customer,json={'beneficiary_id':beneficiary.json()['id'],'amount':'100.00','description':'Final local acceptance check'});payment.raise_for_status()
        assert payment.json()['status']=='COMPLETED'
        after=client.get(base+'dashboard',headers=customer);after.raise_for_status()
        assert Decimal(str(before.json()['balance']))-Decimal(str(after.json()['balance']))==Decimal('100')
        assert client.get('http://127.0.0.1:8000/api/overview',headers=customer).status_code==403
        evidence['payment_acceptance']={'account':username,'status':'COMPLETED','balance_delta':'100.00','customer_denied_soc':True}
    (folder/'final_verification.json').write_text(json.dumps(evidence,indent=2))
    print(json.dumps(evidence,indent=2))


if __name__=='__main__':main()
