# Implementation record

## Live Gemini verification — 27 October 2026

After the user confirmed key replacement, the single-incident live smoke test passed
using gemini-3.1-flash-lite with lexical-demo retrieval. All five agents completed,
and structured recommendations retained mandatory human review. Report:
research/results/live_smoke.json. This is an integration result, not an accuracy
benchmark or semantic-grounding validation. The local .env selects this model while
retaining APP_MODE=demo. The earlier gemini-2.5-flash request returned HTTP 404 at
Google's chat/completions endpoint despite appearing in its model list. No billing
settings were changed. Semantic embeddings and full live comparisons remain untested.

## Gemini integration — 27 October 2026

Added explicit OpenAI/Gemini provider selection, separate secret keys, Google endpoint
routing, structured generation, and Gemini semantic embeddings. Google embeddings
send text rather than OpenAI token IDs. Index identities include provider/model.
Settings/API responses and evaluation provenance select the actual configured model.
Compose and configuration examples include both providers.

All 24 tests pass, including mocked Google HTTP requests for generation and embeddings;
these tests do not prove real account/model access. Live Gemini validation is pending
replacement of a key exposed in a screenshot. No Gemini requests were sent. The local
analyst token was rotated without printing it; the app remains in demo mode with
lexical retrieval. First live smoke testing will use Gemini generation and local
retrieval; semantic retrieval can be enabled separately after the connection works.

The 16-page concept PDF and the full pasted specification were read before coding.
The starting workspace was empty; no reusable code or AGENTS.md was present.

The detailed request takes precedence over the PDF's options: React/Vite,
Qdrant, OpenAI via environment configuration, no neural detection models,
qualitative confidence until calibration, PaySim plus separate optional CIC-IDS,
official MITRE STIX and NIST Rev. 3, and ten implementation phases.

Order: foundation; synthetic data; adapters; detection; knowledge/RAG; five-agent
graph; API/persistence; dashboard; experiments; integration/deployment/docs.

Runtime validation is recorded separately from implementation. Docker was not
available on PATH at initial inspection. No API key is assumed. External datasets
are never replaced with fabricated benchmark files.

## Implemented

All ten implementation areas now have code and documentation: foundation and
configuration; seeded synthetic events; streaming PaySim and optional CIC adapters;
rule detection and explainable risk; official MITRE/NIST ingestion and Qdrant RAG;
five-agent LangGraph workflow; authenticated FastAPI persistence; React dashboard;
evaluation/baseline/ablation runners; Docker configuration and operating guides.
This is a research prototype, not a production financial security system.

## Verified locally — 16 October 2026

- Python test suite: 21 passed, including API, detection, adapters, retrieval,
  workflow, metrics, and data integrity checks.
- TypeScript and Vite production build passed.
- Offline evaluation rerun: 128 held-out synthetic scenarios; accuracy 0.9375,
  precision 1.0, recall 0.857143, F1 0.923077. Confusion counts: TP 48, TN 72,
  FP 0, FN 8. These are synthetic rule results, not LLM benchmark results.
- Global lexical retrieval: 10 labeled queries, Hit@5 0.70, Recall@5 0.65,
  MRR@5 0.553333. Generated plots and raw outputs are in research/.
- Browser: connected overview, account-takeover investigation rerun, five completed
  agents, diverse source package, playbook references on recommendations, analyst
  feedback saved, and incident JSON downloaded successfully.
- Browser evaluation page shows measured values and explicitly marks all three
  live LLM architectures Not Run.
- Desktop and 390px mobile layout inspected. Fixed mobile overflow caused by the
  workflow summary. After the fix, document width equals scroll width (375 CSS px
  excluding scrollbar); tables retain their own scroll containers. Screenshots are
  in docs/screenshots/.

Investigation retrieval reserves slots for playbooks, policy, history, MITRE, NIST,
and system documentation; historical reports cannot consume every slot. The same
policy is used for the RAG-only comparison. Global retrieval metrics remain global
ranking metrics. Existing content-addressed collections are reused without another
embedding call when their chunk count is unchanged.

## Still requires external configuration or review

- Live OpenAI generation/semantic embeddings and paid baseline comparisons have
  not run. Configure private credentials and explicit models locally as documented.
- Docker/Postgres/server-Qdrant deployment has not run: Docker is unavailable in
  the inspected environment. Compose configuration alone is not runtime proof.
- Real PaySim/CIC files were not supplied. Adapter tests use small fixtures;
  external dataset performance is unmeasured.
- Human grounding, entailment, response quality and calibration review is pending.
  Citation existence does not establish that a claim follows from the passage.
- The print control exists; physical printing/PDF print-dialog output was not tested.

Do not present this record as evidence of production readiness or of a multi-agent
performance advantage. Responses remain recommendations with human review.
