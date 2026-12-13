# PaySim input

Download the public simulated mobile-money dataset linked from the
[original simulator](https://github.com/EdgarLopezPhD/PaySim), respecting its terms.
Place the CSV here. Do not commit it. PaySim is simulated, not real customer data.

`python -m scripts.prepare_paysim data/raw/paysim/transactions.csv --output data/generated/paysim.jsonl`

Input must be in chronological step order. One step is represented as one hour
from an explicitly artificial epoch. Missing numeric balances are omitted; invalid
amounts, identities, steps or labels are rejected and counted. Cold-start customers
have no invented normal-amount baseline. Derived baselines use prior records only.
`isFraud` is ground truth; `isFlaggedFraud` is never a predictive feature.
