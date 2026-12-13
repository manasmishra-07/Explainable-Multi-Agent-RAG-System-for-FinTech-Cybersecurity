from unittest.mock import patch
from backend.app.config.settings import Settings
from backend.app.rag.retriever import KnowledgeIndex


def test_remote_qdrant_receives_private_key():
    settings = Settings(_env_file=None, app_mode='demo', embedding_provider='local',
                        qdrant_url='https://cluster.example', qdrant_api_key='test-only-key')
    with patch('backend.app.rag.retriever.QdrantClient') as client:
        KnowledgeIndex(settings)
    client.assert_called_once_with(url='https://cluster.example', api_key='test-only-key', timeout=30)
    assert 'test-only-key' not in repr(settings)


def test_memory_evaluation_does_not_connect_to_cloud():
    settings = Settings(_env_file=None, app_mode='demo', embedding_provider='local',
                        qdrant_url='https://cluster.example', qdrant_api_key='test-only-key')
    with patch('backend.app.rag.retriever.QdrantClient') as client:
        KnowledgeIndex(settings, memory=True)
    client.assert_called_once_with(':memory:')
