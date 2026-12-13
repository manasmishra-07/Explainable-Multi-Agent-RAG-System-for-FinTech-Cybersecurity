import pytest
from backend.app.evaluation.metrics import binary, multiclass, retrieval_metrics


def test_known_confusion_matrix():
    result = binary(['SAFE','SAFE','RISKY','RISKY'], ['SAFE','RISKY','RISKY','SAFE'])
    assert result['confusion_matrix'] == {'tp':1,'tn':1,'fp':1,'fn':1}
    assert result['f1'] == .5 and result['false_positive_rate'] == .5
    with pytest.raises(ValueError): binary([], [])


def test_multiclass_and_rank():
    result = multiclass(['A','B','B'], ['A','A','B'])
    assert result['accuracy'] == 2/3
    retrieval = retrieval_metrics([{'relevant_ids':['B','C']}], [['A','B','D']], 3)
    assert retrieval['hit_at_k'] == 1
    assert retrieval['recall_at_k'] == .5 and retrieval['mrr_at_k'] == .5
