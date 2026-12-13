"""One fictional incident, isolated index, no writes to operational records.

Default mode never calls a provider. --live enables the configured provider.
This checks integration only; it is not a research performance evaluation.
"""
import argparse
import json
from datetime import datetime, timezone

from pydantic import ValidationError
from backend.app.config.settings import ROOT, Settings
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from research.baselines.runner import run
from scripts.generate_finpay_data import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    try:
        settings = Settings(app_mode='live') if args.live else Settings(app_mode='demo', embedding_provider='local')
    except ValidationError:
        print('Configuration incomplete. Set the selected provider key/model and a private ANALYST_TOKEN in .env. No API calls made.')
        return 2
    output = ROOT / 'research/results' / ('live_smoke.json' if args.live else 'offline_smoke.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {'started_at': datetime.now(timezone.utc).isoformat(),
              'mode': settings.app_mode, 'provider': settings.llm_provider, 'model': settings.llm_model if args.live else None,
              'purpose': 'Single synthetic incident integration check; not a benchmark'}
    index = None
    try:
        index = KnowledgeIndex(settings, memory=True)
        report['indexed_chunks'] = index.index(load_documents())
        _, events, truths = generate()
        scenario = next(t['scenario_id'] for t in truths if t['template_id'] == 'account_takeover')
        result = run('Multi-Agent RAG', [e for e in events if e.scenario_id == scenario], settings, index)
        completed = [t['agent'] for t in result['agent_trace'] if t['status'] == 'completed']
        if completed != ['detection', 'enrichment', 'investigation', 'risk', 'response']:
            raise RuntimeError('Incomplete agent workflow')
        if not result.get('recommendations') or not all(a['human_approval_required'] for a in result['recommendations']):
            raise RuntimeError('Missing recommendations or human review requirement')
        report.update(status='passed', retrieval_mode=index.mode, result=result)
    except Exception as exc:
        # Provider/config exceptions may contain request information; never log raw text.
        report.update(status='failed', error_type=type(exc).__name__)
        cause = exc
        for _ in range(5):
            if getattr(cause, 'request', None) is not None:
                report['request_path'] = cause.request.url.path
            if getattr(cause, 'status_code', None) is not None:
                report['http_status'] = cause.status_code
            cause = cause.__cause__
            if cause is None:
                break
    finally:
        if index is not None:
            index.close()
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'status': report['status'], 'mode': settings.app_mode,
                      'error_type': report.get('error_type'), 'report': str(output)}))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
