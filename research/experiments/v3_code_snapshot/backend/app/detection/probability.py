"""Validation-fitted probability mapping; never equate likelihood with impact."""
import numpy as np


def calibrated_probability(artifact, values):
    raw = artifact['model'].predict_proba(values)[:, 1]
    calibration = artifact.get('calibration')
    if calibration is None:
        return raw
    logits = np.log(np.clip(raw, 1e-7, 1-1e-7) / np.clip(1-raw, 1e-7, 1))
    return calibration.predict_proba(logits.reshape(-1, 1))[:, 1]


def likelihood_summary(evidence):
    if evidence.get('status') != 'available':
        return {'status': 'unavailable', 'reason': 'No validated domain detector for this telemetry.'}
    return {
        'status': 'available', 'value': evidence['attack_score'],
        'calibrated': evidence.get('probability_calibrated', False),
        'domain': evidence['domain'], 'scope': evidence['scope'],
        'interpretation': 'Maximum per-record attack likelihood; not joint incident probability or business impact.',
        'business_impact': 'Not learned: severity/outcome labels are unavailable.',
    }
