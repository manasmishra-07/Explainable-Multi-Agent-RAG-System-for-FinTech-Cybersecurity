from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from .identity import CustomerPermission
from .models import Wallet, Beneficiary, Transaction, Device, LoginEvent
from datetime import timedelta
from .events import emit
from .restrictions import active_restrictions

class CustomerView(APIView):
    permission_classes=[CustomerPermission]

class Dashboard(CustomerView):
    def get(self,request):
        user=request.user
        return Response({'username':user.username,'balance':user.account.wallet.balance,'account_id':user.account.pk,'status':user.account.status,
                         'restrictions':list(user.restrictions.filter(status='ACTIVE',expires_at__gt=timezone.now()).values('restriction_type','expires_at')),
                         'transactions':list(Transaction.objects.filter(sender=user).order_by('-timestamp')[:20].values('id','amount','description','status','timestamp','beneficiary__name'))})

class BeneficiaryInput(serializers.Serializer):
    name=serializers.CharField(max_length=100)
    demo_reference=serializers.CharField(max_length=100)

class Beneficiaries(CustomerView):
    def get(self,request): return Response(list(Beneficiary.objects.filter(customer=request.user).values('id','name','demo_reference','trusted','created_at')))
    def post(self,request):
        data=BeneficiaryInput(data=request.data);data.is_valid(raise_exception=True)
        with transaction.atomic():
            row=Beneficiary.objects.create(customer=request.user,**data.validated_data)
            emit(request.user,'BENEFICIARY_ADDED',beneficiary=row)
        return Response({'id':row.pk,'name':row.name},status=201)

class PaymentInput(serializers.Serializer):
    beneficiary_id=serializers.UUIDField()
    amount=serializers.DecimalField(max_digits=12,decimal_places=2,min_value=Decimal('0.01'))
    description=serializers.CharField(max_length=250,required=False,allow_blank=True)
    device_id=serializers.ChoiceField(choices=['normal-device','new-device'],default='normal-device')
    ip_mode=serializers.ChoiceField(choices=['known','new'],default='known')

class Payments(CustomerView):
    def get(self,request): return Response(list(Transaction.objects.filter(sender=request.user).order_by('-timestamp').values('id','amount','description','status','timestamp','beneficiary__name')))
    def post(self,request):
        data=PaymentInput(data=request.data);data.is_valid(raise_exception=True)
        values=data.validated_data;user=request.user
        beneficiary=Beneficiary.objects.filter(pk=values['beneficiary_id'],customer=user).first()
        if not beneficiary:return Response({'detail':'Beneficiary not found.'},status=404)
        with transaction.atomic():
            wallet=Wallet.objects.select_for_update().get(account__customer=user)
            restricted=active_restrictions(user).filter(restriction_type='TRANSFER').exists()
            if restricted:
                emit(user,'TRANSFER_BLOCKED')
                return Response({'code':'TRANSFER_RESTRICTED','detail':'Transfers are temporarily unavailable during security review.'},status=403)
            if wallet.balance<values['amount']:return Response({'detail':'Insufficient demo balance.'},status=400)
            recent_failures=LoginEvent.objects.filter(user=user,success=False,timestamp__gte=timezone.now()-timedelta(minutes=10)).count()
            high=values['amount']>=user.account.normal_transaction_mean*4
            suspicious=high and (not beneficiary.trusted or values['device_id']=='new-device' or values['ip_mode']=='new' or recent_failures>=5)
            # Only corroborated unusual payments reserve funds pending review; ordinary payments settle.
            row=Transaction.objects.create(sender=user,beneficiary=beneficiary,amount=values['amount'],description=values.get('description',''),risk_flag=suspicious,status='PENDING' if suspicious else 'COMPLETED')
            wallet.balance-=row.amount;wallet.save(update_fields=['balance'])
            emit(user,'TRANSFER_ATTEMPTED',device_id=values['device_id'],ip_address='192.0.2.10' if values['ip_mode']=='known' else '198.51.100.20',amount=row.amount,transaction_id=row.pk,beneficiary=beneficiary)
            if row.status=='COMPLETED':emit(user,'TRANSFER_COMPLETED',transaction_id=row.pk)
        return Response({'id':row.pk,'status':row.status,'amount':row.amount},status=201)

class Devices(CustomerView):
    def get(self,request):return Response(list(Device.objects.filter(user=request.user).values('device_id','name','ip_address','trusted','last_seen')))
