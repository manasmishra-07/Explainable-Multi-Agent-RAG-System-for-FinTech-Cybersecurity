from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User,SecurityEvent
from backend.app.schemas.events import SecurityEvent as ObservedEvent
from backend.app.detection.rule_engine import RuleEngine

class ScenarioTests(TestCase):
    def setUp(self):
        self.client=APIClient()
        self.admin=User.objects.create_user(username='operator',role='SOC_ADMIN')
        token=RefreshToken.for_user(self.admin);token['session_version']=0
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+str(token.access_token))
    def test_takeover_and_safe_scenarios(self):
        for name,threat in [('Account Takeover','ACCOUNT_TAKEOVER'),('Brute Force Attack','BRUTE_FORCE'),('Data Access Anomaly','DATA_ACCESS_ANOMALY'),('False Positive Example','SUSPICIOUS_TRANSACTION')]:
            result=self.client.post('/api/developer/scenarios',{'name':name})
            self.assertEqual(result.status_code,201,result.data)
            rows=[ObservedEvent.model_validate(e.payload) for e in SecurityEvent.objects.all() if e.payload.get('scenario_id')==str(result.data['id'])]
            alert=RuleEngine().detect(rows)
            self.assertEqual(alert['alert_type'],threat)
            if name=='Account Takeover':self.assertEqual(alert['severity'],'CRITICAL')
            if name=='False Positive Example':self.assertLess(alert['risk_score'],50)
    def test_customer_cannot_generate_scenarios(self):
        user=User.objects.create_user(username='customer',role='CUSTOMER')
        token=RefreshToken.for_user(user);token['session_version']=0
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+str(token.access_token))
        self.assertEqual(self.client.post('/api/developer/scenarios',{'name':'Brute Force Attack'}).status_code,403)
