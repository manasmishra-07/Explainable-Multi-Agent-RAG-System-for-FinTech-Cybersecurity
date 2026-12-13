"""Resume failed/missing benchmark predictions sequentially with rate-limit backoff.

Preserves previous attempts in attempts.jsonl. Scored predictions contain the latest
attempt per architecture/event, never duplicate retries. Original sample/model/code
fingerprints must still match. No model, prompt, threshold or sample changes.
"""
import argparse
import json
import time
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path
from backend.app.config.settings import ROOT, Settings
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.app.schemas.events import SecurityEvent
from backend.app.agents.workflow import ModelService
from research.baselines.runner import run
from scripts.evaluate_external import ARCHITECTURES, prediction, score, save, sha


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('outputs', nargs='+', type=Path)
    p.add_argument('--delay', type=float, default=15)
    p.add_argument('--request-timeout', type=float, default=60,
                   help='HTTP response timeout only; model/prompt/schema remain unchanged')
    args = p.parse_args()
    if args.delay < 15:
        p.error('--delay must be at least 15 seconds for the free-tier benchmark')
    if args.request_timeout < 60:
        p.error('--request-timeout must be at least 60 seconds')
    # Pace EACH model invocation, including both investigation and response nodes.
    # Existing SDK permits one automatic retry, leaving headroom under 15 RPM.
    original_invoke = ModelService.invoke
    last_call = [None]
    def paced_invoke(model, schema, context):
        if last_call[0] is not None:
            time.sleep(max(0, args.delay - (time.monotonic() - last_call[0])))
        last_call[0] = time.monotonic()
        if args.request_timeout == 60:
            return original_invoke(model, schema, context)
        # Override only the HTTP timeout at construction. Inference parameters,
        # source code and the original structured-output chain are preserved.
        from langchain_openai import ChatOpenAI
        def construct_with_timeout(*positional, **options):
            options['timeout'] = args.request_timeout
            return ChatOpenAI(*positional, **options)
        with patch('langchain_openai.ChatOpenAI', side_effect=construct_with_timeout):
            return original_invoke(model, schema, context)
    ModelService.invoke = paced_invoke
    settings = Settings(app_mode='live')
    index = KnowledgeIndex(settings, memory=True)
    index.index(load_documents())
    try:
        for output in args.outputs:
            manifest = json.loads((output/'run_manifest.json').read_text())
            if manifest['model'] != settings.llm_model or manifest['provider'] != settings.llm_provider:
                raise ValueError('Provider/model differs from original run')
            for name, digest in manifest['code_sha256'].items():
                if sha(ROOT/name) != digest:
                    raise ValueError(f'Original benchmark code changed: {name}')
            samples = json.loads((output/'samples.json').read_text())
            path = output/'predictions.jsonl'
            rows = [json.loads(s) for s in path.read_text().splitlines()]
            latest = {(r['architecture'],r['event_id']):r for r in rows}
            attempts = output/'attempts.jsonl'
            if not attempts.exists():
                attempts.write_text(path.read_text(), encoding='utf-8')
            # Check gated workflow early so provider quota cannot hide the gate's performance.
            for name in ['Multi-Agent RAG', 'Single LLM', 'RAG-only', 'Rule-based']:
                for record in samples['records']:
                    event = SecurityEvent.model_validate(record['event'])
                    key = name,event.event_id
                    if key in latest and latest[key]['status']=='ok':
                        continue
                    row = {'architecture':name,'event_id':event.event_id,'actual':event.ground_truth,
                           'request_timeout_seconds':args.request_timeout}
                    for attempt in range(3):
                        start = time.perf_counter()
                        try:
                            result = run(name,[SecurityEvent.model_validate(event.observed())],settings,index)
                            row.update(status='ok',prediction=prediction(name,result),result=result)
                            row.pop('error_type',None)
                        except Exception as exc:
                            row.update(status='failed',error_type=type(exc).__name__)
                        row['latency_ms']=(time.perf_counter()-start)*1000
                        with attempts.open('a',encoding='utf-8') as handle:
                            handle.write(json.dumps({**row,'attempted_at':datetime.now(timezone.utc).isoformat()})+'\n')
                        if row['status']=='ok':
                            break
                        if 'RateLimit' not in row['error_type']:
                            break
                        print(f'{output.name} | rate limit; backing off {30*(attempt+1)}s',flush=True)
                        time.sleep(30*(attempt+1))
                    latest[key]=row
                    temporary=path.with_suffix('.tmp')
                    temporary.write_text(''.join(json.dumps(r)+'\n' for r in latest.values()),encoding='utf-8')
                    temporary.replace(path)
                    summary=json.loads((output/'summary.json').read_text())
                    summary['updated_at']=datetime.now(timezone.utc).isoformat()
                    summary['architectures']={n:score([r for r in latest.values() if r['architecture']==n],len(samples['records'])) for n in ARCHITECTURES}
                    summary['resume_driver_sha256']=sha(Path(__file__))
                    save(output/'summary.json',summary)
                    done=sum(r['architecture']==name and r['status']=='ok' for r in latest.values())
                    print(f'{output.name} | {name} | {done}/{len(samples["records"])} successful | {row["status"]}',flush=True)
                    if row['status']=='failed' and 'RateLimit' in row['error_type']:
                        raise RuntimeError('Rate limit persisted after backoff; results saved')
    finally:
        ModelService.invoke = original_invoke
        index.close()


if __name__=='__main__':
    main()
