from backend.app.agents.workflow_v4 import ScreeningWorkflow, SCREENING_TASK
from backend.app.config.settings import Settings
from backend.app.schemas.events import Investigation, Claim


def workflow():
    return ScreeningWorkflow(Settings(_env_file=None,app_mode='live',openai_model='mock',openai_api_key='mock',analyst_token='private'),None)


def state(threat='NETWORK_ANOMALY',source_ids=None):
    return {'events':[{'event_id':'E','features':{}}], 'retrieved_evidence':[],
            'investigation':Investigation(predicted_threat=threat,narrative='Provisional',claims=[Claim(text='Observed',event_ids=['E'],source_ids=source_ids or [])],alternatives=['Needs review'],mitre_techniques=[]).model_dump(),
            'alert':{'domain_evidence':{'status':'available','predicted_label':'RISKY','attack_score':.9,'domain':'cicids2017','scope':'flow screening'},'detected_signals':{},'risk_score':0,'severity':'LOW','factor_weights':{},'explanation':'policy'}}


def test_provisional_risk_never_confirms_attack_or_authorizes_action():
    decision=workflow().assess(state())['decision']
    assert decision['label']=='RISKY'
    assert decision['human_review_required'] and decision['attack_confirmed'] is False
    assert decision['scope']=='provisional_security_screening'


def test_disagreement_insufficient_evidence_and_bad_citations_still_review():
    for record in [state('NORMAL'),state('INSUFFICIENT EVIDENCE'),state(source_ids=['invented'])]:
        assert workflow().assess(record)['decision']['label']=='REVIEW'


def test_task_is_sent_with_observations_not_truth():
    w=workflow();record=state()
    def invoke(schema,context):
        assert context['task']==SCREENING_TASK
        assert set(context)=={'task','decision_scope','events','alert','sources'}
        assert 'ground_truth' not in str(context)
        return Investigation.model_validate(record['investigation'])
    w.model.invoke=invoke
    assert w.investigate(record)['investigation']['predicted_threat']=='NETWORK_ANOMALY'
