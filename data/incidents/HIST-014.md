# HIST-014: Credential stuffing - delayed reporting

Synthetic historical training reference. Fictional FinPay. Version 1.0.
Date: 2024-03-15
Threat Type: Credential stuffing
Severity: HIGH (historical analyst judgment)

## Initial Alert
An earlier platform control reported failed authentication across multiple accounts from shared infrastructure.

## Timeline
08:10 UTC: telemetry entered the review queue.
08:25 UTC: the analyst preserved audit identifiers and contacted the service owner.
09:40 UTC: the team recorded its provisional assessment and next review step.

## Observed Indicators
failed authentication across multiple accounts from shared infrastructure. This reference is not evidence that the same cause explains a new case.

## Affected Assets
Fictional historical tenant H-014; authentication and audit services.
No identities, event IDs or descriptions are copied from evaluation injections.

## Root Cause
The historical record did not establish a single verified technical root cause.

## MITRE ATT&CK Mapping
T1110 was considered for repeated authentication failures; mapping remained provisional.

## Investigation
An audit ingestion delay changed the apparent event order; original timestamps were recovered. The analyst checked contradictions and recorded missing telemetry.

## Response
The team used the credential stuffing playbook to review distinct account counts and device fingerprints; distinguish shared corporate networks; escalate coordinated credential abuse.
Consequential actions required explicit analyst authorization.

## Resolution
Only the corroborated observations were retained in the incident conclusion.

## Lessons Learned
Keep source timestamps, document exceptions and distinguish hypotheses from facts.
Reassess risk as corroborating or contradictory observations arrive.
