# Local presentation recovery — 10 December 2026

Start Docker Desktop, then run from the project root in VS Code PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
```

The script starts the existing PostgreSQL container, SOC API, Django, event delivery worker, SOC frontend and FinPay frontend. It skips already-listening service ports. Logs are in `.local-logs/` (ignored by Git). Do not start duplicate server copies manually when these ports are already occupied.

- SOC: http://127.0.0.1:5175/dashboard
- Evaluation: http://127.0.0.1:5175/dashboard/evaluation
- FinPay: http://127.0.0.1:5176
- Django admin: http://127.0.0.1:8001/admin/

## Verified recovery checks

- Both backend health endpoints and FinPay frontend returned HTTP 200.
- Existing analyst credentials authenticated successfully through the SOC frontend's identity proxy. No password was changed.
- V3, V4 and historical summary endpoints returned HTTP 200 through the frontend proxy.
- All 131 persisted FinPay security events were present in the SOC database. No outbox events remained pending.
- The most recent customer alert was FP-LIVE-20, BRUTE_FORCE, incident INC-490235819df0c55c.
- Re-delivery of the last existing event returned HTTP 200 with accepted=0, confirming deduplication and valid service authentication.
- SOC frontend production build passed.
- Chrome verification after analyst sign-in: dashboard displayed SOC IST, 300 alerts and FP-LIVE-20 as its first row. Evaluation displayed V4 64/64 cases, both dataset tables and the classical model comparisons. The evaluation page was left open.

## Interface change

The overview previously requested the six highest-risk alerts, allowing older critical research incidents to hide new, lower-risk customer alerts. It now defaults to newest first, offers highest-risk sorting explicitly, refreshes every five seconds, and refreshes both counters and the alert table when Refresh is clicked.

The screenshot supplied during the incident showed the legacy evaluation page and UTC clock, unlike the current served frontend. The exact old browser origin was not available after its tabs were closed. The current local frontend and authenticated proxy responses were verified; saved evaluation files were not missing and no benchmarks were rerun.

No deployment files or customer records were deleted. Local startup uses the existing local configuration, not the cloud startup scripts. Live LLM provider availability is separate from these dashboard and delivery checks; no new LLM call was needed for recovery.
