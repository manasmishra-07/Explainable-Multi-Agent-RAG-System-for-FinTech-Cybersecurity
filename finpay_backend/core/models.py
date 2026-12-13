import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = 'CUSTOMER'
        SOC_ANALYST = 'SOC_ANALYST'
        SOC_ADMIN = 'SOC_ADMIN'
        SYSTEM_ADMIN = 'SYSTEM_ADMIN'
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    failed_login_count = models.PositiveIntegerField(default=0)
    mfa_required = models.BooleanField(default=False)
    password_reset_required = models.BooleanField(default=False)
    session_version = models.PositiveIntegerField(default=0)

class FinPayAccount(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.OneToOneField(User, on_delete=models.PROTECT, related_name='account')
    status = models.CharField(max_length=30, default='ACTIVE')
    normal_transaction_mean = models.DecimalField(max_digits=12, decimal_places=2, default=1000)

class Wallet(models.Model):
    account = models.OneToOneField(FinPayAccount, on_delete=models.PROTECT, related_name='wallet')
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=75000)

class Beneficiary(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(User, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    demo_reference = models.CharField(max_length=100)
    trusted = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

class Device(models.Model):
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    device_id = models.CharField(max_length=100)
    name = models.CharField(max_length=100, default='Demo browser')
    ip_address = models.GenericIPAddressField(default='192.0.2.10')
    trusted = models.BooleanField(default=False)
    last_seen = models.DateTimeField(default=timezone.now)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'device_id'], name='unique_customer_device')]

class Transaction(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING'
        COMPLETED = 'COMPLETED'
        HELD_FOR_REVIEW = 'HELD_FOR_REVIEW'
        BLOCKED = 'BLOCKED'
        CANCELLED = 'CANCELLED'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(User, on_delete=models.PROTECT)
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=250, blank=True)
    timestamp = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING)
    risk_flag = models.BooleanField(default=False)
    scenario_id = models.CharField(max_length=100, blank=True)

class LoginEvent(models.Model):
    user = models.ForeignKey(User, null=True, on_delete=models.PROTECT)
    timestamp = models.DateTimeField(default=timezone.now)
    ip_address = models.GenericIPAddressField()
    device_id = models.CharField(max_length=100)
    success = models.BooleanField(default=False)
    failure_reason = models.CharField(max_length=100, blank=True)

class SecurityEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    timestamp = models.DateTimeField(default=timezone.now)
    event_type = models.CharField(max_length=80)
    payload = models.JSONField(default=dict)
    delivery_status = models.CharField(max_length=20, default='PENDING', db_index=True)
    delivery_attempts = models.PositiveIntegerField(default=0)
    last_delivery_error = models.CharField(max_length=100, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

class SecurityAction(models.Model):
    class Status(models.TextChoices):
        SUGGESTED = 'SUGGESTED'
        APPROVED = 'APPROVED'
        REJECTED = 'REJECTED'
        EXECUTING = 'EXECUTING'
        APPLIED = 'APPLIED'
        FAILED = 'FAILED'
        EXPIRED = 'EXPIRED'
        CANCELLED = 'CANCELLED'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident_id = models.CharField(max_length=100)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='security_actions')
    action_type = models.CharField(max_length=40)
    approved_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='approved_actions')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPROVED)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField()
    request_payload = models.JSONField(default=dict)

class SecurityRestriction(models.Model):
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='restrictions')
    restriction_type = models.CharField(max_length=30)
    reason = models.TextField()
    incident_id = models.CharField(max_length=100)
    action = models.OneToOneField(SecurityAction, on_delete=models.PROTECT)
    starts_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, default='ACTIVE')
    metadata = models.JSONField(default=dict)

class AuditLog(models.Model):
    actor = models.ForeignKey(User, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=100)
    timestamp = models.DateTimeField(default=timezone.now)
    reason = models.TextField(blank=True)
    result = models.CharField(max_length=40)

class DemoScenario(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    event_ids = models.JSONField(default=list)

class VerificationChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    code_hash = models.CharField(max_length=256)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    attempts = models.PositiveIntegerField(default=0)
    session_version = models.PositiveIntegerField()
    context = models.JSONField(default=dict)
