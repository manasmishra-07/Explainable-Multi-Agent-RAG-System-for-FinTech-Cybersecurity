# V4: provisional screening versus forensic confirmation

## Hypothesis and scope

The completed V3 run often returns insufficient evidence for an attack because an isolated benchmark record cannot establish malicious intent. The benchmark target is statistical screening, not attribution. V4 explicitly separates these tasks. It asks the investigation agent to classify a provisional suspicious pattern, explain the supporting measurements, and keep confirmation limitations in its narrative and alternatives.

The specialist remains fallible evidence. Invalid/missing citations, missing domain telemetry and disagreement still lead to review. All responses still require analyst approval. V4 does not replace uncertain LLM outputs with classifier predictions. The output explicitly records `attack_confirmed: false` and `scope: provisional_security_screening`.

V3 inference code and measured outputs remain unchanged. V4 is implemented as a subclass, selected by `WORKFLOW_VERSION=v4`; default remains V3 until development acceptance. Conventional trained artifacts, calibration, thresholds and baseline scores are not modified.

## Frozen development and test protocol

- Seed: 20261207, selected without looking at model predictions.
- Development: four validation-partition records per domain (two per class); V3 and V4 run paired. This small check tests the task interpretation, not generalization.
- Development acceptance, specified before completion: fewer reviews overall, no additional incorrect definitive predictions, no loss of correct attack decisions, all stage executions complete. A failed check requires development-only diagnosis and a separately versioned protocol before testing.
- Test: 64 records per domain, 32 per class, excluding earlier live experiment rows. No inference tuning after test begins.
- Matched configurations: specialist detector, scoped classifier + single RAG call, V4 multi-agent. The one-call control receives exactly the same screening task, observations, retrieval and specialist evidence as V4 investigation.
- The full test represents 384 logical Gemini calls (one call for the control and two for multi-agent per case). Identical investigation requests share a cache, reducing unique successful test requests to 256; failed provider attempts are logged separately. Shared pacing remains at least 15 seconds between requests. Quota/authentication pauses retain successful request caches; no key rotation is used.
- The model is the existing configured Gemini model; the specialist artifacts and local retrieval mode are unchanged.
- Test records come from already aggregate-evaluated benchmark partitions. They are new live cases, **not independently acquired external data**. PaySim is simulated; CIC covers one Friday DDoS capture.
- Primary operational summaries: correct / all planned, attack recall including reviews, coverage and review count. Conditional accuracy and macro F1 are secondary and explicitly labeled. API time excludes pacing; tokens include both agent calls.
- Classifier-plus-RAG is a matched control; older V3 live scores on different records are not a paired causal comparison with this test. Paired V3/V4 comparison is limited to development records.

## Commands

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_screening_v4
.\.venv\Scripts\python.exe -u -m scripts.evaluate_screening_v4 --phase development --max-new-calls 40
.\.venv\Scripts\python.exe -u -m scripts.evaluate_screening_v4 --phase test --max-new-calls 400
.\.venv\Scripts\python.exe -m scripts.report_screening_v4
```

Run only one evaluator per phase. Rerunning the same command preserves successful outputs and cached model requests. Frozen manifests reject changed inference code or samples.

## Defensible comparison

PaySim's class imbalance explains how logistic regression and SVM can exceed 99% accuracy yet recover under half of fraud cases. The nonlinear classifiers genuinely have high recall/F1 on the full-feature benchmark; they are not deliberately weakened. Removing post-transaction information in the separately reported feature ablation reduces macro F1, revealing the effect of feature availability.

Conventional classifiers are much faster. V4 is an investigation layer around a capable detector, not a justified replacement for fast classification. Its implemented additional functions are evidence retrieval, structured observations/alternatives, auditable stages and analyst-approved response integration. Independent explanation-quality, analyst-productivity, energy and production-generalization advantages have not been established.

## Final measured outcome — 8 December 2026

The frozen test completed all 384 configuration-case outputs: three configurations on 64 PaySim and 64 CIC records. The final audit recomputed every score from saved outputs, verified unique records, balanced labels, unchanged inference files and samples, five completed stages, and identical paired investigation inputs/outputs. Temporary provider 503 failures were resumed from checkpoints without changing the protocol.

| Dataset | Method | Correct / all 64 | Attack recall including review | Review cases | Conditional macro F1 |
|---|---|---:|---:|---:|---:|
| PaySim | Specialist | 64/64 (100%) | 100% | 0 | 100% |
| PaySim | Scoped classifier + RAG | 62/64 (96.88%) | 100% | 0 | 96.87% |
| PaySim | V4 multi-agent | 62/64 (96.88%) | 100% | 2 | 100% |
| CIC | Specialist | 64/64 (100%) | 100% | 0 | 100% |
| CIC | Scoped classifier + RAG | 57/64 (89.06%) | 81.25% | 6 | 98.26% |
| CIC | V4 multi-agent | 57/64 (89.06%) | 81.25% | 7 | 100% |

Conditional metrics exclude review cases. Multi-agent achieved 119 correct decisions across 128 cases (92.97%), with nine reviews. It did not improve all-case correctness over the matched one-call control. Its review gate converted three false positive decisions into review cases (two PaySim, one CIC); six CIC attacks also remained under review. That is a measured selective-decision trade-off, not proof of superior classification accuracy. These small reused-partition results do not establish production generalization.

## Application verification

The live SOC uses V4. Forty-four SOC backend tests and 35 Django tests passed, and the SOC frontend production build passed. A real local acceptance flow created a PostgreSQL customer, delivered five failed logins to the SOC, completed five stages with two LLM calls, and enforced a login restriction only after analyst approval. Both frontends, Django admin and SOC readiness returned HTTP 200 on 8 December.

An overnight PostgreSQL connection interruption exposed a delivery-worker recovery problem. The watch command now reconnects after operational connection errors, retaining pending events; two additional focused tests verify recovery and one-shot error propagation. The worker has been restarted. No real-money processing or public production deployment is claimed. The earlier PDF report is a historical snapshot and must use these final results if revised for submission.
