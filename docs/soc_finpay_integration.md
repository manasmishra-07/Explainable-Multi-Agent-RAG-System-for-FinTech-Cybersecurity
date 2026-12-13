# FinPay and Sentinel integration

FinPay uses an independent Django database. Sentinel keeps its SQLAlchemy incident store and existing LangGraph/RAG pipeline. No application shares database models through Python imports at runtime.

FinPay records events before sending them. `python finpay_backend/manage.py deliver_events --watch` delivers the outbox to `/api/integrations/finpay/events`, using FINPAY_SENTINEL_SERVICE_TOKEN. Stable event IDs support retries. LOGIN_FAILED is translated into Sentinel's LOGIN_FAILURE schema. Only FINPAY_INTERACTIVE events with FP-LIVE user identifiers are accepted on this endpoint.

Sentinel's `/api/incidents/{id}/actions` creates structured policy-adapter suggestions after an interactive investigation completes. These are explicitly attributed to the response policy adapter, not falsely presented as model-generated output. `/api/actions/{id}/decision` requires SOC_ADMIN or SYSTEM_ADMIN. Approved requests are saved before HTTP delivery; retries reuse the same action ID and request.

The Django action endpoint checks a separate SENTINEL_FINPAY_SERVICE_TOKEN, allowed action types and durations, target customer, active approving administrator and duplicate IDs. The current shared-service-secret model trusts Sentinel's authenticated approval record. Browser requests must never contain either service token.

The automated test in finpay_backend/core/test_closed_loop.py exercises both applications and persistent state using an in-process HTTP transport. It verifies five failures, alert generation, five agent stages, suggestion, approval and actual login rejection. Live Docker networking is a separate acceptance check still to be completed.
