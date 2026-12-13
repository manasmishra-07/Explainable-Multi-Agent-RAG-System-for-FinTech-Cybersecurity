import os
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from finpay_backend.core.models import User,FinPayAccount,Wallet,Device,Beneficiary

class Command(BaseCommand):
    help='Create initial fictional local accounts from environment passwords; never overwrite existing passwords.'
    def handle(self,*args,**options):
        with transaction.atomic():
            for username,role,key in [('customer01','CUSTOMER','LOCAL_CUSTOMER_PASSWORD'),('analyst01','SOC_ANALYST','LOCAL_ANALYST_PASSWORD'),('socadmin01','SOC_ADMIN','LOCAL_SOC_ADMIN_PASSWORD'),('systemadmin','SYSTEM_ADMIN','LOCAL_SYSTEM_ADMIN_PASSWORD')]:
                if User.objects.filter(username=username).exists():continue
                password=os.environ.get(key)
                if not password:raise CommandError('Missing '+key)
                user=User.objects.create_user(username=username,email=username+'@finpay.example',password=password,role=role,is_staff=role=='SYSTEM_ADMIN',is_superuser=role=='SYSTEM_ADMIN')
                if role=='CUSTOMER':
                    account=FinPayAccount.objects.create(customer=user);Wallet.objects.create(account=account)
                    Device.objects.create(user=user,device_id='normal-device',trusted=True)
                    Beneficiary.objects.create(customer=user,name='Avery — fictional recipient',demo_reference='DEMO-AVERY',trusted=True)
        self.stdout.write('Local accounts provisioned. Passwords remain in the private environment file.')
