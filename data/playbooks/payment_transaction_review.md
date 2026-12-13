# Payment transaction evidence review

## Scope
This project guide concerns post-transaction triage. It is not evidence that any
particular transaction is fraudulent. External benchmark labels are never available
to the investigator. Normal transactions and insufficient evidence are valid findings.

## Examine observations
Compare transaction type, amount and the available balances before and after the
transaction. An origin reconciliation residual compares old balance minus amount
with the new balance; destination reconciliation compares the balance increase
with the amount. These are accounting observations, not fraud labels. Transfers,
cash withdrawals, payments, deposits and missing merchant balances have different
semantics. Do not treat a large value or an unfamiliar recipient alone as fraud.
Do not infer authentication failures, device changes or stolen credentials from a
transaction row without such telemetry.

## Assess alternatives
Check whether transaction type, missing balances, recording conventions or a normal
account operation explain an apparent inconsistency. A specialist classifier is
statistical supporting evidence. Its score is not a calibrated probability or proof
of intent. Compare its finding with actual numeric observations and state disagreement.

## Response
Preserve the transaction record. Request account-owner verification when warranted.
No money movement, freeze, or account restriction is authorized by this document.
All consequential responses require a separately authenticated analyst decision.
