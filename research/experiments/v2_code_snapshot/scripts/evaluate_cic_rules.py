"""Streaming full-file rule baseline; does not call an LLM or tune thresholds."""
import argparse
import json
import time
from collections import Counter
from pathlib import Path
from backend.app.services.adapters import CICIDSAdapter
from backend.app.detection.rule_engine import RuleEngine
from backend.app.evaluation.metrics import divide
from scripts.evaluate_external import sha, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    adapter, engine = CICIDSAdapter(), RuleEngine()
    counts = Counter()
    start = time.perf_counter()
    for i, event in enumerate(adapter.read(args.input), 1):
        predicted = engine.detect([event.model_copy(update={'ground_truth': None})])['predicted_label']
        counts[event.ground_truth, predicted] += 1
        if i % 50000 == 0:
            print(f'Processed {i} flows', flush=True)
    tp, tn = counts['RISKY', 'RISKY'], counts['SAFE', 'SAFE']
    fp, fn = counts['SAFE', 'RISKY'], counts['RISKY', 'SAFE']
    n = tp+tn+fp+fn
    precision, recall = divide(tp,tp+fp), divide(tp,tp+fn)
    result = {'dataset': 'CIC-IDS2017 Friday afternoon DDoS / benign subset',
              'input_sha256': sha(args.input), 'n': n, 'adapter_stats': dict(adapter.stats),
              'accuracy': divide(tp+tn,n), 'precision': precision, 'recall': recall,
              'f1': divide(2*precision*recall,precision+recall),
              'false_positive_rate': divide(fp,fp+tn),
              'confusion_matrix': {'tp':tp,'tn':tn,'fp':fp,'fn':fn},
              'elapsed_seconds': time.perf_counter()-start,
              'scope': 'Frozen existing network packet-rate rule on all valid flows; not a trained IDS.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save(args.output, result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
