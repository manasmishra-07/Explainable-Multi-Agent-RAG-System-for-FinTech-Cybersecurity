"""Audit frozen v2 outputs, including missing cases; never invent measurements."""
import csv
import hashlib
import json
import math
from collections import Counter
from backend.app.config.settings import ROOT
from backend.app.rag.retriever import load_documents
from scripts.evaluate_external import sha, save
from scripts.audit_external_results import quantify


def main():
    root = ROOT / 'research/results/v2'
    report, rows = {}, []
    lines = ['V2 EVALUATION STATUS', '',
             'Live comparisons: 32 reserved records per dataset, balanced by label.',
             'Accuracy and F1 are conditional on decisions. Read coverage and missing cases too.',
             'Standalone specialist results are separate from LLM and multi-agent results.', '']
    for domain in ('paysim', 'cicids2017'):
        directory = root / domain
        if not (directory / 'manifest.json').exists():
            report[domain] = {'status': 'not_started'}
            lines.append(f'{domain}: live comparison not started.')
            continue
        manifest = json.loads((directory / 'manifest.json').read_text())
        sample_path = ROOT / 'research/models/v2' / domain / 'live_samples.json'
        assert sha(sample_path) == manifest['sample_sha256']
        assert sha(ROOT / 'research/models/v2' / domain / 'model.joblib') == manifest['specialist_sha256']
        for name, digest in manifest['code_sha256'].items():
            assert sha(ROOT / name) == digest, f'Frozen code changed: {name}'
        assert hashlib.sha256(json.dumps(load_documents(), sort_keys=True).encode()).hexdigest() == manifest['corpus_sha256']
        samples = json.loads(sample_path.read_text())['records']
        # Labels are attached only to the audit's local copy, never to model inputs.
        audit_samples = [{'event': {**r['event'], 'ground_truth': r['actual']}} for r in samples]
        path = directory / 'predictions.jsonl'
        predictions = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        attempts_path = directory / 'attempts.jsonl'
        attempts = [json.loads(line) for line in attempts_path.read_text().splitlines()] if attempts_path.exists() else []
        summary_path = directory / 'summary.json'
        summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
        metrics = {}
        for name in manifest['architectures']:
            records = [r for r in predictions if r['architecture'] == name]
            for record in records:
                if name == 'Multi-Agent RAG' and record['status'] == 'ok':
                    assert [t['agent'] for t in record['result']['agent_trace']] == ['detection', 'enrichment', 'investigation', 'risk', 'response']
                    assert len(record['result']['usage']) >= 2, 'Missing live LLM calls'
            result = quantify(records, audit_samples)
            architecture_attempts = [r for r in attempts if r['architecture'] == name]
            failed_attempts = [r for r in architecture_attempts if r['status'] != 'ok']
            result['execution_attempts'] = {
                'total_workflow_attempts': len(architecture_attempts),
                'failed_workflow_attempts': len(failed_attempts),
                'failures_by_http_status': dict(Counter(str(r.get('http_status', 'unknown')) for r in failed_attempts)),
                'note': 'A workflow attempt may contain several model calls. Recovered provider errors are not classification errors.'}
            stored = summary.get('architectures', {}).get(name, {})
            if result['complete_without_api_failures'] and stored.get('attempted') == len(samples):
                assert math.isclose(stored['decision_coverage'], result['decision_coverage'], abs_tol=1e-12)
                for metric, value in stored.get('decision_metrics', {}).items():
                    if metric in result['conditional_on_decision']:
                        assert math.isclose(value, result['conditional_on_decision'][metric], abs_tol=1e-12), f'{domain}/{name}: {metric} mismatch'
            metrics[name] = result
            rows.append({'dataset': domain, 'architecture': name,
                         'complete': result['complete_without_api_failures'],
                         'coverage': result['decision_coverage'],
                         'correct_over_all_records': result['correct_over_all_records'],
                         **result['conditional_on_decision']})
        report[domain] = {'manifest': manifest, 'architectures': metrics}
        lines.extend(['', f'{domain} / {manifest["model"]}'])
        for name, result in metrics.items():
            metric = result['conditional_on_decision']
            percent = lambda value: 'N/A' if value is None else f'{100*value:.2f}%'
            status = 'COMPLETE' if result['complete_without_api_failures'] else 'INCOMPLETE'
            lines.append(f'{name}: {status}; attempted {result["attempted"]}/{len(samples)}; '
                         f'accuracy {percent(metric["accuracy"])}; macro F1 {percent(metric["macro_f1"])}; '
                         f'coverage {percent(result["decision_coverage"])}')
    lines.extend(['', 'SCOPE AND LIMITATIONS',
                  'PaySim is simulated financial data; balances are observed after the transaction.',
                  'CIC covers one Friday DDoS capture, with deduplicated feature-group splits.',
                  'Neither benchmark establishes production performance or unseen-attack detection.',
                  'The trained specialist supplies extra supervised evidence to the multi-agent system.',
                  'Its standalone baseline separates detector performance from agent contribution.',
                  'RAG uses local lexical embeddings. Citation existence is not semantic verification.',
                  'Model calls are deliberately paced; latency is not an unthrottled benchmark.'])
    root.mkdir(parents=True, exist_ok=True)
    save(root / 'detailed_measurements.json', report)
    (root / 'status.txt').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    if rows:
        with (root / 'comparison.csv').open('w', newline='', encoding='utf-8') as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({d: {n: m['complete_without_api_failures'] for n, m in r.get('architectures', {}).items()} for d, r in report.items()}))


if __name__ == '__main__':
    main()
