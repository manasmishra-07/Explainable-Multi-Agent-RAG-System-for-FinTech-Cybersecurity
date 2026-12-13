# Architecture and boundaries

The project root is the application repository (no extra nested fintech-ai-soc folder).
FastAPI owns event ingestion, persistence and investigation jobs. The React client
uses relative `/api` requests. Vite proxies locally; nginx proxies in Docker.

SQLAlchemy tables: users, events, alerts, incidents, agent_runs, evidence,
recommendations, feedback and audit_history. JSON payloads preserve structured
evidence while indexed event timestamps/user IDs and foreign keys connect records.
PostgreSQL is the deployment database; SQLite supports local tests and demos.
Schema creation is appropriate for this prototype; use migrations before evolving
a deployed database containing valuable records.

An event batch validates Pydantic records, deduplicates IDs and rejects conflicting
contents. Correlation uses a ten-minute lookback and direct shared user/IP/device
links, never future events. Pending overlapping incidents for the same primary
account coalesce. Multi-account alerts may create separate related incidents; a
production case-management system would need stronger cluster deduplication.

Investigations reserve a persisted status, execute in a FastAPI background task,
write each node's status, and persist the final report and normalized supporting
tables. A restart marks interrupted jobs failed so they can be retried. Run one
backend worker; this is not a distributed durable task queue.

The API has no response-execution endpoint. Confirming/declining an incident creates
feedback and an audit entry. Live model calls consume observed data and retrieved
passages as untrusted data. An allowlist removes label-like features and scenario
IDs before inference. No API key enters frontend source or API responses.
