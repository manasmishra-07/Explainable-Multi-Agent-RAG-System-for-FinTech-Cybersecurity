"""Recompute frozen V4 metrics and verify matched-input/cache integrity."""
import json,hashlib
from collections import Counter
from backend.app.config.settings import ROOT
from scripts.evaluate_v3 import classify,metrics
from scripts.evaluate_external import save,sha
from backend.app.rag.retriever import load_documents

def main():
    root=ROOT/'research/results/v4';folder=root/'test'
    summary=json.loads((folder/'summary.json').read_text())
    assert summary['state']=='complete','Wait for the complete frozen run'
    manifest=json.loads((folder/'manifest.json').read_text())
    assert sha(root/'samples.json')==manifest['samples']
    assert all(sha(ROOT/p)==digest for p,digest in manifest['files'].items())
    assert all(sha(ROOT/'research/models/v3'/domain/'model.joblib')==digest for domain,digest in manifest['artifacts'].items())
    assert hashlib.sha256(json.dumps(load_documents(),sort_keys=True).encode()).hexdigest()==manifest['corpus']
    rows=[json.loads(line) for line in (folder/'predictions.jsonl').read_text().splitlines()]
    assert len(rows)==384
    keyed={(r['domain'],r['architecture'],r['event_id']):r for r in rows}
    assert len(keyed)==384
    samples=json.loads((root/'samples.json').read_text())['test']
    result={'state':'verified','rows':len(rows),'protocol_unchanged':True,'datasets':{}}
    for domain,methods in summary['datasets'].items():
        ids={r['event']['event_id'] for r in samples[domain]}
        assert len(ids)==64
        result['datasets'][domain]={}
        for name,saved in methods.items():
            group=[r for r in rows if r['domain']==domain and r['architecture']==name]
            assert {r['event_id'] for r in group}==ids
            assert Counter(r['actual'] for r in group)=={'SAFE':32,'RISKY':32}
            assert all(r['status']=='ok' for r in group)
            assert metrics(group,64)==saved
            mapped='Specialist detector' if name=='Specialist detector' else 'Classifier + RAG' if name=='Scoped classifier + RAG' else 'Multi-Agent RAG'
            assert all(classify(mapped,r['result'])==r['prediction'] for r in group)
            if name=='V4 multi-agent':
                for record in group:
                    payload=record['result'];decision=payload['decision']
                    assert len(payload['agent_trace'])==5 and all(t['status']=='completed' for t in payload['agent_trace'])
                    assert decision['attack_confirmed'] is False and decision['human_review_required'] is True
                    baseline=keyed[(domain,'Scoped classifier + RAG',record['event_id'])]
                    assert payload['investigation']==baseline['result']['investigation'],'Paired identical investigation requests should reuse a cache'
            result['datasets'][domain][name]={'completed':64,'abstentions':saved['abstentions'],'correct_over_planned':saved['correct_over_planned'],'attack_recall_including_abstentions':saved['attack_recall_including_abstentions'],'decision_metrics':saved['decision_metrics']}
    save(root/'final_audit.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
