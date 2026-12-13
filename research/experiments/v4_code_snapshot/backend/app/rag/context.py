"""Domain-aware retrieval queries and filtering; no labels or model predictions."""
def evidence_for_events(index,events,source_types=None):
    sources={e['source'] for e in events}
    if sources=={'PAYSIM'}:
        query='payment transaction balance reconciliation transfer cash out benign fraud evidence review'
        allowed={'payment_transaction_review','incident_severity_policy'}
    elif sources=={'CIC_IDS'}:
        query='network flow DDoS traffic packet length bidirectional timing benign evidence review'
        allowed={'network_flow_review','incident_severity_policy'}
    else:
        query=' '.join(e['event_type'] for e in events)+' '+' '.join(k for e in events for k,v in e['features'].items() if v is True)
        allowed=None
    if allowed is not None:
        return index.search(query,8,source_types,source_ids=sorted(allowed),distinct_sources=False)
    return index.evidence_package(query,source_types)[:8]
