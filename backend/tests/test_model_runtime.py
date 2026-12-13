from unittest.mock import patch
import pytest
from backend.app.services.model_runtime import RuntimeModelService, public_failure


class ProviderFailure(Exception):
    def __init__(self, code):
        self.status_code = code


def test_temporary_failure_retries_same_request():
    result = object()
    with patch('backend.app.services.model_runtime.ModelService.invoke', side_effect=[ProviderFailure(503), result]) as invoke, patch('backend.app.services.model_runtime.time.sleep'):
        assert RuntimeModelService(None).invoke('schema', {'event':'same'}) is result
        assert invoke.call_count == 2
        assert invoke.call_args_list[0] == invoke.call_args_list[1]


@pytest.mark.parametrize('code,attempts', [(503,3),(429,1),(401,1),(400,1)])
def test_retries_bounded_and_no_quota_or_auth_retry(code, attempts):
    with patch('backend.app.services.model_runtime.ModelService.invoke', side_effect=ProviderFailure(code)) as invoke, patch('backend.app.services.model_runtime.time.sleep'):
        with pytest.raises(ProviderFailure):RuntimeModelService(None).invoke('schema', {})
        assert invoke.call_count == attempts


def test_safe_provider_message():
    code, message = public_failure(ProviderFailure(503), 'gemini')
    assert code == 'provider_unavailable'
    assert 'Gemini' in message and '503' in message and 'No demo result' in message
