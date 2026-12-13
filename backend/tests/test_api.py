from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.config.settings import Settings
from backend.app.rag.retriever import KnowledgeIndex
from backend.tests.test_detection import scenario


def test_api_investigation_persistence_feedback(tmp_path):
    settings = Settings(_env_file=None, database_url=f'sqlite:///{tmp_path}/api.db')
    index = KnowledgeIndex(settings, memory=True)
    app = create_app(settings, index)
    headers = {'Authorization': 'Bearer finpay-local-demo'}
    try:
        with TestClient(app) as client:
            assert client.get('/api/alerts').status_code == 401
            data = {'events': [e.model_dump(mode='json') for e in scenario('account_takeover')]}
            response = client.post('/api/events', json=data, headers=headers)
            assert response.status_code == 200, response.text
            iid = response.json()['incident_ids'][0]
            assert client.post('/api/events', json=data, headers=headers).json()['accepted'] == 0
            assert client.post(f'/api/incidents/{iid}/investigate', headers=headers).status_code == 202
            report = client.get(f'/api/incidents/{iid}', headers=headers).json()
            assert report['status'] == 'completed', report
            assert len(report['agent_trace']) == 5
            assert report['assessment']['risk_score'] == 100
            # A failed attempt can leave a recalculated alert ID in its progress.
            # Retrying must still update the originally persisted alert.
            from backend.app.database.models import Incident, Alert
            from sqlalchemy import select
            with app.state.sessions.begin() as session:
                row = session.get(Incident, iid)
                original_id = session.scalar(select(Alert).where(Alert.incident_id == iid)).id
                row.status = 'failed'
                row.payload = {**row.payload, 'alert': {**row.payload['alert'], 'alert_id': 'recalculated-missing-id'}}
            assert app.state.soc.reserve(iid)
            with app.state.sessions() as session:
                fresh = session.get(Incident, iid).payload
                assert not any(key in fresh for key in ('investigation', 'assessment', 'recommendations', 'decision', 'usage'))
                assert fresh['agent_trace'] == []
            app.state.soc.investigate(iid)
            retried = client.get(f'/api/incidents/{iid}', headers=headers).json()
            assert retried['status'] == 'completed', retried
            assert retried['alert']['alert_id'] == original_id
            duplicate = client.post('/api/events', json=data, headers=headers).json()
            assert duplicate == {'accepted': 0, 'incident_ids': []}
            data['events'][0]['amount'] = 999
            assert client.post('/api/events', json=data, headers=headers).status_code == 409
            assert client.post('/api/feedback', json={'incident_id': iid, 'verdict': 'needs_review'}, headers=headers).json()['saved']
            assert client.get('/api/evaluation/nonexistent', headers=headers).status_code == 404
            assert client.get('/api/evaluation/external').status_code == 401
            external = client.get('/api/evaluation/external', headers=headers)
            assert external.status_code == 200
            assert isinstance(external.json()['runs'], list)
            assert client.get('/api/evaluation/external_v3').status_code == 401
            assert 'classical' in client.get('/api/evaluation/external_v3', headers=headers).json()
            assert client.get('/api/evaluation/external_v4').status_code == 401
            assert set(client.get('/api/evaluation/external_v4', headers=headers).json()) == {'development', 'test'}
            assert client.get('/api/health/ready').status_code == 200
            assert client.get('/api/knowledge/mitre').status_code == 401
            catalog = client.get('/api/knowledge/mitre', headers=headers).json()
            assert catalog and all(t['source_type'] == 'MITRE' for t in catalog)
            assert all('mapped_incidents' in t and 'tactic' in t for t in catalog)
            assert all(set(t['mapped_incidents']) <= {iid} for t in catalog)
        with TestClient(app) as client:
            assert client.get(f'/api/incidents/{iid}', headers=headers).json()['status'] == 'completed'
    finally:
        index.close()
