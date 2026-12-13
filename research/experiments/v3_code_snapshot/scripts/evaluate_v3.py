"""Resumable matched evaluation with request-level caching and honest coverage.

Completed structured LLM calls are cached by schema/context/model/code hash so a
response-stage outage never forces another paid investigation call. Ground-truth
labels remain outside inference. No score-based selection or early stopping.
"""
import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from backend.app.config.settings import ROOT, Settings
from backend.app.agents.workflow import ModelService, validate_claims
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.app.schemas.events import SecurityEvent
from research.baselines.runner import run
from scripts.evaluate_external import sha, save, score

NAMES = ['Rule-based','Specialist detector','Single LLM','RAG-only','Classifier + RAG','Multi-Agent RAG']


class EvaluationPaused(Exception):
    pass


def classify(name, result):
    if name in ('Rule-based','Specialist detector'): return result['alert']['predicted_label']
    report = result['investigation']
    _, invalid, _ = validate_claims(report,result['events'],result.get('retrieved_evidence',[]))
    if invalid or not report['claims']: return 'ABSTAIN'
    if name=='Multi-Agent RAG':
        return 'ABSTAIN' if result['decision']['label']=='REVIEW' else result['decision']['label']
    return 'ABSTAIN' if report['predicted_threat']=='INSUFFICIENT EVIDENCE' else 'SAFE' if report['predicted_threat']=='NORMAL' else 'RISKY'


def metrics(rows, total):
    result=score(rows,total)
    completed=[r for r in rows if r['status']=='ok']
    positives=[r for r in completed if r['actual']=='RISKY']
    result['attack_recall_including_abstentions']=sum(r['prediction']=='RISKY' for r in positives)/len(positives) if positives else None
    result['attack_recall_denominator']='Attempted successfully processed positive records; unattempted positives excluded until completion.'
    usage=[u for r in completed for u in r['result'].get('usage',[])]
    result['llm_calls']=len(usage)
    result['input_tokens']=sum(u.get('input_tokens',0) for u in usage)
    result['output_tokens']=sum(u.get('output_tokens',0) for u in usage)
    result['mean_api_ms_per_completed_record']=sum(u.get('api_duration_ms',0) for u in usage)/len(completed) if completed else None
    result['semantic_faithfulness']='NOT_MEASURED: valid citation IDs do not establish semantic support.'
    result['dollar_cost']='NOT_ESTIMATED: token counts recorded; no assumed provider pricing.'
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--domains',nargs='+',choices=['paysim','cicids2017'],default=['paysim','cicids2017'])
    p.add_argument('--max-new-calls',type=int,default=400)
    p.add_argument('--model')
    args=p.parse_args()
    settings=Settings(app_mode='live',domain_model_version='v3',**({'gemini_model':args.model} if args.model else {}))
    output=ROOT/'research/results/v3';output.mkdir(parents=True,exist_ok=True)
    cache=output/'request_cache';cache.mkdir(exist_ok=True)
    documents=load_documents()
    paths=['backend/app/agents/workflow.py','backend/app/agents/rate_limit.py','backend/app/detection/hybrid.py',
           'backend/app/detection/probability.py','backend/app/detection/domain_features.py','backend/app/schemas/events.py',
           'backend/app/rag/retriever.py','backend/app/rag/context.py','research/baselines/runner.py','scripts/evaluate_v3.py',
           'config/risk_rules.yaml','config/detection_rules.yaml']
    manifest={'model':settings.llm_model,'provider':settings.llm_provider,'embedding_provider':settings.embedding_provider,
              'architectures':NAMES,'code':{f:sha(ROOT/f) for f in paths},
              'corpus_sha256':hashlib.sha256(json.dumps(documents,sort_keys=True).encode()).hexdigest(),
              'datasets':{d:{'samples':sha(ROOT/'research/models/v3'/d/'live_samples.json'),
                             'model':sha(ROOT/'research/models/v3'/d/'model.joblib')} for d in args.domains}}
    manifest_path=output/'manifest.json'
    if manifest_path.exists() and json.loads(manifest_path.read_text())!=manifest:
        raise ValueError('Frozen protocol changed; do not mix different runs')
    save(manifest_path,manifest)
    fingerprint=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    index=KnowledgeIndex(settings,memory=True);index.index(documents)
    original=ModelService.invoke;calls=0
    def cached(service,schema,context):
        nonlocal calls
        key=hashlib.sha256(json.dumps({'schema':schema.model_json_schema(),'context':context,'protocol':fingerprint},sort_keys=True,allow_nan=False).encode()).hexdigest()
        path=cache/(key+'.json')
        if path.exists():
            stored=json.loads(path.read_text());service.usage.append(stored['usage'])
            return schema.model_validate(stored['result'])
        for attempt in range(3):
            if calls>=args.max_new_calls: raise EvaluationPaused('Invocation request budget reached; resume without repeating cached calls.')
            calls+=1
            try:
                answer=original(service,schema,context)
                save(path,{'result':answer.model_dump(),'usage':service.usage[-1]})
                return answer
            except Exception as exc:
                status=getattr(exc,'status_code',None)
                with (output/'api_attempts.jsonl').open('a',encoding='utf-8') as f:
                    f.write(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'key':key,'exception':type(exc).__name__,'http_status':status})+'\n')
                if status in (401,403,429):
                    raise EvaluationPaused(f'Provider returned HTTP {status}; checkpoint retained. Check quota/authentication before resume.') from None
                if status not in (500,502,503,504) and not isinstance(exc,(TimeoutError,ConnectionError)) and 'Timeout' not in type(exc).__name__: raise
                if attempt==2: raise
                time.sleep(20*(attempt+1))
    ModelService.invoke=cached
    all_records={d:json.loads((ROOT/'research/models/v3'/d/'live_samples.json').read_text())['records'] for d in args.domains}
    prediction_path=output/'predictions.jsonl'
    latest={}
    if prediction_path.exists():
        latest={(r['domain'],r['architecture'],r['event_id']):r for r in map(json.loads,prediction_path.read_text().splitlines())}
    def checkpoint(state):
        temporary=prediction_path.with_suffix('.tmp')
        temporary.write_text(''.join(json.dumps(r)+'\n' for r in latest.values()),encoding='utf-8');temporary.replace(prediction_path)
        save(output/'summary.json',{'state':state,'updated_at':datetime.now(timezone.utc).isoformat(),
             'new_calls_this_invocation':calls,'protocol':manifest,
             'datasets':{d:{name:metrics([r for r in latest.values() if r['domain']==d and r['architecture']==name],len(records)) for name in NAMES} for d,records in all_records.items()}})
    try:
        # Interleave datasets and classes to avoid completing only one domain if quota ends.
        ordered={d:sorted(records,key=lambda r:hashlib.sha256(r['event']['event_id'].encode()).hexdigest()) for d,records in all_records.items()}
        for position in range(max(map(len,ordered.values()))):
            for domain,records in ordered.items():
                if position>=len(records):continue
                record=records[position];event=SecurityEvent.model_validate(record['event'])
                for name in NAMES:
                    key=(domain,name,event.event_id)
                    if key in latest and latest[key]['status']=='ok':continue
                    print(f'{domain} {position+1}/{len(records)} | {name} | new API calls {calls}',flush=True)
                    started=time.perf_counter()
                    result=run(name,[event],settings,index)
                    result.setdefault('events',[event.observed()])
                    if name=='Multi-Agent RAG' and [t['agent'] for t in result['agent_trace']] != ['detection','enrichment','investigation','risk','response']:
                        raise ValueError('Incomplete multi-agent workflow')
                    latest[key]={'domain':domain,'architecture':name,'event_id':event.event_id,'actual':record['actual'],
                                 'status':'ok','prediction':classify(name,result),'result':result,'latency_ms':(time.perf_counter()-started)*1000}
                    checkpoint('running')
        checkpoint('complete')
    except EvaluationPaused as exc:
        checkpoint('paused: '+str(exc));print(str(exc),flush=True)
    except Exception as exc:
        checkpoint('failed: '+type(exc).__name__);raise
    finally:
        ModelService.invoke=original;index.close()


if __name__=='__main__':main()
