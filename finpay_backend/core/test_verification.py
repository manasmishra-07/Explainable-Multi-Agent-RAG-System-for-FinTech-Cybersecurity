from django.test import override_settings
from .tests import IdentityTests
from .models import SecurityEvent

class VerificationTests(IdentityTests):
    @override_settings(DEMO_MODE=True)
    def test_mfa_requires_correct_single_use_challenge(self):
        self.customer.mfa_required=True;self.customer.save()
        challenge=self.login().data
        self.assertEqual(challenge['code'],'VERIFICATION_REQUIRED')
        result=self.client.post('/api/auth/verify',{'challenge_id':challenge['challenge_id'],'otp':'wrong'})
        self.assertEqual(result.status_code,400)
        self.assertTrue(SecurityEvent.objects.filter(event_type='MFA_FAILURE').exists())
        result=self.client.post('/api/auth/verify',{'challenge_id':challenge['challenge_id'],'otp':challenge['test_otp']})
        self.assertEqual(result.status_code,200)
        self.assertIn('access',result.data)
        self.assertEqual(self.client.post('/api/auth/verify',{'challenge_id':challenge['challenge_id'],'otp':challenge['test_otp']}).status_code,400)
    @override_settings(DEMO_MODE=False)
    def test_no_visible_otp_outside_sandbox(self):
        self.customer.mfa_required=True;self.customer.save()
        result=self.login()
        self.assertEqual(result.status_code,503)
        self.assertNotIn('test_otp',result.data)
