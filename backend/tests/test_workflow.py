from backend.app.agents.workflow import Workflow, validate_claims
from backend.app.config.settings import Settings
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.tests.test_detection import scenario


def test_five_agents_end_to_end():
    settings = Settings(_env_file=None)
    index = KnowledgeIndex(settings, memory=True)
    index.index(load_documents())
    updates = []
    try:
        result = Workflow(settings, index, lambda s, n, status: updates.append((n, status))).run(scenario('account_takeover'))
        assert [t['agent'] for t in result['agent_trace']] == ['detection', 'enrichment', 'investigation', 'risk', 'response']
        assert result['investigation']['predicted_threat'] == 'ACCOUNT_TAKEOVER'
        assert result['assessment']['risk_score'] == 100
        assert result['assessment']['confidence'] in ('LOW', 'MEDIUM', 'HIGH')
        assert result['retrieved_evidence']
        assert {'PLAYBOOK', 'POLICY', 'HISTORY', 'MITRE', 'NIST'} <= {s['source_type'] for s in result['retrieved_evidence']}
        assert all(r['source_ids'] for r in result['recommendations'])
        assert all(r['human_approval_required'] and r['execution_status'] == 'not_executable' for r in result['recommendations'])
        assert len(updates) == 10
        normal = Workflow(settings, index).run(scenario('routine_transfer'))
        assert len(normal['agent_trace']) == 5
        assert normal['investigation']['predicted_threat'] == 'NORMAL'
        restricted = Workflow(settings, index, source_types=['PLAYBOOK']).run(scenario('account_takeover'))
        assert {s['source_type'] for s in restricted['retrieved_evidence']} == {'PLAYBOOK'}
        without = Workflow(settings, index, use_rag=False).run(scenario('account_takeover'))
        assert without['retrieved_evidence'] == []
        assert all(r['source_validation'] == 'ungrounded_requires_analyst_review' for r in without['recommendations'])
    finally:
        index.close()


def test_invalid_citations_and_unverified_entailment():
    report = {'claims': [{'text': 'Invented claim', 'event_ids': ['missing'], 'source_ids': []}, {'text': 'Semantics unverified', 'event_ids': ['E1'], 'source_ids': ['S1']}]}
    supported, unsupported, review = validate_claims(report, [{'event_id': 'E1'}], [{'source_id': 'S1'}])
    assert not supported and len(unsupported) == 1 and len(review) == 1
