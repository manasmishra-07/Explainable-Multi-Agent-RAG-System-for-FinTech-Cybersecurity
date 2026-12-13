from pathlib import Path
from typing import Literal
from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', extra='ignore')
    app_mode: Literal['demo', 'live'] = 'demo'
    database_url: str = 'sqlite:///./finpay.db'
    qdrant_url: str = ''
    qdrant_api_key: SecretStr = SecretStr('')
    qdrant_path: str = str(ROOT / 'data/qdrant')
    llm_provider: Literal['openai', 'gemini'] = 'openai'
    embedding_provider: Literal['local', 'openai', 'gemini'] = 'local'
    domain_model_version: Literal['v2', 'v3'] = 'v3'
    workflow_version: Literal['v3', 'v4'] = 'v3'
    llm_min_interval_seconds: float = 15
    gemini_api_key: SecretStr = SecretStr('')
    gemini_model: str = 'gemini-2.5-flash'
    gemini_embedding_model: str = 'gemini-embedding-2'
    openai_api_key: SecretStr = SecretStr('')
    openai_model: str = ''
    openai_embedding_model: str = 'text-embedding-3-small'
    analyst_token: SecretStr = SecretStr('finpay-local-demo')
    finpay_sentinel_service_token: SecretStr = SecretStr('')
    sentinel_finpay_service_token: SecretStr = SecretStr('')
    finpay_identity_url: str = 'http://127.0.0.1:8001'
    auth_provider: Literal['legacy', 'django'] = 'legacy'
    cors_origins: list[str] = ['http://localhost:5173', 'http://localhost:8080']

    @property
    def llm_model(self):
        return self.gemini_model if self.llm_provider == 'gemini' else self.openai_model

    @property
    def llm_api_key(self):
        return self.gemini_api_key if self.llm_provider == 'gemini' else self.openai_api_key

    @property
    def llm_base_url(self):
        return 'https://generativelanguage.googleapis.com/v1beta/openai/' if self.llm_provider == 'gemini' else 'https://api.openai.com/v1/'

    @model_validator(mode='after')
    def validate_live(self):
        if self.app_mode == 'live':
            if not self.llm_api_key.get_secret_value().strip() or not self.llm_model.strip():
                raise ValueError('Live mode requires the selected provider API key and model')
            if not self.analyst_token.get_secret_value().strip() or self.analyst_token.get_secret_value() == 'finpay-local-demo':
                raise ValueError('Live mode requires a private ANALYST_TOKEN')
        return self
