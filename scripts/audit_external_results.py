"""Independently recount saved benchmark decisions and export detailed measures.

No provider calls, no changes to predictions or benchmark configuration.
"""
import json
import math
from collections import Counter
from pathlib import Path
from backend.app.config.settings import ROOT
from scripts.evaluate_external import sha, save
from backend.app.rag.retriever import load_documents
import hashlib


def ratio(a, b):
    return a/b if b else 0.0


def quantify(records, samples):
    labels = {r['event']['event_id']: r['event']['ground_truth'] for r in samples}
    assert len(labels) == len(samples), 'Duplicate sample IDs'
    assert len({r['event_id'] for r in records}) == len(records), 'Duplicate prediction IDs'
    matrix = {label:dict.fromkeys(('SAFE','RISKY','ABSTAIN','FAILED','NOT_RUN'),0) for label in ('SAFE','RISKY')}
    indexed = {r['event_id']:r for r in records}
    assert set(indexed) <= set(labels), 'Predictions not in frozen sample'
    for event_id,label in labels.items():
        row=indexed.get(event_id)
        if row:
            assert row['actual']==label, 'Evaluation label mismatch'
        outcome = 'NOT_RUN' if row is None else 'FAILED' if row['status']!='ok' else row['prediction']
        matrix[label][outcome]+=1
    tp,tn=matrix['RISKY']['RISKY'],matrix['SAFE']['SAFE']
    fp,fn=matrix['SAFE']['RISKY'],matrix['RISKY']['SAFE']
    n=tp+tn+fp+fn
    precision,recall=ratio(tp,tp+fp),ratio(tp,tp+fn)
    f1=ratio(2*tp,2*tp+fp+fn)
    safe_f1=ratio(2*tn,2*tn+fp+fn)
    calls=[]
    citations=Counter()
    for row in records:
        result=row.get('result',{})
        calls.extend(result.get('usage',[]))
        observations=result.get('events',result.get('alert',{}).get('relevant_events',[]))
        for event in observations:
            assert not {'ground_truth','scenario_id'} & set(event), 'Label leaked into observations'
            assert not {'isFraud','isFlaggedFraud','Label'} & set(event.get('features',{})), 'Label leaked into features'
        event_ids={e['event_id'] for e in observations}
        source_ids={s['source_id'] for s in result.get('retrieved_evidence',[])}
        for claim in result.get('investigation',{}).get('claims',[]):
            citations['claims']+=1
            valid=bool(claim['event_ids']) and set(claim['event_ids'])<=event_ids and set(claim['source_ids'])<=source_ids
            citations['valid_reference_claims' if valid else 'invalid_reference_claims']+=1
    latencies=sorted(r['latency_ms'] for r in records)
    percentile=lambda q:latencies[max(0,math.ceil(q*len(latencies))-1)] if latencies else None
    result = {'sample_records':len(samples),'attempted':len(records),'matrix_including_abstentions_and_failures':matrix,
            'complete_without_api_failures':len(records)==len(samples) and all(r['status']=='ok' for r in records),
            'decided_records':n,'decision_coverage':ratio(n,len(samples)),
            'correct_over_all_records':ratio(tp+tn,len(samples)),
            'attack_recall_over_all_attack_records':ratio(tp,sum(matrix['RISKY'].values())),
            'conditional_on_decision':{'accuracy':ratio(tp+tn,n),'precision':precision,'recall':recall,
                'f1':f1,'macro_f1':(f1+safe_f1)/2,'weighted_f1':ratio(f1*(tp+fn)+safe_f1*(tn+fp),n),
                'specificity':ratio(tn,tn+fp),'false_positive_rate':ratio(fp,fp+tn),
                'false_negative_rate':ratio(fn,fn+tp),'negative_predictive_value':ratio(tn,tn+fn),
                'balanced_accuracy':(recall+ratio(tn,tn+fp))/2,
                'matthews_correlation_coefficient':ratio(tp*tn-fp*fn,math.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)))},
            'latency_ms':{'p50':percentile(.5),'p95':percentile(.95),'mean':ratio(sum(latencies),len(latencies)),
                          'note':'Observed latest-attempt wall time; resumed calls may include rate-limiter waiting. Not an unthrottled latency benchmark.'},
            'llm_calls_with_saved_usage':len(calls),
            'tokens_successful_outputs':{k:sum(u.get(k,0) or 0 for u in calls) for k in ('input_tokens','output_tokens','total_tokens')},
            'citation_reference_checks':dict(citations),
            'semantic_grounding':'not_scored_requires_human_review',
            'roc_auc_pr_auc':'not_computed_no_comparable_continuous_scores'}
    if not n:
        result['conditional_on_decision']={key:None for key in result['conditional_on_decision']}
    return result


def main():
    root=ROOT/'research/results/external'
    report={}
    for name in ('paysim_20261201','cic_ddos_live_20261201'):
        directory=root/name
        samples=json.loads((directory/'samples.json').read_text())
        manifest=json.loads((directory/'run_manifest.json').read_text())
        source=ROOT/('data/raw/paysim/transactions.csv' if name.startswith('paysim') else 'data/raw/cicids2017/Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv')
        assert sha(source)==samples['signature']['input_sha256'], 'Source dataset changed'
        corpus_hash=hashlib.sha256(json.dumps(load_documents(),sort_keys=True).encode()).hexdigest()
        assert corpus_hash==manifest['corpus_sha256'], 'Retrieval corpus changed'
        for filename,digest in manifest['code_sha256'].items():
            assert sha(ROOT/filename)==digest, f'Inference/evaluation code changed: {filename}'
        predictions=[json.loads(line) for line in (directory/'predictions.jsonl').read_text().splitlines()]
        summary=json.loads((directory/'summary.json').read_text())
        report[name]={'source_sha256':samples['signature']['input_sha256'],
                      'predictions_sha256':sha(directory/'predictions.jsonl'),'architectures':{}}
        for arch,stored in summary['architectures'].items():
            records=[r for r in predictions if r['architecture']==arch]
            metrics=quantify(records,samples['records'])
            for metric in ('accuracy','precision','recall','f1','macro_f1','false_positive_rate'):
                if stored.get('decision_metrics'):
                    assert math.isclose(stored['decision_metrics'][metric],metrics['conditional_on_decision'][metric],abs_tol=1e-12), f'{arch}: {metric} mismatch'
            report[name]['architectures'][arch]=metrics
        print(name,{k:{'complete':v['complete_without_api_failures'],'accuracy':v['conditional_on_decision']['accuracy'],'f1':v['conditional_on_decision']['f1'],'coverage':v['decision_coverage']} for k,v in report[name]['architectures'].items()})
    save(root/'detailed_measurements.json',report)


if __name__=='__main__':
    main()
