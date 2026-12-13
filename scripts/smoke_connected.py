"""Actual HTTP acceptance check. Creates an isolated fictional account; prints no credentials."""
import time
import secrets
from pathlib import Path
from dotenv import dotenv_values
import httpx

def main():
    config=dotenv_values(Path(__file__).resolve().parents[1]/'.env')
    customer=httpx.Client(base_url='http://127.0.0.1:8001',timeout=20)
    soc=httpx.Client(base_url='http://127.0.0.1:8000',timeout=20)
    suffix=secrets.token_hex(4)
    username='acceptance_'+suffix
    password=secrets.token_urlsafe(24)
    def post(client,path,data):
        response=client.post(path,json=data)
        if response.status_code>=400:raise RuntimeError(f'{path}: HTTP {response.status_code}')
        return response.json()
    user=post(customer,'/api/auth/register',{'username':username,'email':username+'@example.test','password':password})
    staff=post(customer,'/api/auth/login',{'username':'socadmin01','password':config['LOCAL_SOC_ADMIN_PASSWORD'],'portal':'sentinel'})
    soc.headers['Authorization']='Bearer '+staff['access']
    for _ in range(5):
        response=customer.post('/api/auth/login',json={'username':username,'password':'incorrect','portal':'customer'})
        assert response.status_code==401
    incident=None
    for _ in range(30):
        response=soc.get('/api/alerts',params={'q':'FP-LIVE-'+str(user['id'])})
        response.raise_for_status()
        items=response.json()['items']
        if items:incident=items[0]['incident_id'];break
        time.sleep(1)
    assert incident,'Event delivery did not produce an alert'
    post(soc,f'/api/incidents/{incident}/investigate',{})
    for _ in range(180):
        report=soc.get(f'/api/incidents/{incident}').json()
        if report['status'] in ['completed','failed']:break
        time.sleep(1)
    assert report['status']=='completed',report.get('error')
    assert len(report['agent_trace'])==5
    if report.get('workflow_version') == 'v4':
        assert report['decision']['scope']=='provisional_security_screening'
        assert report['decision']['attack_confirmed'] is False
        assert report['decision']['human_review_required'] is True
    actions=soc.get(f'/api/incidents/{incident}/actions').json()
    action=next(a for a in actions if a['action']=='LOGIN_RESTRICTION')
    result=post(soc,f"/api/actions/{action['action_id']}/decision",{'decision':'APPROVE'})
    assert result['status']=='APPLIED',result
    result=customer.post('/api/auth/login',json={'username':username,'password':password,'portal':'customer'})
    assert result.status_code==403
    assert result.json()['code']=='ACCOUNT_TEMPORARILY_RESTRICTED'
    print('PASS: PostgreSQL customer -> 5 failures -> HTTP outbox -> Sentinel alert -> 5 agents -> admin approval -> enforced login restriction')
    print('Fictional acceptance account:',username)
    print('Incident:',incident)
    customer.close();soc.close()

if __name__=='__main__':main()
