# Security actions

Suggestions do not execute automatically. Only a SOC administrator can approve enforcement in the current policy. Analyst access alone permits review/investigation but cannot approve restrictions. Approval and results are recorded in Sentinel audit history; FinPay records applied actions, approving users and restrictions.

Login restrictions deny authentication and revoke prior sessions. Transfer restrictions permit login but deny payment creation. Device restrictions are checked during login. Holds apply only to a pending transaction owned by the target customer; a completed payment cannot be relabeled as held. Restrictions use UTC timestamps and expire during relevant authentication/payment checks.

Identical repeated action requests return the saved result. Reusing an action ID with changed parameters returns a conflict. A failed delivery in Sentinel remains retryable with the original idempotency key.

Outstanding: reconciliation after process interruption, expiry status propagation to Sentinel, MFA/password-reset completion, expanded action suggestions and operator audit views. Monitoring/escalation are recorded workflow decisions, not external monitoring or notification services.
