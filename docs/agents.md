# Five-agent workflow

`backend/app/agents/workflow.py` defines a typed LangGraph State and five nodes:

1. Detection computes rule signals and initial risk from observed events.
2. Enrichment forms a signal query and obtains Qdrant evidence.
3. Investigation returns a Pydantic threat hypothesis, narrative, claims, alternatives
   and proposed technique IDs. Live mode uses LangChain ChatOpenAI structured output.
4. Risk finalizes deterministic scores and validates references. Only known event/source
   IDs are accepted. Live claim entailment remains unverified and visible to analysts.
5. Response returns structured recommendations with human approval enforced and no
   executable tool attached. Invalid source IDs are removed and visibly flagged.

SAFE detection routes to END for monitoring. Other cases traverse all five nodes.
The no-RAG and no-risk ablations preserve graph structure but disable the corresponding
function. Node traces record actual runtime; UI polling does not simulate delays.
Connection/timeout retries are bounded, provider calls have their own timeout/retry
limit, and failures are persisted instead of silently reported as successful demo runs.

Offline mode substitutes deterministic investigation/response functions and clearly
labels that fact. It verifies orchestration and UI without an API key; it cannot prove
multi-agent LLM research benefits. Risk cannot be overridden by model output.

MITRE acceptance is intentionally conservative: T1110 requires repeated-login evidence
and a retrieved official T1110 source. Other proposals remain rejected/unvalidated
until specific behavioral validators are implemented. A classification is a hypothesis,
not proof of fraud or attribution.
