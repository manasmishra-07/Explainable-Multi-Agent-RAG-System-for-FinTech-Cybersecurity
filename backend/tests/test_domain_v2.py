from datetime import datetime,timezone
import pytest
from backend.app.schemas.events import SecurityEvent
from backend.app.detection.domain_features import payment_features,flow_features,vector
from backend.app.detection.hybrid import HybridDetector
from backend.app.rag.context import evidence_for_events
from backend.app.rag.retriever import KnowledgeIndex,load_documents
from backend.app.config.settings import Settings
from scripts.evaluate_v2 import classify


def test_transaction_labels_never_enter_feature_vector():
    row={'amount':'200','type':'TRANSFER','oldbalanceOrg':'200','newbalanceOrig':'0',
         'oldbalanceDest':'0','newbalanceDest':'200','nameDest':'C1','isFraud':'1','isFlaggedFraud':'1'}
    first=payment_features(row)
    row.update(isFraud='0',isFlaggedFraud='0')
    assert first==payment_features(row)
    assert not {'isFraud','isFlaggedFraud'}&set(first)
    e=SecurityEvent(event_id='E',timestamp=datetime.now(timezone.utc),source='PAYSIM',event_type='TRANSFER',user_id='U',amount=200,
                    features={**first,'transaction_type':'TRANSFER','isFraud':True},ground_truth='RISKY')
    assert 'ground_truth' not in e.observed() and 'isFraud' not in e.observed()['features']
    assert vector('paysim',e)==vector('paysim',e.model_copy(update={'ground_truth':'SAFE'}))


def test_missing_telemetry_requires_review_instead_of_confirming_safe(tmp_path):
    detector=HybridDetector();detector.root=tmp_path
    e=SecurityEvent(event_id='E',timestamp=datetime.now(timezone.utc),source='CIC_IDS',event_type='NETWORK_FLOW',user_id='FLOW')
    result=detector.detect([e])
    assert result['domain_evidence']['status']=='unavailable'
    assert result['review_required'] is True


def test_domain_retrieval_does_not_import_unrelated_attack_history():
    index=KnowledgeIndex(Settings(_env_file=None),memory=True)
    try:
        index.index(load_documents())
        sources=evidence_for_events(index,[{'source':'CIC_IDS','event_type':'NETWORK_FLOW','features':{}}])
        assert sources
        assert {s['source_id'] for s in sources}<={'network_flow_review','incident_severity_policy'}
        assert 'network_flow_review' in {s['source_id'] for s in sources}
        assert all(len(s['text'].splitlines()) > 2 for s in sources)
        assert any('statistical' in s['text'].lower() for s in sources)
    finally:index.close()


def test_disagreement_cannot_be_reported_as_decided_prediction():
    result={'events':[{'event_id':'E'}],'retrieved_evidence':[],
            'investigation':{'predicted_threat':'NORMAL','claims':[]},'decision':{'label':'REVIEW'}}
    assert classify('Multi-Agent RAG',result)=='ABSTAIN'
