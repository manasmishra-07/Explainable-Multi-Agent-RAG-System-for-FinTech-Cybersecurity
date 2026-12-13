from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView
from finpay_backend.core import identity
from finpay_backend.core import payments
from finpay_backend.core.enforcement import Enforce
from finpay_backend.core.verification import Verify
from finpay_backend.core.scenarios import Scenarios
from finpay_backend.core.health import health
urlpatterns = [path('', RedirectView.as_view(url='/admin/', permanent=False)),
    path('api/health', health),
    path('admin/', admin.site.urls),
    path('api/auth/register', identity.Register.as_view()),
    path('api/auth/login', identity.Login.as_view()),
    path('api/auth/verify', Verify.as_view()),
    path('api/auth/refresh', identity.Refresh.as_view()),
    path('api/auth/logout', identity.Logout.as_view()),
    path('api/auth/me', identity.Me.as_view()),
    path('api/auth/soc', identity.SOCIdentity.as_view()),
    path('api/customer/me', identity.CustomerIdentity.as_view()),
    path('api/customer/dashboard', payments.Dashboard.as_view()),
    path('api/customer/beneficiaries', payments.Beneficiaries.as_view()),
    path('api/customer/payments', payments.Payments.as_view()),
    path('api/customer/devices', payments.Devices.as_view()),
    path('api/internal/security-actions', Enforce.as_view()),
    path('api/developer/scenarios', Scenarios.as_view()),
]
