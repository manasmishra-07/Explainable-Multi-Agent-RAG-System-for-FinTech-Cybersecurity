from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed

class VersionedAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if validated_token.get('session_version') != user.session_version:
            raise AuthenticationFailed('Session revoked. Sign in again.')
        if user.role=='CUSTOMER':
            from .restrictions import active_restrictions
            if active_restrictions(user).filter(restriction_type='LOGIN').exists():
                raise AuthenticationFailed('Account access is restricted.')
        return user
