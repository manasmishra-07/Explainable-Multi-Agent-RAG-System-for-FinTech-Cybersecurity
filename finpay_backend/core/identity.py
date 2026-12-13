from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from .models import FinPayAccount, Wallet, Device, LoginEvent, SecurityEvent, AuditLog
from .restrictions import active_restrictions

User = get_user_model()

class CustomerPermission(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == 'CUSTOMER')

class SOCPermission(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role in ('SOC_ANALYST', 'SOC_ADMIN', 'SYSTEM_ADMIN'))

class RegistrationSerializer(serializers.Serializer):
    username = serializers.RegexField(r'^[a-zA-Z0-9_.-]+$', max_length=100)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128)
    def validate(self, attrs):
        if User.objects.filter(username__iexact=attrs['username']).exists() or User.objects.filter(email__iexact=attrs['email']).exists():
            raise serializers.ValidationError('Username or email is already registered.')
        try: validate_password(attrs['password'], User(username=attrs['username'], email=attrs['email']))
        except ValidationError as error: raise serializers.ValidationError({'password': error.messages})
        return attrs

def profile(user):
    return {'id': user.pk, 'username': user.username, 'email': user.email, 'role': user.role}

def record_login(user, device, ip, success, reason=''):
    LoginEvent.objects.create(user=user, device_id=device, ip_address=ip, success=success, failure_reason=reason)
    if user and user.role == 'CUSTOMER':
        from .events import emit
        emit(user, 'LOGIN_SUCCESS' if success else 'LOGIN_FAILED', device_id=device, ip_address=ip)

class Register(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    def post(self, request):
        data = RegistrationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            user = User.objects.create_user(**data.validated_data, role='CUSTOMER')
            account = FinPayAccount.objects.create(customer=user)
            Wallet.objects.create(account=account)
            Device.objects.create(user=user, device_id='normal-device', trusted=True)
            AuditLog.objects.create(actor=user, action='REGISTER', target=str(user.pk), result='CREATED')
        return Response(profile(user), status=201)

class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)
    portal = serializers.ChoiceField(choices=['customer', 'sentinel'])
    device_id = serializers.ChoiceField(choices=['normal-device', 'new-device'], default='normal-device')
    ip_mode = serializers.ChoiceField(choices=['known', 'new'], default='known')

class Login(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    def post(self, request):
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        name = values['username']
        candidate = User.objects.filter(email__iexact=name).first() if '@' in name else User.objects.filter(username=name).first()
        device = values['device_id']
        ip = '192.0.2.10' if values['ip_mode'] == 'known' else '198.51.100.20'
        user = authenticate(username=candidate.username if candidate else name, password=values['password'])
        if not user:
            if candidate: User.objects.filter(pk=candidate.pk).update(failed_login_count=F('failed_login_count')+1)
            record_login(candidate, device, ip, False, 'INVALID_CREDENTIALS')
            return Response({'code': 'INVALID_CREDENTIALS', 'detail': 'Invalid credentials or inactive account.'}, status=401)
        allowed = user.role == 'CUSTOMER' if values['portal'] == 'customer' else user.role in ('SOC_ANALYST','SOC_ADMIN','SYSTEM_ADMIN')
        if not allowed:
            record_login(user, device, ip, False, 'WRONG_PORTAL')
            return Response({'detail': 'Your role cannot access this application.'}, status=403)
        restrictions = active_restrictions(user)
        restriction = restrictions.filter(restriction_type='LOGIN').first()
        if not restriction:
            restriction = next((r for r in restrictions.filter(restriction_type='DEVICE') if r.metadata.get('device_id') in [device,device+'-'+str(user.pk)]),None)
        if restriction:
            record_login(user, device, ip, False, 'LOGIN_RESTRICTED')
            return Response({'code': 'ACCOUNT_TEMPORARILY_RESTRICTED', 'reason': 'Your account is under security review.', 'expires_at': restriction.expires_at, 'incident_reference': restriction.incident_id}, status=403)
        if user.mfa_required or user.password_reset_required:
            from .verification import challenge
            return challenge(user,device,ip)
        token = RefreshToken.for_user(user)
        token['session_version'] = user.session_version
        token['role'] = user.role
        user.last_login = timezone.now()
        user.failed_login_count = 0
        user.save(update_fields=['last_login','failed_login_count'])
        record_login(user, device, ip, True)
        return Response({'access': str(token.access_token), 'refresh': str(token), 'user': profile(user)})

class Me(APIView):
    def get(self, request): return Response(profile(request.user))

class CustomerIdentity(Me):
    permission_classes = [CustomerPermission]

class SOCIdentity(Me):
    permission_classes = [SOCPermission]

class Refresh(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    def post(self, request):
        try:
            old = RefreshToken(request.data.get('refresh', ''))
            user = User.objects.get(pk=old['user_id'], is_active=True)
            if old.get('session_version') != user.session_version: raise TokenError('Revoked')
            old.blacklist()
            token = RefreshToken.for_user(user)
            token['session_version'], token['role'] = user.session_version, user.role
            return Response({'access': str(token.access_token), 'refresh': str(token)})
        except (TokenError, User.DoesNotExist, KeyError, TypeError):
            return Response({'detail': 'Invalid or revoked refresh token.'}, status=401)

class Logout(APIView):
    def post(self, request):
        try:
            token = RefreshToken(request.data.get('refresh', ''))
            if str(token['user_id']) != str(request.user.pk): return Response(status=403)
            token.blacklist()
        except (TokenError, KeyError, TypeError): return Response({'detail': 'Invalid refresh token.'}, status=400)
        User.objects.filter(pk=request.user.pk).update(session_version=F('session_version')+1)
        AuditLog.objects.create(actor=request.user, action='LOGOUT_ALL_SESSIONS', target=str(request.user.pk), result='REVOKED')
        return Response(status=204)
