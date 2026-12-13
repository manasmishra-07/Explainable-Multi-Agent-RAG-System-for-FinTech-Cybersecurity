import hashlib
import yaml
from backend.app.config.settings import ROOT
from backend.app.detection.risk_features import extract
from backend.app.detection.scoring import score


def classify(factors):
    f = set(factors)
    for signal, threat in [('account_takeover_composite', 'ACCOUNT_TAKEOVER'), ('token_scope_violation', 'API_TOKEN_MISUSE'), ('privileged_data_access', 'INSIDER_LIKE_ANOMALY'), ('bulk_data_access', 'DATA_ACCESS_ANOMALY')]:
        if signal in f: return threat
    if {'multiple_failed_logins', 'multi_account_ip'} <= f: return 'CREDENTIAL_STUFFING'
    for signal, threat in [('multiple_failed_logins', 'BRUTE_FORCE'), ('multi_account_device', 'DEVICE_ABUSE'), ('multi_account_ip', 'IP_ABUSE'), ('rapid_transfer_velocity', 'RAPID_TRANSFER_BURST'), ('high_value_transaction', 'SUSPICIOUS_TRANSACTION'), ('network_rate_anomaly', 'NETWORK_ANOMALY')]:
        if signal in f: return threat
    if {'new_device', 'new_ip', 'new_beneficiary'} <= f: return 'SUSPICIOUS_TRANSACTION'
    return 'NORMAL'


class RuleEngine:
    def __init__(self, detection=None, risk=None):
        self.rules = detection or yaml.safe_load((ROOT / 'config/detection_rules.yaml').read_text())
        self.risk = risk or yaml.safe_load((ROOT / 'config/risk_rules.yaml').read_text())

    def detect(self, events):
        if not events: raise ValueError('Detection requires events')
        factors = extract(events, self.rules)
        result = score(factors, self.risk)
        threat = classify(factors)
        digest = hashlib.sha256('|'.join(sorted(e.event_id for e in events)).encode()).hexdigest()[:16]
        observed = [e.observed() for e in sorted(events, key=lambda e: (e.timestamp, e.event_id))]
        return {**result, 'alert_id': f'ALT-{digest}', 'incident_id': f'INC-{digest}',
                'user_id': events[-1].user_id, 'timestamp': max(e.timestamp for e in events).isoformat(),
                'alert_type': threat, 'source': sorted({e.source for e in events}),
                'triggered_rules': list(factors), 'detected_signals': factors,
                'predicted_label': 'RISKY' if result['risk_score'] >= self.rules['alert_risk_threshold'] else 'SAFE',
                'relevant_events': observed, 'status': 'pending'}
