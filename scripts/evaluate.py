"""Run honest offline checks or explicitly requested paid live comparisons."""
import argparse
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from backend.app.config.settings import ROOT, Settings
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.app.evaluation.metrics import binary, multiclass, retrieval_metrics, set_metrics
from research.baselines.runner import run
from scripts.generate_finpay_data import generate


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')


def evaluate(output, live=False, max_scenarios=None):
    output.mkdir(parents=True, exist_ok=True)
    settings = Settings(app_mode='live' if live else 'demo')
    index = KnowledgeIndex(settings, memory=not bool(settings.qdrant_url))
    documents = load_documents()
    index.index(documents)
    _, events, truths = generate()
    groups = {}
    for event in events: groups.setdefault(event.scenario_id, []).append(event)
    tests = [t for t in truths if t['split'] == 'test']
    if max_scenarios: tests = tests[:max_scenarios]
    provenance = {'generated_at': datetime.now(timezone.utc).isoformat(), 'mode': settings.app_mode, 'retrieval_mode': index.mode, 'model': settings.llm_model if live else None, 'seed': 42, 'test_scenarios': len(tests), 'template_split': 'template index modulo 3; test=0, validation=1, development=2', 'corpus_sha256': hashlib.sha256(json.dumps(documents, sort_keys=True).encode()).hexdigest(), 'detection_config_sha256': hashlib.sha256((ROOT/'config/detection_rules.yaml').read_bytes()).hexdigest(), 'risk_config_sha256': hashlib.sha256((ROOT/'config/risk_rules.yaml').read_bytes()).hexdigest(), 'sample_limit': max_scenarios}
    provenance['provider'] = settings.llm_provider
    baselines, outputs = [], {}
    configurations = [('Rule-based', {}), ('Single LLM', {}), ('RAG-only', {}), ('Multi-Agent RAG', {})]
    ablations = [('Without RAG', {'use_rag':False}), ('Without Risk Agent', {'use_risk':False}), ('Playbooks only', {'source_types':['PLAYBOOK']}), ('Playbooks + history', {'source_types':['PLAYBOOK','HISTORY']}), ('Without MITRE', {'source_types':['PLAYBOOK','POLICY','HISTORY','NIST','SYSTEM']})]
    try:
        for name, options in configurations + ablations:
            if not live and name in ('Single LLM', 'RAG-only', 'Multi-Agent RAG'):
                baselines.append({'name': name, 'status': 'not_run', 'reason': 'Live LLM run requires configured credentials and --live.'})
                continue
            run_name = name if live or name == 'Rule-based' else name + ' (offline demo)'
            predictions, failures = [], []
            for truth in tests:
                start = time.perf_counter()
                try:
                    result = run(name, groups[truth['scenario_id']], settings, index, **options)
                    alert = result.get('alert', {})
                    threat = result.get('investigation', {}).get('predicted_threat', alert.get('alert_type', 'INSUFFICIENT EVIDENCE'))
                    label = alert.get('predicted_label') if name == 'Rule-based' else 'SAFE' if threat == 'NORMAL' else 'RISKY'
                    em = set_metrics(truth['expected_evidence'], alert.get('detected_signals', {})) if alert else None
                    predictions.append({'scenario_id': truth['scenario_id'], 'actual_label': truth['actual_label'], 'predicted_label': label, 'actual_threat': truth['actual_attack_type'], 'predicted_threat': threat, 'latency_ms': (time.perf_counter()-start)*1000, 'evidence_metrics': em, 'result': result})
                except Exception as exc:
                    failures.append({'scenario_id': truth['scenario_id'], 'error_type': type(exc).__name__})
            row = {'name': run_name, 'status': 'completed' if not failures else 'partial_failure', 'attempted': len(tests), 'completed': len(predictions), 'failed': len(failures), 'coverage': len(predictions)/len(tests)}
            if predictions:
                detection = binary([p['actual_label'] for p in predictions], [p['predicted_label'] for p in predictions])
                classification = multiclass([p['actual_threat'] for p in predictions], [p['predicted_threat'] for p in predictions])
                row.update(accuracy=detection['accuracy'], f1=detection['f1'], macro_f1=classification['macro_f1'], latency_ms=mean(p['latency_ms'] for p in predictions), llm_calls=sum(len(p['result'].get('usage', [])) for p in predictions))
                outputs[run_name] = {'detection': detection, 'classification': classification, 'predictions': predictions, 'failures': failures}
            baselines.append(row)
        # Demonstrate the full offline graph separately, never mislabel it as the proposed LLM system.
        if not live:
            outputs['Offline workflow smoke'] = run('Multi-Agent RAG', groups[next(t['scenario_id'] for t in truths if t['template_id'] == 'account_takeover')], settings, index)
        queries = json.loads((ROOT/'research/experiments/retrieval_queries.json').read_text())
        corpus_ids = {d['source_id'] for d in documents}
        missing_qrels = sorted({s for q in queries for s in q['relevant_ids']} - corpus_ids)
        rankings = [[s['source_id'] for s in index.search(q['query'], 5)] for q in queries]
        retrieval = retrieval_metrics(queries, rankings)
        rule = outputs['Rule-based']
        evidence_scores = [p['evidence_metrics'] for p in rule['predictions']]
        evidence_metrics = {k: mean(m[k] for m in evidence_scores) for k in ('precision','recall','f1')}
        limitations = ['Synthetic, hand-designed scenarios do not establish performance on real financial customers.', 'Thresholds were specified before this test run; test templates share signal primitives with development templates.', 'Offline graph output is deterministic and cannot establish an advantage from LLMs or multiple agents.', 'Citation presence is measured separately from semantic grounding; human entailment and response-quality review are not yet scored.', 'Unavailable benchmark files and LLM configurations are not assigned invented results.', 'Zero-denominator metrics use 0; severity labels reflect injection intent and are not calibrated scientific truths.']
        summary = {'status':'completed', 'provenance':provenance, 'detection':rule['detection'], 'classification':rule['classification'], 'retrieval':retrieval, 'evidence':evidence_metrics, 'baselines':baselines[:4], 'ablations':baselines[4:], 'grounding':{'semantic_grounding_score':None, 'status':'human_review_required'}, 'response_quality':{'score':None, 'status':'human_review_required'}, 'limitations':limitations}
        save(output/'summary.json', summary)
        save(output/'detection_results.json', {'provenance':provenance, **rule['detection']})
        save(output/'classification_results.json', {'provenance':provenance, **rule['classification']})
        save(output/'rag_results.json', {'provenance':provenance, **retrieval, 'missing_relevant_document_ids':missing_qrels, 'queries':queries, 'rankings':rankings})
        save(output/'architecture_comparison.json', {'provenance':provenance, 'baselines':baselines[:4]})
        save(output/'predictions.json', {'provenance':provenance, 'outputs':outputs})
        save(output/'evidence_results.json', {'provenance':provenance, **evidence_metrics})
        for filename, rows in [('architecture_comparison.csv',baselines[:4]),('ablation_results.csv',baselines[4:])]:
            fields = list(dict.fromkeys(k for row in rows for k in row))
            with (output/filename).open('w',newline='',encoding='utf-8') as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader();writer.writerows(rows)
        print(json.dumps({'test_scenarios':len(tests), 'detection':rule['detection'], 'retrieval':retrieval, 'results':str(output)}, indent=2))
        return summary
    finally: index.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'research/results')
    parser.add_argument('--live', action='store_true', help='Run configured paid LLM baselines and ablations; never silently substitutes demo predictions')
    parser.add_argument('--max-scenarios', type=int)
    args = parser.parse_args()
    if args.max_scenarios is not None and args.max_scenarios < 1: parser.error('max-scenarios must be positive')
    evaluate(args.output, args.live, args.max_scenarios)
