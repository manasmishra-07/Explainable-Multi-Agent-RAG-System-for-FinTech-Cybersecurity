# Detection and scoring

Rules live in `config/detection_rules.yaml`; weights and severity boundaries in
`config/risk_rules.yaml`. Defaults: five failures, amount at least four times a known
prior mean, five transfers, five linked accounts, 1,000 MB export and an illustrative
100,000 packets/s network threshold. All are research assumptions, not bank standards.

Factors carry event IDs. Risk sums active factor weights once and clips to 0–100.
LOW is 0–29, MEDIUM 30–49, HIGH 50–69 and CRITICAL 70–100. The default alert threshold
is 20, so some LOW-severity events are still reviewed. Risk is not fraud probability.

Takeover requires failed auth, later same-user successful auth on a new device/IP,
and subsequent same-user abnormal transfers. Shared-IP failures from another user
cannot satisfy that composite. Approved-change context suppresses related novelty,
volume and export signals, but not auth failures or token scope violations. Such
context must come from a trusted upstream system in a real deployment.

Novelty/amount baseline fields are supplied telemetry; failure counts, transaction
velocity and account sharing are derived from the correlated observations. A baseline
is never invented for a PaySim cold start. The current network detector is only an
illustrative rate rule; labels are not used to manufacture perfect IDS predictions.

Confidence is a qualitative signal-count/citation heuristic. Unsupported references
reduce it; live claims require semantic review. It is explicitly not calibrated and
is never displayed as a percentage.
