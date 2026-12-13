import pytest
from scripts.audit_external_results import quantify


def test_abstentions_are_retained_in_all_sample_denominators():
    samples=[{'event':{'event_id':str(i),'ground_truth':label}} for i,label in enumerate(['SAFE','SAFE','RISKY','RISKY'])]
    rows=[{'event_id':str(i),'actual':label,'status':'ok','prediction':pred,'latency_ms':1} for i,(label,pred) in enumerate([('SAFE','SAFE'),('SAFE','RISKY'),('RISKY','RISKY'),('RISKY','ABSTAIN')])]
    result=quantify(rows,samples)
    assert result['decision_coverage']==.75
    assert result['conditional_on_decision']['recall']==1
    assert result['attack_recall_over_all_attack_records']==.5
    assert result['correct_over_all_records']==.5
    assert result['matrix_including_abstentions_and_failures']['RISKY']['ABSTAIN']==1


def test_duplicate_predictions_are_rejected():
    sample=[{'event':{'event_id':'a','ground_truth':'SAFE'}}]
    row={'event_id':'a','actual':'SAFE','status':'ok','prediction':'SAFE','latency_ms':1}
    with pytest.raises(AssertionError,match='Duplicate prediction'):
        quantify([row,row],sample)


def test_no_decisions_have_no_accuracy_or_f1():
    samples=[{'event':{'event_id':'a','ground_truth':'RISKY'}}]
    rows=[{'event_id':'a','actual':'RISKY','status':'ok','prediction':'ABSTAIN','latency_ms':1}]
    result=quantify(rows,samples)
    assert result['complete_without_api_failures']
    assert result['decision_coverage']==0
    assert result['conditional_on_decision']['accuracy'] is None
    assert result['conditional_on_decision']['f1'] is None
