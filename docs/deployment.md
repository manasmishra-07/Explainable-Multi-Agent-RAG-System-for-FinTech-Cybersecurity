# Deployment and verification

Compose defines four services. PostgreSQL and Qdrant retain named volumes; generated
data and experiment results have separate named volumes. API and frontend ports bind
to loopback. Qdrant has a TCP readiness probe; backend readiness verifies a SQL query
and Qdrant collections. PostgreSQL uses pg_isready; nginx uses its local HTTP endpoint.
This Compose stack has not been runtime-tested on the implementation Windows host
because Docker is unavailable. A TCP probe verifies listening, not full service health.

1. Install Docker Desktop with its supported Linux-container backend.
2. Copy `.env.example` to `.env`; use demo defaults for local presentation.
3. Run `docker compose config` and review interpolated non-secret configuration locally.
4. Run `docker compose up --build`.
5. Run `docker compose ps` and verify services are healthy.
6. Open http://localhost:8080 and run an account-takeover investigation.
7. Run `docker compose exec backend python -m scripts.evaluate` to write result files.
8. Run `docker compose exec backend python -m scripts.plot_results` for figures.

Do not print or share rendered Compose config when it includes API credentials.
Changing POSTGRES_PASSWORD after database initialization requires an explicit database
credential migration; changing `.env` alone does not change existing database users.

Local mode uses SQLite and embedded Qdrant for convenience. Stop the API before
running a separate process that opens the same local Qdrant directory. Evaluation
uses an independent in-memory index by default, so it can run beside the demo API.
Run only one backend worker because jobs are in-process and restart recovery assumes
a single owner. Use a durable queue, migrations, TLS and individual analyst identities
before any shared deployment. The app is a research prototype, not a production SOC.

Troubleshooting: occupied frontend port -> choose another port (Vite proxy still works).
401 -> set the configured ANALYST_TOKEN in Settings. Missing model/key -> use demo or
configure live environment. Missing corpus -> generate/import before startup. Provider
failure -> incident remains failed with retry available. Unknown benchmark -> supply
the downloaded CSV; do not substitute fictional data and call it a benchmark result.
