from scripts.evaluate_external import choose, prediction, score


def test_abstentions_and_failures_not_silently_scored_as_attack():
    rows = [
        {'status': 'ok', 'actual': 'SAFE', 'prediction': 'SAFE', 'latency_ms': 1},
        {'status': 'ok', 'actual': 'RISKY', 'prediction': 'ABSTAIN', 'latency_ms': 1},
        {'status': 'failed', 'actual': 'RISKY', 'latency_ms': 1},
    ]
    result = score(rows, 3)
    assert result['decision_coverage'] == 1/3
    assert result['correct_over_planned'] == 1/3
    assert result['failures'] == result['abstentions'] == 1
    assert result['decision_metrics']['n'] == 1


def test_safe_rule_gate_and_abstention_are_distinct():
    assert prediction('Multi-Agent RAG', {'alert': {'predicted_label': 'SAFE'}}) == 'SAFE'
    assert prediction('Single LLM', {'investigation': {'predicted_threat': 'INSUFFICIENT EVIDENCE'}}) == 'ABSTAIN'


def test_sampling_repeatable_and_both_classes_retained():
    items = [('SAFE' if i%2 else 'RISKY', i) for i in range(100)]
    one, counts = choose(items, 5, 42)
    two, _ = choose(items, 5, 42)
    assert one == two and len(set(one)) == 10
    assert counts == {'RISKY': 50, 'SAFE': 50}
