# Network flow evidence review

## Scope
This project guide supports review of flow-level traffic measurements. One flow
cannot establish campaign intent, account takeover or malware identity. A detector
trained on CIC Friday DDoS traffic is not validated for every attack category or
production network. Benign and insufficient-evidence findings are allowed.

## Examine observations
Use both forward and backward packet counts, packet lengths and their variability,
duration, inter-arrival timing, byte and packet rates, and TCP flag counts together.
A packet rate alone is not enough: short benign flows may have very high rates,
and attack flows may have lower rates. Port numbers identify services, not labels.
Missing or nonfinite measurements reduce evidence and must not be invented.

## Assess alternatives
Consider normal bulk transfers, short request/response exchanges, retransmissions,
and monitoring artifacts. A statistical classifier score is supporting evidence,
not proof. Explain agreement or disagreement using observed fields. Do not assert
that a network flow belongs to a payment customer: the datasets are independent.

## Response
Preserve traffic evidence and ask an analyst to inspect relevant network telemetry.
Blocking a destination, device or customer requires independent authorization and
an operational identity mapping; benchmark flow identifiers do not provide one.
