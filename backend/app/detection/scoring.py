def score(factors, config):
    weights = {name: config['weights'][name] for name in factors if name in config['weights']}
    risk = min(100, max(0, sum(weights.values())))
    severity = max((name for name, minimum in config['severity'].items() if risk >= minimum), key=lambda name: config['severity'][name])
    return {'risk_score': risk, 'severity': severity, 'factor_weights': weights,
            'explanation': f'Sum of {len(weights)} configured factors, capped at 100. This is a heuristic risk score, not a probability.'}
