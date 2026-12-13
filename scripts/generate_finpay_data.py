"""Deterministic fictional scenarios. Labels are assigned by the injection plan."""
import argparse
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.app.config.settings import ROOT
from backend.app.schemas.events import SecurityEvent

# template, ground-truth class, configuration. Split by template, never event row.
TEMPLATES = [
    ('routine_transfer', 'NORMAL', {}),
    ('legitimate_high_value', 'NORMAL', {'amount': 55000, 'baseline': 50000}),
    ('password_typo', 'NORMAL', {'failures': 2}),
    ('brute_force', 'BRUTE_FORCE', {'failures': 9, 'success': False}),
    ('credential_spray', 'CREDENTIAL_STUFFING', {'failures': 12, 'accounts': 6, 'success': False}),
    ('success_after_failures', 'ACCOUNT_TAKEOVER', {'failures': 7, 'new_device': True, 'amount': 40000, 'beneficiary': True}),
    ('verified_new_device', 'NORMAL', {'new_device': True, 'mfa': 'PASS'}),
    ('mobile_ip_change', 'NORMAL', {'new_ip': True, 'mfa': 'PASS'}),
    ('new_device_transfer', 'SUSPICIOUS_TRANSACTION', {'new_device': True, 'amount': 30000}),
    ('account_takeover', 'ACCOUNT_TAKEOVER', {'failures': 8, 'new_device': True, 'new_ip': True, 'amount': 45000, 'beneficiary': True, 'transfers': 5}),
    ('unusual_transfer', 'SUSPICIOUS_TRANSACTION', {'amount': 60000}),
    ('new_recipient_transfer', 'SUSPICIOUS_TRANSACTION', {'amount': 35000, 'beneficiary': True}),
    ('transfer_burst', 'RAPID_TRANSFER_BURST', {'transfers': 8}),
    ('below_limit_burst', 'RAPID_TRANSFER_BURST', {'transfers': 7, 'amount': 9900}),
    ('shared_device_abuse', 'DEVICE_ABUSE', {'accounts': 7, 'shared_device': True}),
    ('shared_ip_abuse', 'IP_ABUSE', {'accounts': 8}),
    ('impossible_travel', 'ACCOUNT_TAKEOVER', {'travel': True, 'failures': 6, 'new_device': True, 'amount': 28000}),
    ('security_change', 'ACCOUNT_TAKEOVER', {'security_change': True, 'failures': 6, 'new_device': True, 'amount': 23000}),
    ('token_scope_misuse', 'API_TOKEN_MISUSE', {'token': True}),
    ('bulk_download', 'DATA_ACCESS_ANOMALY', {'download': 9000}),
    ('privileged_download', 'INSIDER_LIKE_ANOMALY', {'download': 12000, 'privileged': True}),
    ('transfer_without_login', 'SUSPICIOUS_TRANSACTION', {'amount': 50000, 'no_login': True}),
    ('auth_only_attack', 'BRUTE_FORCE', {'failures': 10, 'success': False, 'no_transfer': True}),
    ('weak_signal_combination', 'SUSPICIOUS_TRANSACTION', {'new_device': True, 'new_ip': True, 'beneficiary': True, 'amount': 8000}),
    ('benign_travel', 'NORMAL', {'travel': True, 'new_device': True, 'new_ip': True, 'mfa': 'PASS', 'approved': True}),
    ('approved_batch', 'NORMAL', {'transfers': 8, 'approved': True}),
    ('approved_export', 'NORMAL', {'download': 8000, 'approved': True}),
    ('undetectable_fraud', 'SUSPICIOUS_TRANSACTION', {'amount': 1700}),
    ('unverified_benign_purchase', 'NORMAL', {'amount': 16000}),
    ('quiet_account', 'NORMAL', {'no_transfer': True}),
]


def generate(seed=42, repetitions=8):
    rng = random.Random(seed)
    events, truths, users = [], [], []
    start = datetime(2026, 1, 12, 8, tzinfo=timezone.utc)
    for t, (name, threat, spec) in enumerate(TEMPLATES):
        split = 'test' if t % 3 == 0 else 'validation' if t % 3 == 1 else 'development'
        # Normal templates receive more instances, to include ample difficult SAFE cases.
        for repeat in range(repetitions * (3 if threat == 'NORMAL' else 1)):
            sid = f'SCN-{t:02d}-{repeat:03d}'
            uid = f'FP-{t:02d}-{repeat:03d}'
            at = start + timedelta(days=repeat, minutes=t * 22)
            baseline = spec.get('baseline', rng.randint(900, 2200))
            device = f'DEV-{uid}'
            ip = f'192.0.2.{(t * 7 + repeat) % 253 + 1}'
            users.append(dict(user_id=uid, account_created_at='2024-01-01T00:00:00Z', home_region='IN-WEST', normal_transaction_min=baseline / 3, normal_transaction_max=baseline * 2, normal_transaction_mean=baseline, normal_login_start_hour=7, normal_login_end_hour=23, primary_device_id=device, normal_ip=ip, normal_beneficiary_count=5, risk_profile='standard', split=split))
            if spec.get('new_device'): device = f'NEW-{device}'
            if spec.get('new_ip'): ip = f'198.51.100.{(t * 7 + repeat) % 253 + 1}'
            common = dict(normal_transaction_mean=baseline, is_new_device=spec.get('new_device', False), is_new_ip=spec.get('new_ip', False), mfa_result=spec.get('mfa', 'NOT_PERFORMED'), approved_change=spec.get('approved', False), region='IN-WEST')

            def add(kind, minute, account=uid, amount=None, **features):
                eid = f'{sid}-E{len(local):03d}'
                if amount is not None:
                    features.update(is_new_beneficiary=spec.get('beneficiary', False), beneficiary_age_days=0 if spec.get('beneficiary') else 90)
                local.append(SecurityEvent(event_id=eid, timestamp=at + timedelta(minutes=minute), source='FINPAY_TRANSACTION' if kind == 'TRANSFER' else 'FINPAY_AUTH' if kind.startswith('LOGIN') else 'FINPAY_DEVICE' if kind == 'DEVICE_ACCESS' else 'SYSTEM', event_type=kind, user_id=account, device_id=device if spec.get('shared_device') or account == uid else f'DEV-{account}', ip_address=ip, amount=amount, transaction_id=eid if amount is not None else None, features={**common, **features}, scenario_id=sid, ground_truth='SAFE' if threat == 'NORMAL' else 'RISKY'))

            local = []
            for n in range(spec.get('failures', 0)):
                account = uid if not spec.get('accounts') else f'{uid}-A{n % spec["accounts"]}'
                add('LOGIN_FAILURE', n * 0.4, account=account)
            if not spec.get('no_login') and spec.get('success', True):
                add('LOGIN_SUCCESS', 5)
            for n in range(spec.get('accounts', 1) - 1):
                add('DEVICE_ACCESS', 5 + n * 0.1, account=f'{uid}-A{n}')
            if spec.get('travel'):
                add('LOGIN_SUCCESS', 5.5, region='EU-NORTH')
            if spec.get('security_change'):
                add('SECURITY_CHANGE', 6)
            if not spec.get('no_transfer') and spec.get('success', True):
                for n in range(spec.get('transfers', 1)):
                    add('TRANSFER', 6 + n * .4, amount=spec.get('amount', round(baseline * rng.uniform(.6, 1.3), 2)))
            if spec.get('token'):
                add('API_ACCESS', 7, token_scope_violation=True)
            if spec.get('download'):
                add('DATA_ACCESS', 8, download_mb=spec['download'], privileged_access=spec.get('privileged', False))
            expected = []
            if spec.get('failures', 0) >= 5: expected.append('multiple_failed_logins')
            if spec.get('new_device'): expected.append('new_device')
            if spec.get('new_ip'): expected.append('new_ip')
            if spec.get('amount', baseline) / baseline >= 4: expected.append('high_value_transaction')
            if spec.get('beneficiary'): expected.append('new_beneficiary')
            if spec.get('transfers', 1) >= 5: expected.append('rapid_transfer_velocity')
            if spec.get('accounts', 1) >= 5: expected.append('multi_account_device' if spec.get('shared_device') else 'multi_account_ip')
            if spec.get('token'): expected.append('token_scope_violation')
            if spec.get('download', 0) >= 1000: expected.append('bulk_data_access')
            pb = {'ACCOUNT_TAKEOVER': 'account_takeover', 'BRUTE_FORCE': 'brute_force', 'CREDENTIAL_STUFFING': 'credential_stuffing', 'DEVICE_ABUSE': 'device_ip_abuse', 'IP_ABUSE': 'device_ip_abuse', 'API_TOKEN_MISUSE': 'api_token_misuse', 'DATA_ACCESS_ANOMALY': 'data_access_anomaly', 'INSIDER_LIKE_ANOMALY': 'data_access_anomaly'}.get(threat, 'suspicious_transaction')
            truths.append(dict(scenario_id=sid, template_id=name, split=split, actual_label='SAFE' if threat == 'NORMAL' else 'RISKY', actual_attack_type=threat, actual_severity='LOW' if threat == 'NORMAL' else 'CRITICAL' if threat == 'ACCOUNT_TAKEOVER' else 'HIGH', expected_evidence=expected, expected_mitre_techniques=['T1110'] if spec.get('failures', 0) >= 5 else [], expected_playbook=pb, expected_response_categories=['verify', 'review', 'escalate'] if threat != 'NORMAL' else ['monitor'], description=f'Fictional {name.replace("_", " ")} injection; observability may be incomplete.'))
            events.extend(local)
    return users, events, truths


def write_csv(path, rows, fields=None):
    fields = fields or list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items()})


def write_dataset(output, seed=42, repetitions=8):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    users, events, truths = generate(seed, repetitions)
    write_csv(output / 'users.csv', users)
    write_csv(output / 'ground_truth_incidents.csv', truths)
    records = [e.model_dump(mode='json') for e in events]
    (output / 'events.jsonl').write_text('\n'.join(json.dumps(r, sort_keys=True) for r in records) + '\n', encoding='utf-8')
    for filename, predicate in [('login_events', lambda e: e.event_type.startswith('LOGIN')), ('transactions_enriched', lambda e: e.amount is not None), ('device_ip_events', lambda e: e.event_type in ('LOGIN_SUCCESS', 'DEVICE_ACCESS')), ('application_events', lambda e: e.source == 'SYSTEM')]:
        rows = []
        for e in events:
            if predicate(e):
                r = e.model_dump(mode='json')
                r.update(r.pop('features'))
                r['ground_truth_label'] = r.pop('ground_truth')
                rows.append(r)
        write_csv(output / f'{filename}.csv', rows)
    # Export actual rule predictions; never use ground-truth labels to assign alerts.
    from backend.app.detection.rule_engine import RuleEngine
    groups = {}
    for event in events: groups.setdefault(event.scenario_id, []).append(event)
    alerts, engine = [], RuleEngine()
    fields = ['alert_id', 'timestamp', 'user_id', 'alert_type', 'source', 'risk_score', 'severity', 'status', 'scenario_id', 'triggered_rules']
    for sid, group in groups.items():
        prediction = engine.detect(group)
        if prediction['predicted_label'] == 'RISKY':
            alerts.append({k: sid if k == 'scenario_id' else prediction[k] for k in fields})
    write_csv(output / 'security_alerts.csv', alerts, fields)
    (output / 'manifest.json').write_text(json.dumps({'seed': seed, 'templates': len(TEMPLATES), 'scenarios': len(truths), 'events': len(events), 'split_unit': 'template', 'generator_version': '1.0', 'all_data_fictional': True}, indent=2))
    return users, events, truths


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'data/generated')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--repetitions', type=int, default=8)
    args = parser.parse_args()
    _, events, truths = write_dataset(args.output, args.seed, args.repetitions)
    print(f'Generated {len(events)} events and {len(truths)} labeled scenarios at {args.output}')
