# Optional CIC-IDS2017 input

Get MachineLearningCSV from [the official UNB dataset page](https://www.unb.ca/cic/datasets/ids-2017.html).
Keep CSVs here, outside Git. Process one file at a time:

`python -m scripts.prepare_cicids data/raw/cicids2017/flows.csv --output data/generated/cic.jsonl`

Flow labels are held out from detection. Missing/nonfinite flow measurements are
omitted or counted as rejected. ML CSVs commonly omit source identity and time:
this adapter creates independent FLOW identities and synthetic ordering timestamps.
They must not be joined to PaySim or FinPay customers. This is an optional signal
source with a simple rate rule, not a claim of complete network attack detection.
The Adapter protocol permits a future UNSW-NB15 adapter; it is not required.
