from scripts.generate_finpay_data import generate, write_dataset, TEMPLATES


def test_reproducible_and_disjoint(tmp_path):
    assert generate(repetitions=1) == generate(repetitions=1)
    users, events, truth = write_dataset(tmp_path, repetitions=1)
    assert len(TEMPLATES) == 30
    assert {'SAFE', 'RISKY'} == {t['actual_label'] for t in truth}
    assert len({e.event_id for e in events}) == len(events)
    assert len({u['user_id'] for u in users}) == len(users)
    template_splits = {}
    for t in truth:
        template_splits.setdefault(t['template_id'], set()).add(t['split'])
    assert all(len(v) == 1 for v in template_splits.values())
    assert (tmp_path / 'ground_truth_incidents.csv').exists()


def test_inference_removes_ground_truth():
    event = generate(repetitions=1)[1][0]
    event.features['actual_attack_type'] = 'ACCOUNT_TAKEOVER'
    observed = event.observed()
    assert 'ground_truth' not in observed and 'scenario_id' not in observed
    assert 'actual_attack_type' not in observed['features']
