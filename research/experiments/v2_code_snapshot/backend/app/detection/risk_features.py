from collections import defaultdict


def extract(events, rules):
    factors = defaultdict(list)
    def add(name, selected):
        factors[name].extend(e.event_id for e in selected)

    failures = [e for e in events if e.event_type == 'LOGIN_FAILURE']
    if len(failures) >= rules['failed_login_threshold']:
        add('multiple_failed_logins', failures)
    for e in events:
        f = e.features
        # A verified change suppresses only related novelty/volume signals, not failed auth or token misuse.
        approved = f.get('approved_change') is True
        for feature, signal in [('is_new_device', 'new_device'), ('is_new_ip', 'new_ip'), ('is_new_beneficiary', 'new_beneficiary')]:
            if f.get(feature) is True and not approved:
                add(signal, [e])
        baseline = f.get('normal_transaction_mean')
        if isinstance(baseline, (int, float)) and baseline > 0 and e.amount is not None and e.amount >= baseline * rules['amount_multiplier'] and not approved:
            add('high_value_transaction', [e])
        if f.get('token_scope_violation') is True:
            add('token_scope_violation', [e])
        download = f.get('download_mb', 0)
        if isinstance(download, (int, float)) and download >= rules['download_mb_threshold'] and not approved:
            add('bulk_data_access', [e])
            if f.get('privileged_access') is True:
                add('privileged_data_access', [e])
        rate = f.get('packets_per_second', 0)
        if e.source == 'CIC_IDS' and isinstance(rate, (int, float)) and rate >= rules['network_packets_per_second']:
            add('network_rate_anomaly', [e])
    transfers = [e for e in events if e.amount is not None and not e.features.get('approved_change')]
    if len(transfers) >= rules['transfer_velocity_threshold']:
        add('rapid_transfer_velocity', transfers)
    for key, signal in [('ip_address', 'multi_account_ip'), ('device_id', 'multi_account_device')]:
        groups = defaultdict(list)
        for e in events:
            if getattr(e, key): groups[getattr(e, key)].append(e)
        for group in groups.values():
            if len({e.user_id for e in group}) >= rules['multi_account_threshold']:
                add(signal, group)
    # Composite requires chronological same-account evidence; shared-IP failures cannot manufacture takeover.
    for success in (e for e in events if e.event_type == 'LOGIN_SUCCESS'):
        prior = [e for e in failures if e.user_id == success.user_id and e.timestamp <= success.timestamp]
        later = [e for e in transfers if e.user_id == success.user_id and e.timestamp >= success.timestamp and e.event_id in factors.get('high_value_transaction', [])]
        if len(prior) >= rules['failed_login_threshold'] and later and (success.features.get('is_new_device') or success.features.get('is_new_ip')):
            add('account_takeover_composite', prior + [success] + later)
    return {key: sorted(set(ids)) for key, ids in factors.items() if ids}
