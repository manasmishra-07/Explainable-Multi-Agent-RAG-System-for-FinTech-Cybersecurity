# Central authentication

Django is the identity authority. Registration always creates CUSTOMER, ignoring any requested elevated role. Passwords use Django hashing and validators. Staff accounts are provisioned by the system administrator. `/api/auth/login` requires a portal value (`customer` or `sentinel`) and validates role before issuing tokens. API permissions also enforce role boundaries.

JWT access lifetime is ten minutes; refresh lifetime is eight hours. Refresh tokens rotate and the old token is blacklisted. Logout increments the user's session version and revokes all prior access and refresh tokens. Disabled users cannot authenticate. Sentinel uses `/api/auth/soc` to validate tokens through Django, rather than importing Django models or trusting browser roles.

Sentinel enables this adapter with `AUTH_PROVIDER=django`. Its legacy token mode remains available only for existing isolated research tests. The connected Compose stack enables Django mode. Application tokens are held in tab session storage; this prototype does not claim hardened production banking authentication.

First staff setup after migration: run `python finpay_backend/manage.py createsuperuser` interactively. Open Django Admin, create staff users and set SOC_ANALYST or SOC_ADMIN. Superuser creation alone does not set the application role: set its role to SYSTEM_ADMIN in Admin before using it in Sentinel.

MFA-required and password-reset-required flags currently deny login; challenge completion remains an outstanding feature. Do not apply these actions to accounts needed for a presentation until that work is complete.
