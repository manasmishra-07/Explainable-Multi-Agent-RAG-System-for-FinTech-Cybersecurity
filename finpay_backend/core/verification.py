import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from .models import VerificationChallenge, User
from .restrictions import active_restrictions

def challenge(user,device,ip):
    # Visible codes are strictly confined to the fictional research environment.
    if not settings.DEMO_MODE:return Response({'detail':'Verification provider is not configured.'},status=503)
    code=str(secrets.randbelow(1000000)).zfill(6)
    row=VerificationChallenge.objects.create(user=user,code_hash=make_password(code),expires_at=timezone.now()+timedelta(minutes=5),session_version=user.session_version,context={'device':device,'ip':ip})
    return Response({'code':'VERIFICATION_REQUIRED','challenge_id':str(row.pk),'test_otp':code,'password_reset_required':user.password_reset_required})

class Verify(APIView):
    permission_classes=[AllowAny]
    authentication_classes=[]
    def post(self,request):
        from .identity import profile, record_login
        from .events import emit
        try:
            with transaction.atomic():
                row=VerificationChallenge.objects.select_for_update().filter(pk=request.data.get('challenge_id')).first()
                if not row or row.used or row.attempts>=5 or row.expires_at<=timezone.now():return Response({'detail':'Invalid or expired verification.'},status=400)
                user=User.objects.select_for_update().get(pk=row.user_id)
                if not user.is_active or row.session_version!=user.session_version or active_restrictions(user).filter(restriction_type='LOGIN').exists():return Response({'detail':'Account access is restricted.'},status=403)
                device=row.context.get('device','')
                if any(r.metadata.get('device_id') in [device,device+'-'+str(user.pk)] for r in active_restrictions(user).filter(restriction_type='DEVICE')):
                    return Response({'detail':'This device is restricted.'},status=403)
                row.attempts+=1;row.save(update_fields=['attempts'])
                if not check_password(str(request.data.get('otp','')),row.code_hash):
                    emit(user,'MFA_FAILURE');return Response({'detail':'Incorrect verification code.'},status=400)
                if user.password_reset_required:
                    password=request.data.get('new_password','')
                    try:validate_password(password,user)
                    except ValidationError as error:return Response({'detail':' '.join(error.messages)},status=400)
                    user.set_password(password);user.password_reset_required=False
                    user.session_version+=1
                user.last_login=timezone.now();user.failed_login_count=0;user.save()
                row.used=True;row.save(update_fields=['used'])
                emit(user,'MFA_SUCCESS',extra={'mfa_result':'PASS'})
                record_login(user,row.context['device'],row.context['ip'],True)
                tokens=RefreshToken.for_user(user);tokens['session_version']=user.session_version;tokens['role']=user.role
                return Response({'access':str(tokens.access_token),'refresh':str(tokens),'user':profile(user)})
        except (ValueError,ValidationError):return Response({'detail':'Invalid challenge identifier.'},status=400)
