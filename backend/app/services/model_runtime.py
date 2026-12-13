"""Live-service transport recovery; frozen research workflows remain unchanged."""
import time
import re
from backend.app.agents.workflow import ModelService


def provider_status(exc):
    status = getattr(exc, 'status_code', None)
    if isinstance(status, int):
        return status
    match = re.search(r'(?:Error code:|HTTP)\s*(\d{3})', str(exc))
    return int(match.group(1)) if match else None


def public_failure(exc, provider):
    status = provider_status(exc)
    name = provider.title()
    if status in (500, 502, 503, 504):
        return 'provider_unavailable', f'{name} is temporarily unavailable or overloaded (HTTP {status}). Automatic retries were exhausted. No demo result was substituted; retry later.'
    if status == 429:
        return 'provider_rate_limit', f'{name} rate or usage limit reached (HTTP 429). Wait for the quota to reset before retrying.'
    if status in (401, 403):
        return 'provider_auth', f'{name} rejected API access (HTTP {status}). Check the configured key and project permissions.'
    return 'investigation_failed', f'{type(exc).__name__}: investigation could not finish. No completed result is available for this attempt.'


class RuntimeModelService(ModelService):
    def invoke(self, schema, context):
        for attempt in range(3):
            try:
                return super().invoke(schema, context)
            except Exception as exc:
                transient = provider_status(exc) in (500, 502, 503, 504) or type(exc).__name__ in ('APITimeoutError', 'APIConnectionError', 'TimeoutError', 'ConnectionError')
                if not transient or attempt == 2:
                    raise
                time.sleep(10 * (attempt + 1))
