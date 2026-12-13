"""Bootstrap staff with private deployment passwords; never reset existing users."""
import os
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.auth.password_validation import validate_password
from finpay_backend.core.models import User


class Command(BaseCommand):
    def handle(self, *args, **options):
        with transaction.atomic():
            for username, role, key in (
                ('analyst01', 'SOC_ANALYST', 'DEPLOY_ANALYST_PASSWORD'),
                ('socadmin01', 'SOC_ADMIN', 'DEPLOY_SOC_ADMIN_PASSWORD'),
                ('systemadmin', 'SYSTEM_ADMIN', 'DEPLOY_SYSTEM_ADMIN_PASSWORD'),
            ):
                if User.objects.filter(username=username).exists():
                    continue
                password = os.environ.get(key, '')
                if not password:
                    raise CommandError('Configure private deployment secret: ' + key)
                validate_password(password)
                is_system = role == 'SYSTEM_ADMIN'
                User.objects.create_user(username=username, password=password, role=role,
                                         is_staff=is_system, is_superuser=is_system)
        self.stdout.write('Deployment staff accounts ready; existing passwords unchanged.')
