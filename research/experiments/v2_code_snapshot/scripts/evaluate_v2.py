"""Frozen revised-system comparison, with a standalone trained-specialist baseline.

Each model invocation is paced; all attempts/checkpoints are saved. No tuning occurs
here. The statistical specialist's full test metrics are reported separately.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
from backend.app.config.settings import ROOT,Settings
from backend.app.agents.workflow import ModelService,validate_claims
from backend.app.rag.retriever import KnowledgeIndex,load_documents
from backend.app.schemas.events import SecurityEvent
from research.baselines.runner import run
from scripts.evaluate_external import sha,save,score

NAMES=['Rule-based','Specialist detector','Single LLM','RAG-only','Multi-Agent RAG']


def classify(name,result):
    if name in ('Rule-based','Specialist detector'):
        return result['alert']['predicted_label']
    report=result['investigation']
    _,invalid,_=validate_claims(report,result['events'],result.get('retrieved_evidence',[]))
    if invalid: return 'ABSTAIN'
    if name=='Multi-Agent RAG':
        return 'ABSTAIN' if result['decision']['label']=='REVIEW' else result['decision']['label']
    return 'ABSTAIN' if report['predicted_threat']=='INSUFFICIENT EVIDENCE' else 'SAFE' if report['predicted_threat']=='NORMAL' else 'RISKY'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('domain',choices=['paysim','cicids2017'])
    parser.add_argument('--samples',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--architectures',nargs='+',choices=NAMES,default=NAMES)
    parser.add_argument('--delay',type=float,default=15)
    parser.add_argument('--timeout',type=float,default=180)
    parser.add_argument('--model',help='Explicit Gemini model for the entire frozen comparison')
    args=parser.parse_args()
    if args.delay<15: parser.error('Minimum delay is 15 seconds')
    samples_path=args.samples or ROOT/'research/models/v2'/args.domain/'live_samples.json'
    samples=json.loads(samples_path.read_text()); records=samples['records']
    settings=Settings(app_mode='live',**({'gemini_model':args.model} if args.model else {}));documents=load_documents()
    output=args.output;output.mkdir(parents=True,exist_ok=True)
    files=['backend/app/agents/workflow.py','backend/app/detection/hybrid.py','backend/app/detection/domain_features.py',
           'backend/app/rag/context.py','backend/app/rag/retriever.py','backend/app/schemas/events.py','research/baselines/runner.py',
           'config/detection_rules.yaml','config/risk_rules.yaml','scripts/evaluate_v2.py']
    manifest={'domain':args.domain,'version':'v2','model':settings.llm_model,'provider':settings.llm_provider,
              'embedding_provider':settings.embedding_provider,'sample_sha256':sha(samples_path),
              'specialist_sha256':sha(ROOT/'research/models/v2'/args.domain/'model.joblib'),
              'corpus_sha256':hashlib.sha256(json.dumps(documents,sort_keys=True).encode()).hexdigest(),
              'code_sha256':{name:sha(ROOT/name) for name in files},'architectures':args.architectures,
              'delay_seconds':args.delay,'http_timeout_seconds':args.timeout,'sample_count':len(records),
              'scope':samples.get('scope','development check')}
    manifest_path=output/'manifest.json'
    if manifest_path.exists() and json.loads(manifest_path.read_text())!=manifest:
        raise ValueError('Frozen run differs: use a new output directory')
    save(manifest_path,manifest)
    predictions=output/'predictions.jsonl';attempts=output/'attempts.jsonl'
    latest={(r['architecture'],r['event_id']):r for r in [json.loads(s) for s in predictions.read_text().splitlines()]} if predictions.exists() else {}
    index=KnowledgeIndex(settings,memory=True);index.index(documents)
    original=ModelService.invoke;last=[None]
    def paced(model,schema,context):
        if last[0] is not None: time.sleep(max(0,args.delay-(time.monotonic()-last[0])))
        last[0]=time.monotonic()
        from langchain_openai import ChatOpenAI
        def construct(*positional,**options):
            options.update(timeout=args.timeout,max_retries=0)
            return ChatOpenAI(*positional,**options)
        with patch('langchain_openai.ChatOpenAI',side_effect=construct):
            return original(model,schema,context)
    ModelService.invoke=paced
    try:
        # All stages for each case are completed before proceeding. Completed cases
        # are never called again on resume; failed cases retain their audit trail.
        for record in records:
            event=SecurityEvent.model_validate(record['event'])
            for name in args.architectures:
                key=name,event.event_id
                if key in latest and latest[key]['status']=='ok': continue
                row={'architecture':name,'event_id':event.event_id,'actual':record['actual']}
                print(f'{args.domain} | starting {name} | {event.event_id}',flush=True)
                for attempt in range(3):
                    start=time.perf_counter()
                    try:
                        result=run(name,[event],settings,index)
                        if name=='Multi-Agent RAG' and len(result.get('agent_trace',[]))!=5:
                            raise RuntimeError('All five stages must execute')
                        row.update(status='ok',prediction=classify(name,result),result=result)
                        row.pop('error_type',None)
                    except Exception as exc:
                        row.update(status='failed',error_type=type(exc).__name__)
                        cause=exc
                        for _ in range(6):
                            if getattr(cause,'status_code',None) is not None:
                                row['http_status']=cause.status_code
                                break
                            cause=getattr(cause,'__cause__',None)
                            if cause is None:break
                        print(f'{name}: {row["error_type"]}; HTTP {row.get("http_status","unknown")}; attempt {attempt+1}/3',flush=True)
                    row['latency_ms']=(time.perf_counter()-start)*1000
                    with attempts.open('a',encoding='utf-8') as f:
                        f.write(json.dumps({**row,'attempted_at':datetime.now(timezone.utc).isoformat()})+'\n')
                    if row['status']=='ok':break
                    if attempt<2:time.sleep(30*(attempt+1))
                latest[key]=row
                temporary=predictions.with_suffix('.tmp')
                temporary.write_text(''.join(json.dumps(r)+'\n' for r in latest.values()),encoding='utf-8');temporary.replace(predictions)
                summary={'provenance':manifest,'updated_at':datetime.now(timezone.utc).isoformat(),
                         'architectures':{n:score([r for r in latest.values() if r['architecture']==n],len(records)) for n in args.architectures},
                         'limitations':['Balanced small-sample LLM comparison; not population accuracy.',
                                        'Specialist is supervised; standalone specialist baseline distinguishes its contribution.',
                                        'Multi-agent final decisions abstain on disagreement or invalid citations.',
                                        'CIC scope is one DDoS capture, not unseen-network generalization.',
                                        'PaySim features include post-transaction balances; not pre-authorization fraud prevention.',
                                        'Latency includes deliberate pacing; citation existence does not establish semantic entailment.']}
                save(output/'summary.json',summary)
                count=sum(r['status']=='ok' for r in latest.values())
                print(f'{args.domain} | {name} | {count}/{len(records)*len(args.architectures)} completed | {row["status"]}',flush=True)
                if row['status']=='failed':raise RuntimeError('Request failed after bounded retries; saved for resumption')
    finally:
        ModelService.invoke=original;index.close()


if __name__=='__main__':main()
