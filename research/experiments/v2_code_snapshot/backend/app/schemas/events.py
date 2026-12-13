from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from backend.app.detection.domain_features import OBSERVED_KEYS


class SecurityEvent(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    event_id: str = Field(min_length=1, max_length=100)
    timestamp: datetime
    source: str = Field(max_length=50)
    event_type: str = Field(max_length=80)
    user_id: str = Field(min_length=1, max_length=100)
    device_id: str | None = None
    ip_address: str | None = None
    amount: float | None = Field(default=None, ge=0)
    transaction_id: str | None = None
    severity: str | None = None
    features: dict[str, Any] = Field(default_factory=dict)
    ground_truth: str | None = None
    scenario_id: str | None = None

    @field_validator('timestamp')
    @classmethod
    def utc(cls, value):
        if value.tzinfo is None:
            raise ValueError('Timestamp must include timezone')
        return value.astimezone(timezone.utc)

    def observed(self):
        """Allowlist prevents nested labels/scenario identifiers reaching inference."""
        allowed = {'normal_transaction_mean', 'is_new_device', 'is_new_ip',
                   'is_new_beneficiary', 'beneficiary_age_days', 'mfa_result',
                   'region', 'download_mb', 'token_scope_violation', 'privileged_access',
                   'approved_change', 'risky_ip', 'flow_duration', 'packets_per_second',
                   'destination_port', 'origin_balance_change', 'destination_balance_change',
                   'transaction_type', 'amount_vs_normal_ratio', 'transaction_velocity'}
        data = self.model_dump(mode='json', exclude={'ground_truth', 'scenario_id'})
        data['features'] = {k: v for k, v in self.features.items() if k in allowed or k in OBSERVED_KEYS}
        return data


Threat = Literal['NORMAL', 'BRUTE_FORCE', 'CREDENTIAL_STUFFING', 'ACCOUNT_TAKEOVER',
                 'SUSPICIOUS_TRANSACTION', 'RAPID_TRANSFER_BURST', 'DEVICE_ABUSE',
                 'IP_ABUSE', 'DATA_ACCESS_ANOMALY', 'API_TOKEN_MISUSE',
                 'INSIDER_LIKE_ANOMALY', 'NETWORK_ANOMALY', 'INSUFFICIENT EVIDENCE']


class Claim(BaseModel):
    text: str
    event_ids: list[str]
    source_ids: list[str]


class Investigation(BaseModel):
    predicted_threat: Threat
    narrative: str
    claims: list[Claim]
    alternatives: list[str]
    mitre_techniques: list[str]


class Action(BaseModel):
    action: str
    priority: Literal['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
    reason: str
    source_ids: list[str]
    human_approval_required: bool = True


class ResponsePlan(BaseModel):
    recommendations: list[Action]
