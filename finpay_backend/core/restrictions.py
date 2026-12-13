from django.db import transaction
from django.utils import timezone
from .models import SecurityRestriction, SecurityAction

def active_restrictions(user):
    now=timezone.now()
    expired=SecurityRestriction.objects.filter(user=user,status='ACTIVE',expires_at__lte=now)
    with transaction.atomic():
        SecurityAction.objects.filter(pk__in=expired.values('action_id'),status='APPLIED').update(status='EXPIRED')
        expired.update(status='EXPIRED')
    return SecurityRestriction.objects.filter(user=user,status='ACTIVE',starts_at__lte=now,expires_at__gt=now)
