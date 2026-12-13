# Free cloud deployment

This configuration preserves the React interfaces, Django identity/payment service,
FastAPI/LangGraph SOC, Gemini and Qdrant. It is a limited free-tier deployment, not
an always-on production service. No real money is processed.

## Accounts and infrastructure

- Render: two free web services and two free static sites; Singapore.
- Neon: create **separate databases** `finpay_soc` and `finpay_customers` in the
  Singapore project, preferably with separate roles. Never point both services at
  the same database. Copy their TLS connection strings privately.
- Qdrant Cloud: one Free cluster, and a cluster-scoped database API key.
- Gemini: existing project key, stored only in the SOC service's environment.

Do not upload `.env`, customer databases, raw benchmark datasets or API keys to GitHub.
Use `scripts/package_cloud.py` to prepare a reviewed source package. It includes
the trained domain models and aggregate evaluation reports the UI reads, not raw data.
Cloud databases start empty; local customer accounts and incidents are not uploaded.

## Render Blueprint

Push the prepared source to the project repository and select `render.yaml` as a
Blueprint. Keep both backend plans **Free**. No paid worker or Render Postgres is
requested. The first deploy may need a second deployment after actual hostnames are
known and the URL settings below have been entered.

| Setting | Value |
| --- | --- |
| SOC `DATABASE_URL` | Neon `finpay_soc` connection string, TLS required |
| FinPay `FINPAY_DATABASE_URL` | Neon `finpay_customers` connection string, TLS required |
| SOC `QDRANT_URL`, `QDRANT_API_KEY` | Cluster HTTPS endpoint and private database key |
| SOC `FINPAY_IDENTITY_URL` | FinPay backend HTTPS origin, no trailing slash |
| FinPay `FINPAY_SENTINEL_URL` | SOC backend HTTPS origin, no trailing slash |
| SOC `CORS_ORIGINS` | JSON array containing the SOC frontend HTTPS origin |
| FinPay `DJANGO_CORS_ALLOWED_ORIGINS` | Comma-separated SOC and payments frontend HTTPS origins |
| FinPay `DJANGO_CSRF_TRUSTED_ORIGINS` | FinPay backend HTTPS origin |
| SOC frontend `VITE_SOC_API_URL` | SOC backend origin + `/api` |
| SOC frontend `VITE_IDENTITY_API_URL` | FinPay backend origin + `/api` |
| Payments frontend `VITE_FINPAY_API_URL` | FinPay backend origin + `/api` |

Render generates private service tokens in a shared environment group and separate
Django/JWT secrets. Enter new strong `DEPLOY_ANALYST_PASSWORD`,
`DEPLOY_SOC_ADMIN_PASSWORD`, and `DEPLOY_SYSTEM_ADMIN_PASSWORD` privately. Bootstrap
creates `analyst01`, `socadmin01`, and `systemadmin` only if absent; it never resets
passwords. System admin uses `/admin/`; customers register in the payments app.
Remove bootstrap password variables after successful provisioning. They must be
restored only when initializing a new empty database.

`DEMO_MODE=false` disables developer scenario generation; fictional customer
payments and actual event delivery remain enabled. Investigations run live Gemini
with V4. No synthetic incidents are seeded on startup.

## Free hosting behavior

The Django container supervises its web process and persisted-outbox worker together.
If either exits, the container exits so the platform can restart it. When Render
sleeps the service, delivery pauses; pending events stay in Neon and resume after
wake-up. Open both backends before a presentation and allow cold starts to finish.
An interrupted SOC investigation is marked failed after restart and can be retried.
There is no promise of uninterrupted background delivery on the free plan.

Two backends share Render's workspace free-instance-hour allowance. Memory and
bandwidth limits also apply. Keep one SOC process and one Django worker. The SOC
models must fit the free memory limit; verify deployed memory before declaring ready.
Gemini quotas are independent of hosting. Local and cloud calls using the same
Gemini project still share its quota; avoid concurrent local evaluations.

## Acceptance checks (must pass on public URLs)

1. Both health endpoints return 200, SOC `/api/health/ready` confirms SQL/Qdrant.
2. Both frontends load directly and refresh nested routes successfully.
3. Staff login succeeds; customer signup/login succeeds; Django admin has styling.
4. A fictional customer event reaches SOC through the outbox without duplicate IDs.
5. A live investigation completes, with Gemini provenance and retrieved sources.
6. Analysts cannot approve restrictions; SOC admins can approve a reviewed action.
7. Evaluation shows packaged V3/V4 results and their original denominators.
8. Backend restart preserves accounts/events and recovers pending delivery.

Deployment is not complete until these checks have been recorded. Local builds alone
are not evidence that hosting, credentials, memory limits or external APIs work.
