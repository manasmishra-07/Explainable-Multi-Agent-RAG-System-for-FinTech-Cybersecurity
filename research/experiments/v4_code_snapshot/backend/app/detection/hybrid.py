"""Keep domain-specific model evidence separate from deterministic rule signals."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from backend.app.config.settings import ROOT
from backend.app.detection.rule_engine import RuleEngine
from backend.app.detection.domain_features import vector, PAYMENT_KEYS, FLOW_KEYS
from backend.app.detection.probability import calibrated_probability


@lru_cache(maxsize=8)
def load_artifact(path, modified):
    import joblib
    # Only locally trained, fixed project artifacts; never load a client-supplied file.
    return joblib.load(path)


class HybridDetector:
    def __init__(self, settings=None):
        self.rule_engine=RuleEngine()
        self.rules=self.rule_engine.rules
        self.root=ROOT/'research/models'/getattr(settings, 'domain_model_version', 'v2')

    def detect(self,events):
        alert=self.rule_engine.detect(events)
        domain='paysim' if all(e.source=='PAYSIM' for e in events) else 'cicids2017' if all(e.source=='CIC_IDS' for e in events) else None
        if domain is None:
            return alert
        path=self.root/domain/'model.joblib'
        required=PAYMENT_KEYS[:4] if domain=='paysim' else FLOW_KEYS[:2]
        if not path.exists() or any(not set(required)<=set(e.features) for e in events):
            alert['domain_evidence']={'status':'unavailable','reason':'Required telemetry or trained artifact missing','domain':domain}
            alert['review_required']=True
            return alert
        artifact=load_artifact(str(path),path.stat().st_mtime_ns)
        try:
            values=np.asarray([vector(domain,e) for e in events],dtype=np.float32)
            if np.isinf(values).any(): raise ValueError('Nonfinite telemetry')
            probabilities=calibrated_probability(artifact, values)
        except (ValueError,TypeError):
            alert['domain_evidence']={'status':'unavailable','reason':'Invalid domain telemetry','domain':domain}
            alert['review_required']=True
            return alert
        score=float(max(probabilities)); threshold=artifact['threshold']
        label='RISKY' if score>=threshold else 'SAFE'
        alert['rule_prediction']={'label':alert['predicted_label'],'risk_score':alert['risk_score'],'alert_type':alert['alert_type']}
        alert['domain_evidence']={'status':'available','domain':domain,'version':artifact['version'],'model':'HistGradientBoostingClassifier',
                                  'attack_score':score,'validation_selected_threshold':threshold,'predicted_label':label,
                                  'probability_calibrated':artifact.get('probability_calibrated',False),'scope':artifact['scope'],'event_ids':[e.event_id for e in events],
                                  'note':'Statistical evidence, not proof of intent. LLM must check current observations and counterevidence.'}
        # Model score is NOT a calibrated risk score; retain the rule risk separately.
        alert['predicted_label']=label
        alert['alert_type']='NORMAL' if label=='SAFE' else 'SUSPICIOUS_TRANSACTION' if domain=='paysim' else 'NETWORK_ANOMALY'
        alert['review_required']=True
        if label=='RISKY' and alert['risk_score']<self.rules['alert_risk_threshold']:
            alert['severity']='MEDIUM'
            alert['explanation']+=' Domain specialist flags this record for analyst review; rule score is unchanged.'
        return alert
