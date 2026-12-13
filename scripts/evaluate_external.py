"""Reproducible, resumable external-benchmark audit of the existing architectures.

Balanced sampling is for a diagnostic comparison, NOT population accuracy.
PaySim uses the last 20% of chronological rows; only prior customer history is used.
CIC evaluates independent flows; artificial ordering times carry no real chronology.
"""
import argparse
import csv
import hashlib
import json
import random
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from backend.app.config.settings import ROOT, Settings
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.app.services.adapters import PaySimAdapter, CICIDSAdapter
from backend.app.schemas.events import SecurityEvent
from backend.app.evaluation.metrics import binary
from research.baselines.runner import run

ARCHITECTURES = ['Rule-based', 'Single LLM', 'RAG-only', 'Multi-Agent RAG']


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def choose(items, per_class, seed):
    rng = random.Random(seed)
    seen, buckets = Counter(), {'SAFE': [], 'RISKY': []}
    for label, item in items:
        seen[label] += 1
        bucket = buckets[label]
        if len(bucket) < per_class:
            bucket.append(item)
        else:
            position = rng.randrange(seen[label])
            if position < per_class:
                bucket[position] = item
    if any(len(b) < per_class for b in buckets.values()):
        raise ValueError(f'Insufficient eligible rows: {dict(seen)}')
    return buckets['SAFE'] + buckets['RISKY'], dict(seen)


def prepare_paysim(path, output, per_class, seed):
    with path.open(newline='', encoding='utf-8-sig') as f:
        total = sum(1 for _ in csv.DictReader(f))
    cutoff = int(total * .8)
    def candidates():
        with path.open(newline='', encoding='utf-8-sig') as f:
            for i, row in enumerate(csv.DictReader(f)):
                if i >= cutoff and row['isFraud'] in ('0', '1'):
                    yield ('RISKY' if row['isFraud'] == '1' else 'SAFE'), (i, row['nameOrig'])
    selected, counts = choose(candidates(), per_class, seed)
    wanted = {i for i, _ in selected}
    users = {user for _, user in selected}
    # Retain ALL preceding rows for selected customers. Other customers do not
    # influence this adapter's per-customer history, so memory remains bounded.
    filtered = output / 'selected_customer_history.csv'
    row_map = {}
    with path.open(newline='', encoding='utf-8-sig') as src, filtered.open('w', newline='', encoding='utf-8') as dst:
        reader = csv.DictReader(src)
        writer = csv.DictWriter(dst, fieldnames=reader.fieldnames)
        writer.writeheader()
        position = 0
        previous = -1
        for i, row in enumerate(reader):
            step = int(row['step'])
            if step < previous:
                raise ValueError('PaySim must be chronological')
            previous = step
            if row['nameOrig'] in users:
                writer.writerow(row)
                if i in wanted:
                    row_map[position] = i
                position += 1
    records = []
    namespace = sha(path)[:12]
    for event in PaySimAdapter().read(filtered):
        position = int(event.event_id.rsplit('-', 1)[1])
        if position in row_map:
            original = row_map[position]
            event.event_id = f'PAYSIM-{namespace}-{original}'
            event.transaction_id = event.event_id
            records.append({'event': event.model_dump(mode='json'), 'original_row': original})
    return records, {'source_rows': total, 'test_start_row': cutoff, 'eligible_counts': counts,
                     'selection': 'seeded binary-stratified reservoir from last 20% of chronological rows',
                     'history': 'all preceding records for each selected customer; no future baseline',
                     'task': 'post-transaction fraud triage; balance changes include post-transaction information'}


def prepare_cic(path, per_class, seed):
    adapter = CICIDSAdapter()
    selected, counts = choose(((e.ground_truth, {'event': e.model_dump(mode='json')})
                              for e in adapter.read(path)), per_class, seed)
    return selected, {'eligible_counts': counts, 'adapter_stats': dict(adapter.stats),
                      'selection': 'seeded binary-stratified reservoir over supplied file',
                      'task': 'independent flow attack/benign triage; only adapter-supported features',
                      'chronology': 'adapter timestamps are artificial, not a temporal split'}


def prediction(name, result):
    if name == 'Rule-based' or not result.get('investigation'):
        return result['alert']['predicted_label']
    threat = result['investigation']['predicted_threat']
    if threat == 'INSUFFICIENT EVIDENCE':
        return 'ABSTAIN'
    return 'SAFE' if threat == 'NORMAL' else 'RISKY'


def score(rows, total):
    good = [r for r in rows if r['status'] == 'ok' and r['prediction'] != 'ABSTAIN']
    correct = sum(r['prediction'] == r['actual'] for r in good)
    result = {'attempted': len(rows), 'planned': total,
              'failures': sum(r['status'] == 'failed' for r in rows),
              'abstentions': sum(r.get('prediction') == 'ABSTAIN' for r in rows),
              'decisions': len(good), 'decision_coverage': len(good)/total,
              'correct_over_planned': correct/total}
    if good:
        result['decision_metrics'] = binary([r['actual'] for r in good], [r['prediction'] for r in good])
        cm = result['decision_metrics']['confusion_matrix']
        neg_f1 = 2*cm['tn']/(2*cm['tn']+cm['fp']+cm['fn']) if 2*cm['tn']+cm['fp']+cm['fn'] else 0
        result['decision_metrics']['macro_f1'] = (result['decision_metrics']['f1']+neg_f1)/2
        n = len(good)
        p = correct/n
        z = 1.96
        center = (p+z*z/(2*n))/(1+z*z/n)
        half = z*((p*(1-p)/n+z*z/(4*n*n))**.5)/(1+z*z/n)
        result['accuracy_wilson_95'] = [center-half, center+half]
    result['mean_latency_ms'] = sum(r['latency_ms'] for r in rows)/len(rows) if rows else None
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset', choices=['paysim', 'cicids2017'])
    p.add_argument('input', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--per-class', type=int, default=16)
    p.add_argument('--seed', type=int, default=20261201)
    p.add_argument('--live', action='store_true')
    p.add_argument('--prepare-only', action='store_true')
    args = p.parse_args()
    if args.per_class < 1:
        p.error('--per-class must be positive')
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    signature = {'dataset': args.dataset, 'input_sha256': sha(args.input), 'per_class': args.per_class, 'seed': args.seed}
    samples_path = output/'samples.json'
    if samples_path.exists():
        samples = json.loads(samples_path.read_text())
        if samples['signature'] != signature:
            raise ValueError('Use a new output directory for changed dataset or sample settings')
    else:
        records, details = prepare_paysim(args.input, output, args.per_class, args.seed) if args.dataset == 'paysim' else prepare_cic(args.input, args.per_class, args.seed)
        samples = {'signature': signature, 'details': details, 'records': records}
        save(samples_path, samples)
    if args.prepare_only:
        print(json.dumps({'prepared': len(samples['records']), **samples['details']}), flush=True)
        return
    settings = Settings(app_mode='live' if args.live else 'demo')
    documents = load_documents()
    provenance = {**signature, 'model': settings.llm_model if args.live else None,
                  'provider': settings.llm_provider, 'live': args.live,
                  'embedding_provider': settings.embedding_provider,
                  'corpus_sha256': hashlib.sha256(json.dumps(documents, sort_keys=True).encode()).hexdigest(),
                  'code_sha256': {str(f.relative_to(ROOT)): sha(f) for f in [Path(__file__).resolve(), ROOT/'research/baselines/runner.py', ROOT/'backend/app/agents/workflow.py', ROOT/'backend/app/detection/risk_features.py', ROOT/'config/detection_rules.yaml', ROOT/'config/risk_rules.yaml']}}
    manifest = output/'run_manifest.json'
    if manifest.exists() and json.loads(manifest.read_text()) != provenance:
        raise ValueError('Model/code/corpus changed; choose a new output directory')
    save(manifest, provenance)
    predictions_path = output/'predictions.jsonl'
    rows = [json.loads(s) for s in predictions_path.read_text().splitlines()] if predictions_path.exists() else []
    done = {(r['architecture'], r['event_id']) for r in rows}
    names = ARCHITECTURES if args.live else ARCHITECTURES[:1]
    index = KnowledgeIndex(settings, memory=True)
    try:
        index.index(documents)
        for name in names:
            consecutive_failures = 0
            for record in samples['records']:
                event = SecurityEvent.model_validate(record['event'])
                if (name, event.event_id) in done:
                    continue
                label = event.ground_truth
                observed = SecurityEvent.model_validate(event.observed())
                start = time.perf_counter()
                row = {'architecture': name, 'event_id': event.event_id, 'actual': label}
                try:
                    result = run(name, [observed], settings, index)
                    row.update(status='ok', prediction=prediction(name, result), result=result)
                    consecutive_failures = 0
                except Exception as exc:
                    row.update(status='failed', error_type=type(exc).__name__)
                    consecutive_failures += 1
                row['latency_ms'] = (time.perf_counter()-start)*1000
                rows.append(row)
                with predictions_path.open('a', encoding='utf-8') as handle:
                    handle.write(json.dumps(row)+'\n')
                summary = {'provenance': provenance, 'sampling': samples['details'],
                           'updated_at': datetime.now(timezone.utc).isoformat(),
                           'limitations': ['Small balanced diagnostic sample, not population accuracy or production validation.',
                                           'Existing feature adapters and rules are frozen, not trained on this benchmark.',
                                           'Multi-Agent RAG gates LLM calls using rules; safe decisions may use no LLM.',
                                           'Abstentions and API failures are separate from decided-record metrics.',
                                           'Post-transaction balances are not available for pre-authorization detection.',
                                           'CIC flow subset results do not establish detection of all network attack classes.'],
                           'architectures': {n: score([r for r in rows if r['architecture']==n],len(samples['records'])) for n in names}}
                save(output/'summary.json', summary)
                print(f'{args.dataset} | {name} | {sum(r["architecture"]==name for r in rows)}/{len(samples["records"])} | {row["status"]}', flush=True)
                if consecutive_failures >= 3:
                    raise RuntimeError('Three consecutive provider failures; stopped to avoid wasting quota. See saved results.')
    finally:
        index.close()


if __name__ == '__main__':
    main()
