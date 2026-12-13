# FinPay extension — work in progress

## Existing architecture audit

Sentinel React/Vite frontend lives in frontend/src/sentinel with existing connected views in frontend/src/WorkspacePages.tsx. FastAPI lives in backend/app/main.py. SQLAlchemy stores users (observed entities, not credentials), events, incidents, alerts, agent runs, evidence, recommendations, feedback and audit history. Local runtime uses SQLite; Compose uses PostgreSQL and Qdrant. Authentication is currently a private shared analyst token.

Existing APIs cover health, settings, event ingestion, alerts, incident details/progress/timeline/evidence/recommendations, investigation execution, knowledge search/MITRE, overview, feedback and evaluation. Five LangGraph stages are detection, enrichment, investigation, risk and response. Existing provider support, retrieval and research baselines are reused.

## Integration design

Django owns identity, CUSTOMER/SOC_ANALYST/SOC_ADMIN/SYSTEM_ADMIN roles, fictional accounts, wallets, payments, devices, restrictions and action enforcement. It uses its own database, distinct from Sentinel's incident database. New services communicate only over authenticated HTTP. Sentinel validates Django tokens through the SOC identity endpoint so role changes and session revocations take effect without waiting for JWT expiry. Service secrets never go to browsers.

Persisted Django SecurityEvent rows form an outbox. `deliver_events --watch` retries delivery. The adapter maps LOGIN_FAILED to Sentinel's existing LOGIN_FAILURE schema without altering the research classifiers. Stable event IDs make retries idempotent. Pending transactions reserve demo funds; a hold must target a pending payment and cannot rewrite a completed payment.

The enforcement API validates service credentials, schema, customer, active SOC administrator, duration and action ID. Repeated identical action IDs return the saved result; changed requests conflict. Login restrictions and explicit session revocation invalidate access and refresh tokens using a session version. Expiry is checked against UTC timestamps.

## Implemented so far

- Django project and initial migration for identity, payment, event, restriction, action and audit models.
- Hashed registration, username/email login, JWT rotation/blacklist, role-specific identity APIs and logout revocation.
- Customized Django Admin; event/action/audit records are read-only to prevent bypassing enforcement through record edits.
- Customer dashboard, beneficiaries, pending payment creation and device APIs.
- Persistent event adapter and delivery command; dedicated authenticated Sentinel ingestion API.
- Internal sandbox enforcement for login/transfer/device restrictions, session revocation, pending transaction holds and verification-required flags.
- Optional Django authentication adapter in Sentinel. Legacy mode remains active until the new UI and full integration pass acceptance tests.

## Not complete

Customer frontend; Sentinel username/password login migration; structured suggestions and analyst action center; approval bridge and retry state; MFA and password-reset challenge completion; payment settlement; scenario generator; Docker/PostgreSQL runtime; full closed-loop integration test and final documentation. Do not present this phase as the completed two-application demo. MFA-required accounts currently fail closed pending the challenge implementation.

## Local prerequisites

The user confirmed neither Docker Desktop nor PostgreSQL is installed. Awaiting choice of Docker Desktop versus native PostgreSQL. Django tests use an explicitly selected in-memory SQLite test database only; the application default is PostgreSQL. No existing Sentinel database was migrated or replaced.
