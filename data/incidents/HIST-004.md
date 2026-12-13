# HIST-004: Account takeover - delayed reporting

Synthetic historical training reference. Fictional FinPay. Version 1.0.
Date: 2024-05-05
Threat Type: Account takeover
Severity: HIGH (historical analyst judgment)

## Initial Alert
An earlier platform control reported failed logins, successful new-device access, abnormal transfers.

## Timeline
08:10 UTC: telemetry entered the review queue.
08:25 UTC: the analyst preserved audit identifiers and contacted the service owner.
09:40 UTC: the team recorded its provisional assessment and next review step.

## Observed Indicators
failed logins, successful new-device access, abnormal transfers. This reference is not evidence that the same cause explains a new case.

## Affected Assets
Fictional historical tenant H-004; authentication and audit services.
No identities, event IDs or descriptions are copied from evaluation injections.

## Root Cause
The historical record did not establish a single verified technical root cause.

## MITRE ATT&CK Mapping
T1110 was considered for repeated authentication failures; mapping remained provisional.

## Investigation
An audit ingestion delay changed the apparent event order; original timestamps were recovered. The analyst checked contradictions and recorded missing telemetry.

## Response
The team used the account takeover playbook to verify customer identity through an independent trusted channel; review suspicious transfers and new beneficiaries; request analyst-approved session revocation.
Consequential actions required explicit analyst authorization.

## Resolution
Only the corroborated observations were retained in the incident conclusion.

## Lessons Learned
Keep source timestamps, document exceptions and distinguish hypotheses from facts.
Reassess risk as corroborating or contradictory observations arrive.
