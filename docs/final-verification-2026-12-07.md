# Local verification and completed V3 evaluation — 7 December 2026

This record supersedes the early installation/status notes for the checks below. It establishes a working local research application, not a production banking or endpoint-security certification.

## Completed evaluation

The frozen V3 protocol completed all six configurations on 64 PaySim and 64 CIC-IDS2017 records: 768 unique configuration/record outputs. Each domain contains 32 normal and 32 attack/fraud records. The final resume used 20 new generation calls and reused successful checkpoints. No prediction, label, sample, inference prompt, model artifact or scoring rule was changed to improve a score.

`research/results/v3/summary.json` reports `complete`. `predictions.jsonl` contains the outputs; `report.html`, `classical_comparison.csv` and `paired_comparisons.json` contain the comparisons. The verification script recomputed every saved metric exactly and checked uniqueness, class balance, classification conversion and all five multi-agent stages.

The six conventional model configurations were previously evaluated on 300,799 PaySim and 44,645 CIC test rows. Their saved completed results remain available; these are classifier results, not the number of live LLM test cases. The pre-transaction feature ablation and calibration audits remain separate experiments.

| Dataset | Configuration | Answered / 64 | Decision accuracy | Decision macro F1 | Correct / all 64 |
|---|---|---:|---:|---:|---:|
| PaySim | Rule-based | 64 | 50.00% | 33.33% | 50.00% |
| PaySim | Specialist | 64 | 100.00% | 100.00% | 100.00% |
| PaySim | Single LLM | 52 | 90.38% | 90.35% | 73.44% |
| PaySim | RAG-only | 28 | 71.43% | 41.67% | 31.25% |
| PaySim | Classifier + RAG | 34 | 88.24% | 46.88% | 46.88% |
| PaySim | Multi-Agent RAG | 46 | 100.00% | 100.00% | 71.88% |
| CIC | Rule-based | 64 | 50.00% | 33.33% | 50.00% |
| CIC | Specialist | 64 | 100.00% | 100.00% | 100.00% |
| CIC | Single LLM | 29 | 65.52% | 39.58% | 29.69% |
| CIC | RAG-only | 8 | 100.00% | 50.00% | 12.50% |
| CIC | Classifier + RAG | 40 | 80.00% | 44.44% | 50.00% |
| CIC | Multi-Agent RAG | 32 | 100.00% | 50.00% | 50.00% |

All rows completed 64 cases. Answered excludes abstentions; an abstention is a completed review decision, not an unfinished API request. Macro F1 uses both predefined classes even when the answered subset contains only one class.

## Model diagnosis and interpretation

Multi-agent PaySim sends 18 cases for review; CIC sends 32. The PaySim review cases all contain an insufficient-evidence LLM result. Of the CIC review cases, 31 contain insufficient-evidence results; two have invalid citations (reasons can overlap). The specialist/LLM agreement gate appropriately prevents disagreement from being reported as an agreed conclusion.

The CIC answered cases are all normal. Its attack recall including review cases is 0%; PaySim's is 43.75%. Thus 100% decision accuracy does not establish perfect attack detection. The learned detector recognizes benchmark patterns while the investigation stage often declines to infer an attack from one isolated record. This is a remaining task-alignment/model-quality limitation, not a transport failure. It is not resolved by relabeling review decisions as correct, dropping difficult rows, removing review safeguards, or attributing specialist-only accuracy to the LLM.

The evaluation interface and exported HTML now include attack recall with abstentions alongside coverage. No claim that multi-agent universally outperforms the specialist or published studies is justified. A subsequent model revision needs a development-only protocol and a separate frozen evaluation; this completed result remains intact. Citation presence is checked, but independent semantic faithfulness and analyst-productivity measurements remain unavailable.

## Application verification

- SOC backend: 41 tests passed.
- Django/FinPay: 35 tests passed using isolated SQLite test settings.
- SOC frontend: TypeScript and Vite production build passed, including the final metrics-display change.
- FinPay frontend: Vite production build passed.
- Docker Desktop and the existing FinPay PostgreSQL container started successfully.
- SOC readiness, API docs, Django Admin and its stylesheet, and both frontend URLs returned HTTP 200.
- Authenticated overview, alerts, knowledge search, MITRE mapping and completed V3 evaluation APIs returned HTTP 200.
- Both frontend login interfaces were inspected in the in-app browser; SOC displayed Connected / Live model.
- Actual PostgreSQL-backed HTTP acceptance: test registration → five failed logins → persisted event delivery → SOC incident → five completed stages and two live Gemini calls → explicit SOC administrator approval → enforced login restriction. Incident: `INC-b22cb5bc9e4c4140`.
- A separate fictional test customer created a beneficiary and completed a 100-unit payment. Its wallet balance decreased by exactly 100 units. The customer token was denied SOC access (HTTP 403).

Machine-readable evidence: `research/results/v3/final_verification.json`. Test accounts are explicitly named `acceptance_13c467f9` and `payment_check_e42b98c4`; no real funds moved. The restriction applies only to the acceptance account. Credentials are not written to the evidence file.

## Local access

Keep Docker and the service processes running:

- SOC frontend: http://127.0.0.1:5175/
- FinPay frontend: http://127.0.0.1:5176/
- SOC API documentation: http://127.0.0.1:8000/docs
- Django administration: http://127.0.0.1:8001/admin/

The FinPay `deliver_events --watch` worker is running. Local checks were run with network permissions because the restricted shell could not connect to PostgreSQL or expose the initial service processes properly. No application networking protection was disabled.

The earlier 38-page PDF is a dated partial snapshot. Use the completed V3 comparison for current measurements; do not describe that PDF's 62/64 tables as the final results. No public deployment was performed in this phase.
