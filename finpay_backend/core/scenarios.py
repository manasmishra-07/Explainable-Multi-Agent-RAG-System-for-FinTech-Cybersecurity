import uuid
from django.conf import settings
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import BasePermission
from .models import User,FinPayAccount,Wallet,Device,DemoScenario,SecurityEvent,AuditLog
from .events import emit

NAMES=['Normal Activity','Brute Force Attack','Account Takeover','Suspicious Transfer','Credential Stuffing','Device Abuse','Data Access Anomaly','False Positive Example']

class DeveloperPermission(BasePermission):
    def has_permission(self,request,view):
        return bool(settings.DEMO_MODE and request.user.is_authenticated and request.user.role in ['SOC_ADMIN','SYSTEM_ADMIN'])

class Scenarios(APIView):
    permission_classes=[DeveloperPermission]
    def get(self,request):return Response({'scenarios':NAMES,'runs':list(DemoScenario.objects.order_by('-created_at')[:20].values('id','name','created_at','event_ids'))})
    def post(self,request):
        name=request.data.get('name')
        if name not in NAMES:return Response({'detail':'Unknown scenario.'},status=400)
        with transaction.atomic():
            run=DemoScenario.objects.create(name=name,actor=request.user)
            def customer(n):
                user=User.objects.create_user(username='scenario_'+run.id.hex[:10]+'_'+str(n),role='CUSTOMER')
                account=FinPayAccount.objects.create(customer=user);Wallet.objects.create(account=account)
                Device.objects.create(user=user,device_id='normal-device',trusted=True)
                return user
            user=customer(0);events=[]
            def event(kind,**kwargs):
                row=emit(user,kind,**kwargs);events.append(row);return row
            if name in ['Brute Force Attack','Account Takeover']:
                for _ in range(5):event('LOGIN_FAILED')
            if name=='Account Takeover':
                event('LOGIN_SUCCESS',device_id='new-device',ip_address='198.51.100.20')
                event('BENEFICIARY_ADDED',extra={'is_new_beneficiary':True})
                event('TRANSFER_ATTEMPTED',device_id='new-device',ip_address='198.51.100.20',amount=50000,extra={'is_new_beneficiary':True})
            elif name=='Suspicious Transfer':event('TRANSFER_ATTEMPTED',device_id='new-device',ip_address='198.51.100.20',amount=50000,extra={'is_new_beneficiary':True})
            elif name in ['Normal Activity','False Positive Example']:
                event('LOGIN_SUCCESS')
                event('MFA_SUCCESS',extra={'mfa_result':'PASS'})
                event('TRANSFER_ATTEMPTED',amount=40000 if name=='False Positive Example' else 500,extra={'mfa_result':'PASS'})
            elif name=='Data Access Anomaly':event('DATA_ACCESS',extra={'download_mb':1500})
            elif name in ['Credential Stuffing','Device Abuse']:
                for n in range(5):
                    user=customer(n+1)
                    row=event('LOGIN_FAILED' if name=='Credential Stuffing' else 'LOGIN_SUCCESS')
                    # A deliberately shared test entity exercises cross-account correlation.
                    row.payload={**row.payload,'ip_address':'203.0.113.77' if name=='Credential Stuffing' else '192.0.2.'+str(30+n),'device_id':'scenario-shared-'+run.id.hex if name=='Device Abuse' else 'scenario-device-'+str(n)}
                    row.save(update_fields=['payload'])
            for row in events:
                row.payload={**row.payload,'scenario_id':str(run.pk)};row.save(update_fields=['payload'])
            run.event_ids=[str(e.pk) for e in events];run.save(update_fields=['event_ids'])
            AuditLog.objects.create(actor=request.user,action='SCENARIO_CREATED',target=str(run.pk),reason=name,result='QUEUED')
        return Response({'id':run.pk,'name':name,'events':len(events),'status':'QUEUED'},status=201)
