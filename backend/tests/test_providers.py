import json
import httpx
import pytest
from pydantic import ValidationError

from backend.app.config.settings import Settings
from backend.app.agents.workflow import ModelService
from backend.app.rag.retriever import KnowledgeIndex
from backend.app.schemas.events import Investigation


def test_provider_requires_its_own_credentials():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_mode='live', llm_provider='gemini',
                 openai_api_key='test-openai', openai_model='test', analyst_token='private')
    settings = Settings(_env_file=None, app_mode='live', llm_provider='gemini',
                        gemini_api_key='test-gemini', analyst_token='private')
    assert settings.llm_model == 'gemini-2.5-flash'
    assert settings.llm_api_key.get_secret_value() == 'test-gemini'
    assert settings.llm_base_url.startswith('https://generativelanguage.googleapis.com/')


def test_gemini_structured_request_and_response(monkeypatch):
    import langchain_openai
    original = langchain_openai.ChatOpenAI
    def handle(request):
        assert request.url.host == 'generativelanguage.googleapis.com'
        assert request.headers['authorization'] == 'Bearer test-gemini'
        body = json.loads(request.content)
        assert body['model'] == 'gemini-2.5-flash'
        assert body['response_format']['type'] == 'json_schema'
        result = dict(predicted_threat='NORMAL', narrative='Synthetic response', claims=[], alternatives=[], mitre_techniques=[])
        return httpx.Response(200, json={'id':'mock', 'object':'chat.completion', 'created':0,
            'model':body['model'], 'choices':[{'index':0, 'finish_reason':'stop',
            'message':{'role':'assistant', 'content':json.dumps(result)}}],
            'usage':{'prompt_tokens':12, 'completion_tokens':12, 'total_tokens':24}})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        monkeypatch.setattr(langchain_openai, 'ChatOpenAI', lambda **kwargs: original(**kwargs, http_client=client))
        service = ModelService(Settings(_env_file=None, llm_provider='gemini', gemini_api_key='test-gemini'))
        assert service.invoke(Investigation, {'events':[]}).predicted_threat == 'NORMAL'
        assert service.usage[0]['total_tokens'] == 24


def test_gemini_embeddings_send_text_not_openai_token_ids(monkeypatch):
    import langchain_openai
    original = langchain_openai.OpenAIEmbeddings
    requests = []
    def handle(request):
        assert request.url.host == 'generativelanguage.googleapis.com'
        assert request.headers['authorization'] == 'Bearer test-gemini'
        body = json.loads(request.content)
        assert body['model'] == 'gemini-embedding-2'
        assert all(isinstance(item, str) for item in body['input'])
        requests.append(body)
        return httpx.Response(200, json={'object':'list', 'model':body['model'],
            'data':[{'object':'embedding','index':i,'embedding':[1.0,0.0,0.0]} for i in range(len(body['input']))],
            'usage':{'prompt_tokens':5,'total_tokens':5}})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        monkeypatch.setattr(langchain_openai, 'OpenAIEmbeddings', lambda **kwargs: original(**kwargs, http_client=client))
        index = KnowledgeIndex(Settings(_env_file=None, embedding_provider='gemini', gemini_api_key='test-gemini'), memory=True)
        try:
            index.index([dict(source_id='P', source_type='PLAYBOOK', title='Login', text='Review failed logins.')])
            assert index.search('login')[0]['retrieval_mode'] == 'semantic'
            assert len(requests) == 2
        finally:
            index.close()
