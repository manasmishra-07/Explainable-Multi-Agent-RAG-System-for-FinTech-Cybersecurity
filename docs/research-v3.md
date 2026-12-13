# Research revision, 4 December 2026

## What changed

The five-stage graph remains detection → enrichment → investigation → risk → response. Every explicit investigation, including initially SAFE cases, executes all stages. A missing specialist for external telemetry, an uncited live conclusion, an invalid citation, an explicit abstention, or a disagreement requires review. Citation existence is not semantic verification. Recommendations remain non-executable until the existing analyst approval and enforcement flow accepts them.

Live requests now share a local cross-process, per-provider/model pacing schedule with a minimum 15-second interval. Provider SDK retries are disabled so retries do not bypass pacing. The V3 evaluator bounds retries, stops on authentication/quota errors, caches completed structured calls, and resumes without repeating successful investigation calls after a later response-stage failure. API latency and pacing are recorded separately. A process interruption can still lose an in-flight request before its cache commit.

## Risk assessment

The original policy priority score remains explicitly separate from model attack likelihood. A sigmoid probability mapping is fitted on half the existing validation partition; calibration is promoted only if Brier score improves on the other half. A decision threshold is selected there without test-label access. PaySim calibration was promoted. CIC calibration worsened validation Brier score and was correctly rejected; its score remains labeled uncalibrated.

These detectors apply only to their supported PAYSIM/CIC_IDS telemetry. They must not be applied to FinPay login events without suitable labeled application data. There are no validated impact/severity labels, so no claim of learned business severity is made. Maximum per-event likelihood is not a calibrated joint probability for a multi-event incident. Existing application-event scores remain transparent policy rules.

## Baselines and protocol

Five added baselines: majority-class dummy, logistic regression, Linear SVM, decision tree, Random Forest. They use the same training rows as the existing gradient-boosting specialist. Imputation/scaling are fitted on training only. Two predefined configurations per trained baseline are selected by validation macro F1; decision thresholds use validation attack F1. Dummy always predicts the training majority. No test-based tuning is performed in this revision.

PaySim training uses 153,401 records (150,000 benign plus all 3,401 training fraud records), with chronological step boundaries 300 and 500. The full test contains 300,799 records. CIC training uses 132,833 deduplicated records; its full test contains 44,645. CIC uses a feature-group hash partition from a single Friday DDoS capture, not a cross-network or chronological generalization test.

V3 live comparison freezes 64 records per dataset, 32 per class, excluding earlier V2 live records. Six configurations: rule-based, specialist, single LLM, RAG-only, classifier + single RAG call, and multi-agent RAG. The classifier + RAG baseline controls for the extra specialist evidence available to the multi-agent system. Conventional models are also scored on these exact records. The previous aggregate evaluation already touched the test partition; these are newly sampled benchmark cases, NOT a new independent external validation. The classifier results cannot be presented as results of the LLM.

The full live plan requires approximately 640 successful generation calls plus any retries. The evaluator's default invocation cap is 400; it stops at quota/authentication errors and stores its state. Do not rotate keys to evade quotas. Rerun the same command after quota is available. The UI displays completion status, decision accuracy/F1, coverage, abstentions, and correct/planned. Partial results are not a final superiority claim.

## Commands (PowerShell, project root)

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe finpay_backend/manage.py test finpay_backend.core --settings=finpay_backend.config.test_settings --noinput
.\.venv\Scripts\python.exe -u -m scripts.evaluate_v3 --max-new-calls 400
.\.venv\Scripts\python.exe -m scripts.report_v3
```

For an unreliable connection, use `python -u -m scripts.resume_v3 --max-new-calls 500 --max-restarts 3` instead of running the evaluator directly. It resumes bounded transport failures sequentially and refreshes the report after each exit. It does not retry quota/authentication pauses. Do not run both commands simultaneously. Model-library versions in the backend Docker lock now match the trained local artifacts; deployment itself has not yet been verified.

On 5 December, a transient Windows/OneDrive permission failure interrupted an atomic checkpoint rename. The resume command now launches a storage-only adapter (`scripts.run_frozen_v3`) which retries PermissionError on atomic replace, bounded to ten attempts. This does not modify frozen inference, prompts, samples, scoring or the request-cache identity. No successful model calls are discarded.

Baselines are already checkpointed under research/models/v3. Re-running `python -m scripts.benchmark_classical paysim` or `cicids2017` restores completed models only if the frozen protocol matches. Do not edit inference code or model artifacts during a frozen live run. The evaluator refuses to mix different hashes. Keep V1/V2 archives intact.

After restarting the SOC backend/frontend, Evaluation → external benchmarks includes the V3 comparison. Incident risk panels distinguish likelihood from policy priority. The backend default model version is V3; `DOMAIN_MODEL_VERSION=v2` restores V2 artifacts if needed. Old saved incidents retain their original results until explicitly investigated again.

## Additional evaluation audit (6 December)

The data audit (`research/results/v3/design_audit.json`) verifies original row separation and feature allowlists. PaySim has 307 test rows with identical numeric features to training rows; CIC has zero. Identical features can represent separate transactions and are not automatically proof of duplicated events. No original row IDs overlap between the actual training and test sets. V3 live records do not overlap the previous V2 live records.

A secondary PaySim feature-availability experiment removes destination/origin post-transaction balances and both balance residuals for every classifier. Results are saved separately in `research/results/preauthorization/results.json`; production artifacts and the frozen live comparison are unchanged. Macro F1 is 65.85% for logistic regression, 66.33% for Linear SVM, 89.70% for decision tree, 90.69% for Random Forest and 90.79% for gradient boosting. Overall accuracy remains above 99% because the test set is heavily imbalanced. This ablation assumes pre-transaction balances are available to the operator and does not demonstrate live payment authorization performance. It is not an LLM experiment.

The report now includes balanced accuracy, macro F1 and fraud recall alongside overall accuracy. These measures are not interchangeable. No dataset or baseline was altered to make multi-agent appear superior. Independent semantic explanation quality and analyst productivity remain unmeasured.

## Related-work comparison

| Prior work | Relevant problem | Our approach and remaining limitation |
|---|---|---|
| MA-IDS — https://arxiv.org/html/2604.05458v1 | Multi-agent RAG versus traditional detectors | Adds matched classical baselines and specialist-only ablation. Different tasks prevent direct score ranking. |
| CyberRAG — https://arxiv.org/html/2507.02424 | Classifier plus RAG; reliance on upstream evidence | Similar hybrid architecture; connected analyst-approved FinPay actions. No new zero-day claim. |
| Chou et al. — https://www.mdpi.com/2224-2708/15/2/32 | ML detection and LLM incident reporting | Separates classifier and generation evaluation, records incomplete work. Independent report-quality scoring still pending. |
| Audit-LLM — https://arxiv.org/html/2408.08902 | Tool-grounded investigations; mitigation knowledge | Retrieves playbooks/policies/MITRE. Does not implement or claim their independent debate mechanism. |
| CORTEX — https://arxiv.org/html/2510.00311 | Triage quality versus multi-agent cost | Captures tokens and unpaced API time. No latency advantage assumed; local scheduling is not provider compute measurement. |
| Cadet et al. — https://arxiv.org/html/2603.18196v1 | Evidence retrieval for incident reconstruction | Preserves event/source references; semantic entailment and attack-chain recall not yet independently evaluated. |
| AgCyRAG — https://ceur-ws.org/Vol-4079/paper11.pdf | Structured knowledge and human validation | Uses source-backed explanations and approval; does not have their graph-query architecture. |
| AutoBnB-RAG — https://arxiv.org/html/2508.13118 | Simulation-based incident-response evaluation | Connects a running payment application to response controls. Fictional funds remain a sandbox, not a deployed bank. |
| AIDA — https://arxiv.org/html/2610.10608 | Investigation reliability and evidence challenge | Requires review on disagreements/missing evidence. Does not yet have independent challenger/judge validation. |
| AIDR — https://arxiv.org/html/2512.08169 | Cost and cross-domain performance | Reports per-domain metrics and resource proxies; no cloud-edge expert routing or measured energy savings. |

This addresses selected engineering gaps, not all limitations of all ten papers. Stronger external generalization needs a separately acquired dataset/capture, frozen preprocessing and blind evaluation. Human-reviewed explanation/action quality, adversarial/prompt-injection evaluation, load tests, deployment hardening, operational monitoring, backups and recovery validation remain prerequisites for a production claim. Existing unit/integration tests do not establish production readiness.
