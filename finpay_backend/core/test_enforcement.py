import os
import uuid
from unittest.mock import patch
from .tests import IdentityTests
from .models import User, SecurityRestriction, SecurityAction, Beneficiary, Transaction

class EnforcementTests(IdentityTests):
    def setUp(self):
        super().setUp()
        self.admin=User.objects.create_user(username='soc_admin',password=self.password,role='SOC_ADMIN')
        self.environment=patch.dict(os.environ,{'SENTINEL_FINPAY_SERVICE_TOKEN':'test-service-secret'})
        self.environment.start();self.addCleanup(self.environment.stop)
    def action(self,kind='LOGIN_RESTRICTION',**extra):
        return {'action_id':str(uuid.uuid4()),'incident_id':'INC-test','user_id':'FP-LIVE-'+str(self.customer.pk),'action':kind,'approved_by':self.admin.pk,'duration_hours':12,'reason':'Synthetic test',**extra}
    def enforce(self,data):
        return self.client.post('/api/internal/security-actions',data,HTTP_AUTHORIZATION='Bearer test-service-secret')
    def test_service_auth_and_idempotency(self):
        data=self.action()
        self.assertEqual(self.client.post('/api/internal/security-actions',data).status_code,401)
        self.assertEqual(self.enforce(data).status_code,200)
        self.assertEqual(self.enforce(data).status_code,200)
        self.assertEqual(SecurityRestriction.objects.count(),1)
        data['duration_hours']=24
        self.assertEqual(self.enforce(data).status_code,409)
        self.assertEqual(self.login().status_code,403)
    def test_analyst_cannot_approve_high_impact_action(self):
        self.assertEqual(self.enforce(self.action(approved_by=self.analyst.pk)).status_code,403)
        self.assertFalse(SecurityAction.objects.exists())
    def test_transfer_restriction(self):
        beneficiary=Beneficiary.objects.create(customer=self.customer,name='Demo recipient',demo_reference='demo-only')
        self.assertEqual(self.enforce(self.action('TRANSFER_RESTRICTION')).status_code,200)
        token=self.login().data['access']
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+token)
        result=self.client.post('/api/customer/payments',{'beneficiary_id':str(beneficiary.pk),'amount':'100.00'})
        self.assertEqual(result.status_code,403)
        self.assertEqual(result.data['code'],'TRANSFER_RESTRICTED')
    def test_hold_pending_and_reject_completed(self):
        beneficiary=Beneficiary.objects.create(customer=self.customer,name='Demo recipient',demo_reference='demo-only')
        payment=Transaction.objects.create(sender=self.customer,beneficiary=beneficiary,amount=500,status='PENDING')
        self.assertEqual(self.enforce(self.action('HOLD_TRANSACTION',transaction_id=str(payment.pk))).status_code,200)
        payment.refresh_from_db();self.assertEqual(payment.status,'HELD_FOR_REVIEW')
        self.assertEqual(self.enforce(self.action('HOLD_TRANSACTION',transaction_id=str(payment.pk))).status_code,409)
    def test_revoke_sessions(self):
        token=self.login().data['access']
        self.assertEqual(self.enforce(self.action('REVOKE_SESSIONS')).status_code,200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+token)
        self.assertEqual(self.client.get('/api/auth/me').status_code,401)

    def test_verification_actions_revoke_existing_access_and_refresh(self):
        for kind in ['REQUIRE_MFA','RESET_PASSWORD_REQUIRED','RESTRICT_DEVICE']:
            self.customer.mfa_required=False
            self.customer.password_reset_required=False
            self.customer.save(update_fields=['mfa_required','password_reset_required'])
            SecurityRestriction.objects.all().delete()
            self.client.credentials()
            tokens=self.login().data
            extra={'device_id':'normal-device'} if kind=='RESTRICT_DEVICE' else {}
            self.assertEqual(self.enforce(self.action(kind,**extra)).status_code,200)
            self.client.credentials(HTTP_AUTHORIZATION='Bearer '+tokens['access'])
            self.assertEqual(self.client.get('/api/auth/me').status_code,401)
            self.client.credentials()
            self.assertEqual(self.client.post('/api/auth/refresh',{'refresh':tokens['refresh']}).status_code,401)
