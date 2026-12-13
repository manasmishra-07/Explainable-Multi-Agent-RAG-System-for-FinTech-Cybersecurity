import numpy as np
import pytest
from backend.app.agents.workflow import Workflow
from backend.app.config.settings import Settings
from backend.app.detection.probability import calibrated_probability, likelihood_summary
from scripts.evaluate_v3 import classify, metrics


def test_abstentions_cannot_inflate_unconditional_success():
    rows=[{'status':'ok','actual':'RISKY','prediction':'RISKY','latency_ms':1,'result':{}},
          {'status':'ok','actual':'RISKY','prediction':'ABSTAIN','latency_ms':1,'result':{}}]
    measured=metrics(rows,2)
    assert measured['decision_metrics']['accuracy']==1
    assert measured['correct_over_planned']==.5
    assert measured['attack_recall_including_abstentions']==.5
    assert measured['decision_coverage']==.5


def test_uncited_conclusion_abstains():
    result={'events':[{'event_id':'E'}],'investigation':{'claims':[], 'predicted_threat':'NORMAL'}}
    assert classify('Single LLM',result)=='ABSTAIN'


@pytest.mark.parametrize('missing,claims', [(True,[{'text':'observed','event_ids':['E'],'source_ids':[]}]),(False,[])])
def test_missing_detector_or_claims_requires_review(missing,claims):
    workflow=Workflow(Settings(_env_file=None,app_mode='live',openai_model='mock',openai_api_key='mock',analyst_token='private'),None)
    state={'events':[{'event_id':'E','features':{}}], 'retrieved_evidence':[],
           'investigation':{'predicted_threat':'NORMAL','claims':claims,'mitre_techniques':[]},
           'alert':{'domain_evidence':{'status':'unavailable'} if missing else {},'detected_signals':{},
                    'risk_score':0,'severity':'LOW','factor_weights':{},'explanation':'policy'}}
    assert workflow.assess(state)['decision']['label']=='REVIEW'


def test_calibration_mapping_and_semantics():
    class Model:
        def predict_proba(self,x):return np.array([[.1,.9]])
    class Calibration:
        def predict_proba(self,x):
            assert x.shape==(1,1)
            return np.array([[.3,.7]])
    assert calibrated_probability({'model':Model(),'calibration':Calibration()},[[1]])[0]==.7
    summary=likelihood_summary({'status':'available','attack_score':.7,'probability_calibrated':True,'domain':'paysim','scope':'post transaction'})
    assert summary['value']==.7 and summary['calibrated']
    assert 'not joint' in summary['interpretation']
