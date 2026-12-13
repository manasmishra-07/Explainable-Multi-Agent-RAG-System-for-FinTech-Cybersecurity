# Connected application acceptance checklist

This checklist is a target, not a claim that all presentation steps have passed.

1. Complete Docker Desktop first-run setup and confirm its engine is running.
2. Build with `docker compose -f docker-compose.yml -f docker-compose.finpay.yml up --build`.
3. Create a Django superuser interactively and provision a SOC_ADMIN account in Admin at localhost:8001/admin/.
4. Open FinPay at localhost:8081 and register a fictional customer; open Sentinel at localhost:8080 as SOC_ADMIN.
5. Submit five incorrect passwords for the customer; confirm outbox delivery and a Sentinel alert.
6. Investigate, inspect the five stages and retrieved sources, then approve LOGIN_RESTRICTION.
7. Confirm FinPay rejects valid credentials and Admin records the restriction, action and approving account.

Verified 29 October 2026: scripts/smoke_connected.py passed against actual local HTTP services and Docker PostgreSQL. It created an isolated fictional account, generated five failed logins, delivered the persisted outbox, investigated through five stages, approved a login restriction and verified rejection of the correct password. Incident reference: INC-6ef8ae148b1ef460. The earlier in-process integration test also passed.

Browser end-to-end validation, takeover/safe scenario acceptance, full Compose startup and scenario shortcuts remain outstanding. MFA challenge support and normal payment settlement are now implemented; their broader acceptance coverage is still in progress.
