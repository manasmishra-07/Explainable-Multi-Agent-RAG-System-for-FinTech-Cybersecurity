from backend.app.agents.workflow import Workflow, ModelService
from backend.app.schemas.events import Investigation
from backend.app.detection.rule_engine import RuleEngine
from backend.app.rag.context import evidence_for_events
from backend.app.detection.hybrid import HybridDetector


def run(name, events, settings, index, **options):
    if name == 'Rule-based':
        return {'alert': RuleEngine().detect(events), 'agent_trace': [], 'usage': []}
    if name == 'Specialist detector':
        return {'alert': HybridDetector(settings).detect(events), 'agent_trace': [], 'usage': []}
    if name in ('Single LLM', 'RAG-only', 'Classifier + RAG'):
        if settings.app_mode != 'live': raise ValueError('LLM baselines require live mode')
        model = ModelService(settings)
        observed = [e.observed() for e in events]
        # Same observations for both single-model baselines; no rule prediction supplied.
        query = ' '.join(e.event_type for e in events) + ' ' + ' '.join(k for e in events for k, v in e.features.items() if v is True)
        sources = evidence_for_events(index,observed) if name != 'Single LLM' else []
        context = {'task': 'Classify the supplied observations. NORMAL is allowed. Cite actual event IDs for your conclusion; sources supply context, not ground truth. Missing evidence should be explicit.', 'events': observed, 'sources': sources}
        if name == 'Classifier + RAG':
            context['alert'] = HybridDetector(settings).detect(events)
        result = model.invoke(Investigation, context)
        return {'investigation': result.model_dump(), 'retrieved_evidence': sources, 'events': observed, 'usage': model.usage, 'agent_trace': []}
    if name not in ('Multi-Agent RAG', 'Without RAG', 'Without Risk Agent', 'Playbooks only', 'Playbooks + history', 'Without MITRE'):
        raise ValueError('Unknown architecture: '+name)
    return Workflow(settings, index, **options).run(events)
