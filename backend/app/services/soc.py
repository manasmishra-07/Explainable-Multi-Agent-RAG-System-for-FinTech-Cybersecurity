import threading
import uuid
from datetime import timedelta
from sqlalchemy import select
from backend.app.database.models import Event, Incident, Alert, AgentRun, Evidence, Recommendation, Audit, User
from backend.app.schemas.events import SecurityEvent
from backend.app.detection.rule_engine import RuleEngine
from backend.app.detection.hybrid import HybridDetector
from backend.app.detection.correlation import correlate
from backend.app.agents.workflow import Workflow
from backend.app.services.model_runtime import RuntimeModelService, public_failure, provider_status


class SOCService:
    def __init__(self, settings, sessions, index):
        self.settings, self.sessions, self.index = settings, sessions, index
        self.rules = HybridDetector(settings)
        self.ingest_lock = threading.Lock()
        self.job_lock = threading.Lock()

    def ingest(self, events):
        created, accepted, inserted = [], 0, []
        with self.ingest_lock, self.sessions.begin() as session:
            for event in sorted(events, key=lambda e: (e.timestamp, e.event_id)):
                existing = session.get(Event, event.event_id)
                if existing:
                    if existing.payload != event.model_dump(mode='json'):
                        raise ValueError(f'Event ID {event.event_id} already has different contents')
                    continue
                if not session.get(User, event.user_id):
                    session.add(User(id=event.user_id, payload={'fictional': event.source.startswith('FINPAY'), 'baseline': event.features.get('normal_transaction_mean')}))
                session.add(Event(id=event.event_id, user_id=event.user_id, timestamp=event.timestamp, payload=event.model_dump(mode='json')))
                session.flush()
                accepted += 1
                inserted.append(event)
            anchors = {}
            for event in inserted:
                if event.user_id not in anchors or event.timestamp > anchors[event.user_id].timestamp:
                    anchors[event.user_id] = event
            for anchor in anchors.values():
                lower = anchor.timestamp - timedelta(minutes=self.rules.rules['window_minutes'])
                stored = session.scalars(select(Event).where(Event.timestamp >= lower, Event.timestamp <= anchor.timestamp)).all()
                correlated = correlate([SecurityEvent.model_validate(e.payload) for e in stored], anchor, self.rules.rules['window_minutes'])
                if not correlated: continue
                alert = self.rules.detect(correlated)
                if (alert['predicted_label'] != 'RISKY' and not alert.get('review_required')) or session.get(Incident, alert['incident_id']): continue
                pending = session.scalars(select(Incident).where(Incident.status == 'pending')).all()
                ids = {e.event_id for e in correlated}
                prior = next((i for i in pending if i.payload['alert']['user_id'] == alert['user_id'] and {e['event_id'] for e in i.payload['events']} & ids), None)
                if prior:
                    alert['incident_id'], alert['alert_id'] = prior.id, prior.payload['alert']['alert_id']
                    prior.payload = {'incident_id': prior.id, 'events': [e.observed() for e in correlated], 'alert': alert, 'agent_trace': [], 'mode': self.settings.app_mode}
                    session.get(Alert, alert['alert_id']).payload = alert
                else:
                    payload = {'incident_id': alert['incident_id'], 'events': [e.observed() for e in correlated], 'alert': alert, 'agent_trace': [], 'mode': self.settings.app_mode}
                    session.add(Incident(id=alert['incident_id'], status='pending', payload=payload))
                    session.flush()
                    session.add(Alert(id=alert['alert_id'], incident_id=alert['incident_id'], payload=alert))
                    created.append(alert['incident_id'])
            session.add(Audit(id=str(uuid.uuid4()), payload={'action': 'events_ingested', 'accepted': accepted, 'incident_ids': created}))
        return {'accepted': accepted, 'incident_ids': created}

    def reserve(self, incident_id):
        with self.job_lock, self.sessions.begin() as session:
            row = session.get(Incident, incident_id, with_for_update=True)
            if not row: raise KeyError(incident_id)
            if row.status == 'running': return False
            derived = ('investigation', 'assessment', 'decision', 'recommendations', 'retrieved_evidence', 'usage', 'agent_trace', 'current_agent', 'current_agent_status', 'error', 'error_code')
            previous = {key: row.payload[key] for key in derived if key in row.payload}
            if previous:
                session.add(Audit(id=str(uuid.uuid4()), payload={'action': 'investigation_previous_attempt', 'incident_id': incident_id, 'mode': row.payload.get('mode'), 'status': row.status, 'outputs': previous}))
            row.status = 'running'
            row.payload = {**{key:value for key,value in row.payload.items() if key not in derived}, 'mode': self.settings.app_mode, 'workflow_version': self.settings.workflow_version, 'agent_trace': [], 'current_agent': 'queued', 'error': None}
        return True

    def investigate(self, incident_id):
        def progress(state, node, status):
            with self.sessions.begin() as session:
                row = session.get(Incident, incident_id)
                if 'alert' in state:
                    state = {**state, 'alert': {**state['alert'], 'alert_id': original_alert_id, 'incident_id': incident_id}}
                row.payload = {**row.payload, **state, 'current_agent': node, 'current_agent_status': status}
        try:
            with self.sessions() as session:
                row = session.get(Incident, incident_id)
                # Progress from a previous attempt may contain a recalculated ID.
                # The persisted relationship is authoritative across retries.
                persisted_alert = session.scalar(select(Alert).where(Alert.incident_id == incident_id))
                if persisted_alert is None:
                    raise ValueError('Incident has no persisted alert')
                original_alert_id = persisted_alert.id
                events = [SecurityEvent.model_validate(e) for e in row.payload['events']]
            workflow = Workflow
            if self.settings.workflow_version == 'v4':
                from backend.app.agents.workflow_v4 import ScreeningWorkflow
                workflow = ScreeningWorkflow
            runner = workflow(self.settings, self.index, progress)
            runner.model = RuntimeModelService(self.settings)
            result = runner.run(events, incident_id)
            result['workflow_version'] = self.settings.workflow_version
            result['incident_id'] = incident_id
            with self.sessions.begin() as session:
                row = session.get(Incident, incident_id)
                result['alert']['alert_id'], result['alert']['incident_id'] = original_alert_id, incident_id
                row.payload, row.status = result, 'completed'
                session.get(Alert, original_alert_id).payload = {**result['alert'], 'status': 'completed'}
                for cls, key in [(AgentRun, 'agent_trace'), (Evidence, 'retrieved_evidence'), (Recommendation, 'recommendations')]:
                    for item in session.scalars(select(cls).where(cls.incident_id == incident_id)).all(): session.delete(item)
                    for item in result.get(key, []): session.add(cls(id=str(uuid.uuid4()), incident_id=incident_id, payload=item))
                session.add(Audit(id=str(uuid.uuid4()), payload={'action': 'investigation_completed', 'incident_id': incident_id, 'mode': self.settings.app_mode}))
        except Exception as exc:
            code, message = public_failure(exc, self.settings.llm_provider)
            with self.sessions.begin() as session:
                row = session.get(Incident, incident_id)
                row.status = 'failed'
                row.payload = {**row.payload, 'error': message, 'error_code': code}
                session.add(Audit(id=str(uuid.uuid4()), payload={'action': 'investigation_failed', 'incident_id': incident_id, 'error_type': type(exc).__name__, 'provider_status': provider_status(exc)}))
