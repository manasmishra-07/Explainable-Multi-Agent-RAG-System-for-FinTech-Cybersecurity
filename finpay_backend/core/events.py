import os
from datetime import timedelta
import httpx
from django.db import transaction
from django.utils import timezone
from .models import SecurityEvent, Device

def emit(user, event_type, device_id='normal-device', ip_address='192.0.2.10', amount=None, transaction_id=None, beneficiary=None, extra=None):
    device = Device.objects.filter(user=user, device_id=device_id).first()
    features = {'is_new_device': not device or not device.trusted,
                'is_new_ip': ip_address != '192.0.2.10',
                'normal_transaction_mean': float(user.account.normal_transaction_mean)}
    if beneficiary:
        features.update(is_new_beneficiary=not beneficiary.trusted, beneficiary_age_days=(timezone.now()-beneficiary.created_at).total_seconds()/86400)
    features.update(extra or {})
    event = SecurityEvent.objects.create(user=user, event_type=event_type)
    event.payload = {'event_id':str(event.pk), 'timestamp':event.timestamp.isoformat(), 'source':'FINPAY_INTERACTIVE',
                     'event_type':'LOGIN_FAILURE' if event_type=='LOGIN_FAILED' else event_type,
                     'user_id':'FP-LIVE-'+str(user.pk), 'device_id':device_id+'-'+str(user.pk),
                     'ip_address':ip_address, 'amount':float(amount) if amount is not None else None,
                     'transaction_id':str(transaction_id) if transaction_id else None, 'features':features}
    event.save(update_fields=['payload'])
    return event

def deliver_pending(limit=100):
    """Persist before delivery; receiver deduplicates stable event IDs. Retry via command."""
    token=os.environ.get('FINPAY_SENTINEL_SERVICE_TOKEN','')
    if not token: return {'delivered':0, 'error':'Service token is not configured'}
    count=0
    for event in SecurityEvent.objects.filter(delivery_status='PENDING').order_by('timestamp')[:limit]:
        try:
            response=httpx.post(os.environ.get('FINPAY_SENTINEL_URL','http://127.0.0.1:8000')+'/api/integrations/finpay/events',json={'events':[event.payload]},headers={'Authorization':'Bearer '+token},timeout=5)
            response.raise_for_status()
        except httpx.HTTPError as error:
            event.delivery_attempts+=1
            event.last_delivery_error=type(error).__name__
            event.save(update_fields=['delivery_attempts','last_delivery_error'])
            break
        event.delivery_status='DELIVERED'
        event.delivered_at=timezone.now()
        event.delivery_attempts+=1
        event.last_delivery_error=''
        event.save(update_fields=['delivery_status','delivered_at','delivery_attempts','last_delivery_error'])
        count+=1
    return {'delivered':count}
