"""Cached, frozen scoped-screening revision. Test data never enters prompts as labels."""
import argparse,json,hashlib,time,os
from datetime import datetime,timezone
from unittest.mock import patch
from backend.app.config.settings import ROOT,Settings
from backend.app.agents.workflow import Workflow,ModelService
from backend.app.agents.workflow_v4 import ScreeningWorkflow,SCREENING_TASK
from backend.app.schemas.events import SecurityEvent,Investigation
from backend.app.detection.hybrid import HybridDetector
from backend.app.rag.retriever import KnowledgeIndex,load_documents
from backend.app.rag.context import evidence_for_events
from scripts.evaluate_v3 import classify,metrics
from scripts.evaluate_external import sha,save
from scripts.run_frozen_v3 import retry_replace

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['development','test'],required=True)
    parser.add_argument('--max-new-calls',type=int,default=400)
    args=parser.parse_args()
    root=ROOT/'research/results/v4';out=root/args.phase;out.mkdir(parents=True,exist_ok=True)
    cache=out/'cache';cache.mkdir(exist_ok=True)
    samples=json.loads((root/'samples.json').read_text())[args.phase]
    settings=Settings(app_mode='live',domain_model_version='v3')
    names=['V3 multi-agent','V4 multi-agent'] if args.phase=='development' else ['Specialist detector','Scoped classifier + RAG','V4 multi-agent']
    paths=['backend/app/agents/workflow_v4.py','backend/app/agents/workflow.py','backend/app/schemas/events.py','backend/app/detection/hybrid.py','backend/app/detection/domain_features.py','backend/app/rag/context.py','scripts/evaluate_screening_v4.py']
    documents=load_documents()
    manifest={'phase':args.phase,'samples':sha(root/'samples.json'),'names':names,'model':settings.llm_model,'provider':settings.llm_provider,'embedding':settings.embedding_provider,'files':{p:sha(ROOT/p) for p in paths},'artifacts':{d:sha(ROOT/'research/models/v3'/d/'model.joblib') for d in samples},'corpus':hashlib.sha256(json.dumps(documents,sort_keys=True).encode()).hexdigest()}
    path=out/'manifest.json'
    if path.exists():assert json.loads(path.read_text())==manifest,'Frozen evaluation changed; use a new version'
    save(path,manifest)
    fingerprint=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    predictions=out/'predictions.jsonl'
    rows={(r['domain'],r['architecture'],r['event_id']):r for r in map(json.loads,predictions.read_text().splitlines())} if predictions.exists() else {}
    calls=0;original=ModelService.invoke
    class Paused(Exception):pass
    def cached(service,schema,context):
        nonlocal calls
        key=hashlib.sha256(json.dumps({'protocol':fingerprint,'schema':schema.model_json_schema(),'context':context},sort_keys=True).encode()).hexdigest()
        file=cache/(key+'.json')
        if file.exists():
            saved=json.loads(file.read_text());service.usage.append(saved['usage']);return schema.model_validate(saved['result'])
        for attempt in range(3):
            if calls>=args.max_new_calls:raise Paused('request budget reached')
            calls+=1
            try:
                result=original(service,schema,context)
                save(file,{'result':result.model_dump(),'usage':service.usage[-1]});return result
            except Exception as exc:
                status=getattr(exc,'status_code',None)
                with (out/'attempts.jsonl').open('a') as f:f.write(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'status':status,'exception':type(exc).__name__})+'\n')
                if status in [401,403,429]:raise Paused(f'provider HTTP {status}; checkpoint retained') from None
                if attempt==2 or not (status in [500,502,503,504] or 'Connection' in type(exc).__name__ or 'Timeout' in type(exc).__name__):raise
                time.sleep(10)
    def checkpoint(state):
        temp=predictions.with_suffix('.tmp');temp.write_text(''.join(json.dumps(r)+'\n' for r in rows.values()));temp.replace(predictions)
        save(out/'summary.json',{'state':state,'phase':args.phase,'updated_at':datetime.now(timezone.utc).isoformat(),'new_calls':calls,'datasets':{d:{name:metrics([r for r in rows.values() if r['domain']==d and r['architecture']==name],len(samples[d])) for name in names} for d in samples}})
    index=KnowledgeIndex(settings,memory=True);index.index(documents)
    try:
        with patch.object(ModelService,'invoke',cached):
            for i in range(max(map(len,samples.values()))):
                for domain,records in samples.items():
                    if i>=len(records):continue
                    record=records[i];event=SecurityEvent.model_validate(record['event'])
                    for name in names:
                        key=(domain,name,event.event_id)
                        if key in rows:continue
                        print(args.phase,domain,f'{i+1}/{len(records)}',name,'new calls',calls,flush=True)
                        started=time.perf_counter()
                        if name=='Specialist detector':result={'alert':HybridDetector(settings).detect([event]),'usage':[]}
                        elif name=='Scoped classifier + RAG':
                            model=ModelService(settings);events=[event.observed()];sources=evidence_for_events(index,events)
                            report=model.invoke(Investigation,{'task':SCREENING_TASK,'decision_scope':'Provisional security screening; not confirmation or autonomous response','events':events,'alert':HybridDetector(settings).detect([event]),'sources':sources})
                            result={'investigation':report.model_dump(),'retrieved_evidence':sources,'usage':model.usage}
                        else:result=(Workflow if name=='V3 multi-agent' else ScreeningWorkflow)(settings,index).run([event])
                        result.setdefault('events',[event.observed()])
                        mapped='Specialist detector' if name=='Specialist detector' else 'Classifier + RAG' if name=='Scoped classifier + RAG' else 'Multi-Agent RAG'
                        rows[key]={'domain':domain,'architecture':name,'event_id':event.event_id,'actual':record['actual'],'status':'ok','prediction':classify(mapped,result),'result':result,'latency_ms':(time.perf_counter()-started)*1000}
                        checkpoint('running')
        checkpoint('complete')
    except Paused as exc:checkpoint('paused: '+str(exc));print(str(exc),flush=True)
    except Exception as exc:checkpoint('failed: '+type(exc).__name__);raise
    finally:index.close()

if __name__=='__main__':
    original=os.replace
    with patch('os.replace',side_effect=lambda *a,**k:retry_replace(original,*a,**k)):main()
