from datetime import timedelta
from django.test import TestCase
from django.contrib import admin
from django.utils import timezone
from rest_framework.test import APIClient
from .models import User, Wallet, SecurityEvent, SecurityAction, SecurityRestriction, AuditLog

class IdentityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = 'Fictional-Test-Password-478!'
        response = self.client.post('/api/auth/register', {'username':'demo_customer','email':'customer@example.test','password':self.password})
        self.assertEqual(response.status_code,201)
        self.customer = User.objects.get(username='demo_customer')
        self.analyst = User.objects.create_user(username='demo_analyst',password=self.password,role='SOC_ANALYST')
    def login(self, username='demo_customer', portal='customer', password=None):
        return self.client.post('/api/auth/login', {'username':username,'password':password or self.password,'portal':portal})
    def test_registration_hash_and_wallet(self):
        self.assertNotEqual(self.customer.password,self.password)
        self.assertTrue(self.customer.check_password(self.password))
        self.assertEqual(Wallet.objects.get(account__customer=self.customer).balance,75000)
        self.assertEqual(self.customer.role,'CUSTOMER')
    def test_role_boundaries(self):
        self.assertEqual(self.login(portal='sentinel').status_code,403)
        self.assertEqual(self.login('demo_analyst','customer').status_code,403)
        result=self.login('demo_analyst','sentinel')
        self.assertEqual(result.status_code,200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+result.data['access'])
        self.assertEqual(self.client.get('/api/auth/soc').status_code,200)
        self.assertEqual(self.client.get('/api/customer/me').status_code,403)
    def test_customer_cannot_use_soc_api(self):
        result=self.login()
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+result.data['access'])
        self.assertEqual(self.client.get('/api/auth/soc').status_code,403)
    def test_failed_login_events(self):
        for _ in range(5): self.assertEqual(self.login(password='wrong').status_code,401)
        self.assertEqual(SecurityEvent.objects.filter(event_type='LOGIN_FAILED').count(),5)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.failed_login_count,5)
    def test_restriction_and_expiry(self):
        action=SecurityAction.objects.create(incident_id='INC-test',user=self.customer,action_type='LOGIN_RESTRICTION',approved_by=self.analyst,reason='Synthetic test')
        restriction=SecurityRestriction.objects.create(user=self.customer,restriction_type='LOGIN',reason='Synthetic test',incident_id='INC-test',action=action,expires_at=timezone.now()+timedelta(hours=12))
        result=self.login()
        self.assertEqual(result.status_code,403)
        self.assertEqual(result.data['code'],'ACCOUNT_TEMPORARILY_RESTRICTED')
        restriction.expires_at=timezone.now()-timedelta(seconds=1)
        restriction.save()
        self.assertEqual(self.login().status_code,200)
    def test_logout_revokes_access_and_refresh(self):
        result=self.login().data
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+result['access'])
        self.assertEqual(self.client.post('/api/auth/logout',{'refresh':result['refresh']}).status_code,204)
        self.assertEqual(self.client.get('/api/auth/me').status_code,401)
        self.client.credentials()
        self.assertEqual(self.client.post('/api/auth/refresh',{'refresh':result['refresh']}).status_code,401)
    def test_refresh_rotation(self):
        result=self.login().data
        self.assertEqual(self.client.post('/api/auth/refresh',{'refresh':result['refresh']}).status_code,200)
        self.assertEqual(self.client.post('/api/auth/refresh',{'refresh':result['refresh']}).status_code,401)
    def test_inactive_user_and_admin_registration(self):
        self.customer.is_active=False
        self.customer.save()
        self.assertEqual(self.login().status_code,401)
        for model in [User,SecurityEvent,SecurityAction,SecurityRestriction,AuditLog]: self.assertIn(model,admin.site._registry)
