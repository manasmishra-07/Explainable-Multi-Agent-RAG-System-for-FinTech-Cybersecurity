import os
import tempfile
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from django.test import TransactionTestCase
from rest_framework.test import APIClient
from backend.app.main import create_app
from backend.app.config.settings import Settings
from backend.app.rag.retriever import KnowledgeIndex
from finpay_backend.core.models import User, SecurityRestriction, SecurityAction
from finpay_backend.core.events import deliver_pending

class ClosedLoopTest(TransactionTestCase):
    def test_wrong_password_to_approved_login_restriction(self):
        customer=APIClient();admin=APIClient()
        password='Synthetic-Integration-Password-52!'
        self.assertEqual(customer.post('/api/auth/register',{'username':'closedloop','email':'loop@example.test','password':password}).status_code,201)
        operator=User.objects.create_user(username='socoperator',password=password,role='SOC_ADMIN')
        signed=admin.post('/api/auth/login',{'username':'socoperator','password':password,'portal':'sentinel'})
        headers={'Authorization':'Bearer '+signed.data['access']}
        for _ in range(5):
            self.assertEqual(customer.post('/api/auth/login',{'username':'closedloop','password':'wrong','portal':'customer'}).status_code,401)
        with tempfile.TemporaryDirectory() as tmp:
            settings=Settings(_env_file=None,database_url='sqlite:///'+tmp+'/soc.db',auth_provider='django',finpay_sentinel_service_token='event-secret',sentinel_finpay_service_token='action-secret')
            index=KnowledgeIndex(settings,memory=True)
            try:
                with TestClient(create_app(settings,index)) as sentinel:
                    def get_identity(url,headers,**kwargs):
                        result=admin.get('/api/auth/soc',HTTP_AUTHORIZATION=headers['Authorization'])
                        return httpx.Response(result.status_code,json=result.data,request=httpx.Request('GET',url))
                    def post_api(url,json,headers,**kwargs):
                        if url.endswith('/api/integrations/finpay/events'):
                            result=sentinel.post('/api/integrations/finpay/events',json=json,headers=headers)
                            return httpx.Response(result.status_code,json=result.json(),request=httpx.Request('POST',url))
                        result=admin.post('/api/internal/security-actions',json,format='json',HTTP_AUTHORIZATION=headers['Authorization'])
                        return httpx.Response(result.status_code,content=result.content,request=httpx.Request('POST',url))
                    with patch.dict(os.environ,{'FINPAY_SENTINEL_SERVICE_TOKEN':'event-secret','SENTINEL_FINPAY_SERVICE_TOKEN':'action-secret'}),patch('httpx.post',side_effect=post_api),patch('httpx.get',side_effect=get_identity):
                        self.assertEqual(deliver_pending()['delivered'],5)
                        alerts=sentinel.get('/api/alerts',headers=headers).json()['items']
                        self.assertTrue(alerts)
                        iid=alerts[0]['incident_id']
                        self.assertEqual(sentinel.post('/api/incidents/'+iid+'/investigate',headers=headers).status_code,202)
                        report=sentinel.get('/api/incidents/'+iid,headers=headers).json()
                        self.assertEqual(report['status'],'completed')
                        self.assertEqual(len(report['agent_trace']),5)
                        options=sentinel.get('/api/incidents/'+iid+'/actions',headers=headers).json()
                        action=next(a for a in options if a['action']=='LOGIN_RESTRICTION')
                        self.assertFalse(SecurityRestriction.objects.exists())
                        result=sentinel.post('/api/actions/'+action['action_id']+'/decision',json={'decision':'APPROVE'},headers=headers)
                        self.assertEqual(result.json()['status'],'APPLIED',result.text)
                        self.assertEqual(SecurityAction.objects.get().approved_by,operator)
                        rejected=customer.post('/api/auth/login',{'username':'closedloop','password':password,'portal':'customer'})
                        self.assertEqual(rejected.status_code,403)
                        self.assertEqual(rejected.data['code'],'ACCOUNT_TEMPORARILY_RESTRICTED')
            finally:index.close()
