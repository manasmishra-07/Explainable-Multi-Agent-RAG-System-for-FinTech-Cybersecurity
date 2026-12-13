import os
import secrets
from datetime import timedelta
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import User, SecurityAction, SecurityRestriction, Transaction, AuditLog

class ActionInput(serializers.Serializer):
    action_id=serializers.UUIDField()
    incident_id=serializers.RegexField(r'^INC-[A-Za-z0-9-]+$',max_length=100)
    user_id=serializers.RegexField(r'^FP-LIVE-[0-9]+$')
    action=serializers.ChoiceField(choices=['LOGIN_RESTRICTION','TRANSFER_RESTRICTION','REVOKE_SESSIONS','REQUIRE_MFA','RESET_PASSWORD_REQUIRED','HOLD_TRANSACTION','RESTRICT_DEVICE','MONITOR_ACCOUNT','ESCALATE_INCIDENT','MARK_FALSE_POSITIVE','NO_ACTION'])
    duration_hours=serializers.ChoiceField(choices=[1,6,12,24],default=12)
    reason=serializers.CharField(max_length=2000)
    approved_by=serializers.IntegerField(min_value=1)
    transaction_id=serializers.UUIDField(required=False)
    device_id=serializers.CharField(max_length=100,required=False)
    def validate(self,attrs):
        if attrs['action']=='HOLD_TRANSACTION' and not attrs.get('transaction_id'):raise serializers.ValidationError('Transaction ID required.')
        if attrs['action']=='RESTRICT_DEVICE' and not attrs.get('device_id'):raise serializers.ValidationError('Device ID required.')
        return attrs

class Enforce(APIView):
    permission_classes=[AllowAny]
    authentication_classes=[]
    def post(self,request):
        expected=os.environ.get('SENTINEL_FINPAY_SERVICE_TOKEN','')
        if not expected or not secrets.compare_digest(request.headers.get('Authorization',''),'Bearer '+expected):
            AuditLog.objects.create(action='ACTION_REQUEST',target='internal-api',result='UNAUTHORIZED')
            return Response(status=401)
        data=ActionInput(data=request.data)
        if not data.is_valid():
            AuditLog.objects.create(action='ACTION_REQUEST',target='internal-api',result='INVALID_SCHEMA')
            return Response(data.errors,status=400)
        values=data.validated_data
        # Canonical JSON includes every field; reusing an ID with a changed target is rejected.
        payload={key:str(value) for key,value in values.items()}
        with transaction.atomic():
            user=User.objects.select_for_update().filter(pk=int(values['user_id'].split('-')[-1]),role='CUSTOMER').first()
            approver=User.objects.filter(pk=values['approved_by'],is_active=True,role__in=['SOC_ADMIN','SYSTEM_ADMIN']).first()
            if not user or not approver:
                AuditLog.objects.create(action='ACTION_REQUEST',target=values['user_id'],result='FORBIDDEN')
                return Response({'detail':'Customer or authorized approving administrator not found.'},status=403)
            previous=SecurityAction.objects.filter(pk=values['action_id']).first()
            if previous:
                if previous.request_payload!=payload:return Response({'detail':'Action ID already has different contents.'},status=409)
                return Response({'action_id':previous.pk,'status':previous.status,'expires_at':previous.expires_at})
            payment=None
            if values['action']=='HOLD_TRANSACTION':
                payment=Transaction.objects.select_for_update().filter(pk=values['transaction_id'],sender=user,status='PENDING').first()
                if not payment:return Response({'detail':'Only this customer’s pending transactions can be held.'},status=409)
            expires=timezone.now()+timedelta(hours=int(values['duration_hours']))
            action=SecurityAction.objects.create(id=values['action_id'],incident_id=values['incident_id'],user=user,action_type=values['action'],approved_by=approver,reason=values['reason'],request_payload=payload,status='EXECUTING')
            kind={'LOGIN_RESTRICTION':'LOGIN','TRANSFER_RESTRICTION':'TRANSFER','RESTRICT_DEVICE':'DEVICE'}.get(values['action'])
            if kind:
                SecurityRestriction.objects.create(user=user,restriction_type=kind,reason=values['reason'],incident_id=values['incident_id'],action=action,expires_at=expires,metadata={'device_id':values.get('device_id','')})
                action.expires_at=expires
            if values['action'] in ['LOGIN_RESTRICTION','REVOKE_SESSIONS','RESTRICT_DEVICE','REQUIRE_MFA','RESET_PASSWORD_REQUIRED']:
                User.objects.filter(pk=user.pk).update(session_version=F('session_version')+1)
            if values['action']=='REQUIRE_MFA':user.mfa_required=True;user.save(update_fields=['mfa_required'])
            if values['action']=='RESET_PASSWORD_REQUIRED':user.password_reset_required=True;user.save(update_fields=['password_reset_required'])
            if payment:payment.status='HELD_FOR_REVIEW';payment.save(update_fields=['status'])
            action.status='APPLIED';action.save(update_fields=['status','expires_at'])
            AuditLog.objects.create(actor=approver,action=values['action'],target=str(user.pk),reason=values['reason'],result='APPLIED')
        return Response({'action_id':action.pk,'status':action.status,'expires_at':action.expires_at})
