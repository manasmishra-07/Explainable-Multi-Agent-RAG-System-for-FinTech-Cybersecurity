from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, FinPayAccount, Wallet, Beneficiary, Transaction, Device, LoginEvent, SecurityEvent, SecurityRestriction, SecurityAction, AuditLog, DemoScenario

admin.site.site_header = 'FinPay & Sentinel — Sandbox Administration'
admin.site.site_title = 'FinPay Admin'
admin.site.index_title = 'Fictional accounts, security events and analyst actions'

@admin.register(User)
class FinPayUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'is_active', 'last_login', 'failed_login_count', 'mfa_required')
    list_filter = ('role', 'is_active', 'mfa_required')
    fieldsets = UserAdmin.fieldsets + (('Sandbox security', {'fields': ('role', 'failed_login_count', 'mfa_required', 'password_reset_required', 'session_version')}),)
    readonly_fields = ('failed_login_count', 'session_version')

class ReadOnlyAuditAdmin(admin.ModelAdmin):
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(AuditLog)
class AuditAdmin(ReadOnlyAuditAdmin):
    list_display = ('timestamp', 'actor', 'action', 'target', 'result')
    search_fields = ('target', 'action', 'actor__username')
    list_filter = ('action', 'result')
    date_hierarchy = 'timestamp'

for model, columns, filters, search in [
    (FinPayAccount, ('id','customer','status','normal_transaction_mean'), ('status',), ('customer__username',)),
    (Wallet, ('account','balance'), (), ('account__customer__username',)),
    (Beneficiary, ('name','customer','trusted','created_at'), ('trusted',), ('name','customer__username')),
    (Transaction, ('id','sender','beneficiary','amount','timestamp','status','risk_flag'), ('status','risk_flag'), ('sender__username','scenario_id')),
    (Device, ('user','device_id','ip_address','trusted','last_seen'), ('trusted',), ('user__username','device_id')),
    (LoginEvent, ('user','timestamp','ip_address','device_id','success','failure_reason'), ('success','failure_reason'), ('user__username','device_id')),
    (SecurityEvent, ('id','user','timestamp','event_type','delivery_status','delivery_attempts'), ('event_type','delivery_status'), ('user__username',)),
    (SecurityRestriction, ('user','restriction_type','starts_at','expires_at','status','incident_id'), ('restriction_type','status'), ('user__username','incident_id')),
    (SecurityAction, ('id','incident_id','user','action_type','approved_by','status','created_at','expires_at'), ('action_type','status'), ('user__username','incident_id','approved_by__username')),
    (DemoScenario, ('id','name','actor','created_at'), ('name',), ('actor__username',)),
]:
    admin.site.register(model, type(model.__name__+'Admin', (ReadOnlyAuditAdmin,), {'list_display': columns, 'list_filter': filters, 'search_fields': search}))
