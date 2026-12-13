"""Scoped screening hypotheses, separate from proof of malicious intent.

V3 stays immutable for reproducible comparisons. All inherited citation validation,
disagreement review and analyst authorization safeguards remain enabled.
"""
from backend.app.agents.workflow import Workflow
from backend.app.schemas.events import Investigation


SCREENING_TASK = '''Investigate the supplied observations as security SCREENING,
not criminal attribution or proof of an attack. Return a provisional category:
NORMAL means no supported suspicious pattern; SUSPICIOUS_TRANSACTION means a
payment record warrants fraud review; NETWORK_ANOMALY means a flow warrants
network-security review. A suspicious category does NOT assert confirmed fraud,
confirmed DDoS, malware identity, or permission to block. Distinguish that
provisional category from what remains unverified in the narrative and alternatives.
For application events, use the appropriate existing threat category.

Evaluate the numeric observations and any supplied domain-specialist evidence
together. The specialist is fallible supporting evidence, never ground truth.
Do not blindly copy it: name contradictory observations when disagreeing. Lack
of packet payloads, a campaign timeline, customer intent or real-world identity
limits confirmation and response, but does not by itself invalidate flow-level
or transaction-level screening. Use INSUFFICIENT EVIDENCE when measurements are
missing/invalid, outside the detector's scope, or conflicting evidence prevents
even a provisional screening decision. Do not invent context or observations.

Every claim must cite exact event_ids from the input. Only use source_ids from
the supplied sources, never a source title, event ID or a fabricated identifier.
Use empty source_ids for direct observations. Explain which observations and
specialist evidence support the screening hypothesis and which alternatives
need an analyst. Sources supply guidance, not labels. Human approval is still
required before every consequential response.'''


class ScreeningWorkflow(Workflow):
    def investigate(self, state):
        if self.settings.app_mode != 'live':
            return super().investigate(state)
        result=self.model.invoke(Investigation, {
            'task': SCREENING_TASK,
            'decision_scope': 'Provisional security screening; not confirmation or autonomous response',
            'events': state['events'],
            'alert': state['alert'],
            'sources': state.get('retrieved_evidence', []),
        })
        return {'investigation': result.model_dump(), 'usage': self.model.usage.copy()}

    def assess(self, state):
        result=super().assess(state)
        if 'decision' in result:
            result['decision']['scope']='provisional_security_screening'
            result['decision']['attack_confirmed']=False
            result['decision']['reason']='Provisional screening with citation and specialist-agreement checks; confirmation and enforcement require analyst review.'
        return result
