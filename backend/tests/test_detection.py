from datetime import timedelta
from scripts.generate_finpay_data import generate
from backend.app.detection.rule_engine import RuleEngine
from backend.app.detection.correlation import correlate


def scenario(template):
    _, events, truths = generate(repetitions=1)
    sid = next(t['scenario_id'] for t in truths if t['template_id'] == template)
    return [e for e in events if e.scenario_id == sid]


def test_takeover_and_risk():
    alert = RuleEngine().detect(scenario('account_takeover'))
    assert alert['alert_type'] == 'ACCOUNT_TAKEOVER'
    assert alert['risk_score'] == 100
    assert alert['severity'] == 'CRITICAL'
    assert sum(alert['factor_weights'].values()) >= 100
    assert 'ground_truth' not in str(alert)


def test_legitimate_high_value_and_approved_export():
    for name in ('legitimate_high_value', 'approved_export', 'approved_batch', 'benign_travel'):
        assert RuleEngine().detect(scenario(name))['predicted_label'] == 'SAFE'


def test_correlation_excludes_future_and_old():
    events = scenario('account_takeover')
    anchor = events[-1]
    future = anchor.model_copy(update={'event_id': 'future', 'timestamp': anchor.timestamp + timedelta(seconds=1)})
    old = anchor.model_copy(update={'event_id': 'old', 'timestamp': anchor.timestamp - timedelta(hours=1)})
    result = correlate(events + [future, old], anchor)
    assert all(e.event_id not in ('old', 'future') for e in result)


def test_label_flip_cannot_change_prediction():
    events = scenario('account_takeover')
    first = RuleEngine().detect(events)
    for e in events:
        e.ground_truth = 'SAFE'
        e.scenario_id = 'normal'
    assert RuleEngine().detect(events) == first


def test_no_cross_user_takeover():
    events = scenario('account_takeover')
    for event in events:
        if event.event_type == 'LOGIN_FAILURE': event.user_id = 'another-user'
    assert RuleEngine().detect(events)['alert_type'] != 'ACCOUNT_TAKEOVER'
