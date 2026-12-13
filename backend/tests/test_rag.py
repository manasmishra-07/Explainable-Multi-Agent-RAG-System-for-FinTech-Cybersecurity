from backend.app.config.settings import Settings
from backend.app.rag.retriever import KnowledgeIndex, chunks


def test_qdrant_search_filter_and_metadata():
    index = KnowledgeIndex(Settings(_env_file=None), memory=True)
    records = [dict(source_id='brute_force', source_type='PLAYBOOK', title='Brute force', text='## Evidence\nRepeated failed authentication brute force login.'), dict(source_id='export', source_type='POLICY', title='Export', text='Approved data export download policy.')]
    try:
        assert index.index(records) == 2
        hits = index.search('brute force authentication', source_types=['PLAYBOOK'])
        assert hits[0]['source_id'] == 'brute_force'
        assert hits[0]['retrieval_mode'] == 'lexical-demo'
        assert 'chunk_id' in hits[0]
        assert all(hit['source_type'] == 'PLAYBOOK' for hit in hits)
    finally:
        index.close()


def test_history_cannot_crowd_out_guidance():
    index = KnowledgeIndex(Settings(_env_file=None), memory=True)
    records = [dict(source_id=f'H{i}', source_type='HISTORY', title='Account takeover', text='Account takeover failed logins transfer.') for i in range(12)]
    records.append(dict(source_id='PB', source_type='PLAYBOOK', title='Account takeover review', text='Verify customer intent and review transfers.'))
    try:
        index.index(records)
        hits = index.evidence_package('account takeover failed logins transfer')
        assert 'PB' in {h['source_id'] for h in hits}
        assert sum(h['source_type'] == 'HISTORY' for h in hits) == 2
        assert all(h['source_type'] in ('HISTORY', 'PLAYBOOK') for h in hits)
        assert index.evidence_package('account takeover', []) == []
        # A second identical ingest must not invoke embeddings.
        index.embeddings.embed_documents = lambda texts: (_ for _ in ()).throw(AssertionError('Unexpected embedding call'))
        assert index.index(records) == len(records)
    finally:
        index.close()
