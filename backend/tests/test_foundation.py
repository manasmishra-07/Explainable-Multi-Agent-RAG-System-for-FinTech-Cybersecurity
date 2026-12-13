import pytest
from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.config.settings import Settings
from backend.app.database.models import connect, User, Base


def test_health(tmp_path):
    from backend.app.rag.retriever import KnowledgeIndex
    settings = Settings(_env_file=None, database_url=f'sqlite:///{tmp_path}/health.db')
    index = KnowledgeIndex(settings, memory=True)
    with TestClient(create_app(settings, index)) as client:
        assert client.get('/api/health').json()['response_execution'] is False
    index.close()


def test_live_requires_configuration():
    with pytest.raises(ValueError):
        Settings(_env_file=None, app_mode='live', openai_api_key='', openai_model='')


def test_database_roundtrip(tmp_path):
    engine, factory = connect(f'sqlite:///{tmp_path}/test.db')
    with factory.begin() as session:
        session.add(User(id='U-001', payload={'fictional': True}))
    with factory() as session:
        assert session.get(User, 'U-001').payload['fictional']
    assert {'users', 'events', 'incidents', 'alerts', 'agent_runs', 'evidence',
            'recommendations', 'feedback', 'audit_history', 'response_actions'} <= set(Base.metadata.tables)
    engine.dispose()
