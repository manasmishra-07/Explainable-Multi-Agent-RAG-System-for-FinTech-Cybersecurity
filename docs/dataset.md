# Dataset methodology

`scripts/generate_finpay_data.py` is the source of the synthetic injection plan.
Seed 42, a fixed UTC start time and template-specific identities make outputs
reproducible. Thirty templates cover auth attacks, account takeover, transfers,
device/IP sharing, token misuse, bulk access and normal behavior. Default generation
uses eight repetitions per risky template and 24 per normal template: 400 scenarios.

Templates, not rows, are split using index modulo 3: 0 test, 1 validation, 2 development.
Users are template/repetition-specific. Historical references use a separate 2024
timeline and HIST namespace; generated scenarios use 2026 dates. Corpus ingestion
never reads `data/generated` or ground truth. This avoids exact-answer copies but
does not remove shared hand-designed signal primitives; report this limitation.

An undetectable-fraud case deliberately shares benign-looking observations. An
unverified benign large purchase deliberately challenges false-positive behavior.
The evaluation split is fixed before scoring. Do not tune thresholds on test outputs.

Generated files: users.csv, login_events.csv, transactions_enriched.csv,
device_ip_events.csv, application_events.csv, security_alerts.csv,
ground_truth_incidents.csv, events.jsonl and manifest.json. Event and scenario IDs
are deterministic. The alert export is computed by rules, not ground-truth labels.
Ground truth stores attack class, intended severity, expected signals, possible MITRE
IDs, playbook and response categories. Intended severity is independent of heuristic
weights and may disagree; this is not a scientifically calibrated severity scale.

PaySim normalization uses only prior transaction history for customer means,
step-window velocity and recipient novelty. Cold starts omit the unknown baseline.
Invalid required amounts/steps/identities/labels are counted as rejected. Missing
balance pairs are counted and omitted. Hashing and CSV iteration are streaming,
although per-customer history/recipient sets still consume memory at scale.

CIC-IDS2017 uses its ML CSV representation and retains benchmark labels only in
ground truth. It assigns isolated FLOW identities and artificial ordering timestamps
when real identity/time is absent. It must not be correlated to FinPay users. UNSW-NB15
can implement the Adapter protocol later; it is not a second required benchmark.
