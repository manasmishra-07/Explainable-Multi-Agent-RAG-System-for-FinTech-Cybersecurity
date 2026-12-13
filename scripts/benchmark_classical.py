"""Frozen classical baselines and validation-only probability calibration.

Reuses the documented V2 partitions. These are benchmark re-evaluations, NOT a
new independent dataset: aggregate specialist test results were already viewed.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS', '4')
import argparse
import csv
import json
import time
import warnings
from pathlib import Path
import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import precision_recall_curve, brier_score_loss, log_loss
from threadpoolctl import threadpool_limits
from backend.app.config.settings import ROOT
from backend.app.detection.probability import calibrated_probability
from scripts.train_domain_detectors import measurements, raw_event
from scripts.evaluate_external import sha, save

SEED = 20261204


def threshold_for(y, scores):
    precision, recall, thresholds = precision_recall_curve(y, scores)
    f1 = 2*precision[:-1]*recall[:-1]/np.maximum(precision[:-1]+recall[:-1], 1e-12)
    return float(thresholds[np.argmax(f1)])


def scores(model, x):
    return model.predict_proba(x)[:, 1] if hasattr(model, 'predict_proba') else model.decision_function(x)


def candidates():
    def linear(model):
        return make_pipeline(SimpleImputer(add_indicator=True), StandardScaler(), model)
    return {
        'Dummy majority': [DummyClassifier(strategy='most_frequent')],
        'Logistic regression': [linear(LogisticRegression(C=c, max_iter=2000, class_weight='balanced', random_state=SEED)) for c in (.1, 10)],
        'Linear SVM': [linear(LinearSVC(C=c, dual='auto', max_iter=5000, class_weight='balanced', random_state=SEED)) for c in (.1, 1)],
        'Decision tree': [make_pipeline(SimpleImputer(add_indicator=True), DecisionTreeClassifier(max_depth=d, min_samples_leaf=5, class_weight='balanced', random_state=SEED)) for d in (8, 16)],
        'Random forest': [make_pipeline(SimpleImputer(add_indicator=True), RandomForestClassifier(n_estimators=120, max_depth=d, min_samples_leaf=2, class_weight='balanced_subsample', n_jobs=4, random_state=SEED)) for d in (16, None)],
    }


def select_records(domain, data, source, out, per_class):
    old = json.loads((source/'live_samples.json').read_text())['records']
    excluded = {int(r['event']['event_id'].rsplit('-', 1)[1]) for r in old}
    eligible = np.flatnonzero((data['split']==2) & ~np.isin(data['rowids'], list(excluded)))
    rng = np.random.default_rng(SEED)
    selected = np.concatenate([rng.choice(eligible[data['y'][eligible]==label], per_class, replace=False) for label in (0,1)])
    wanted = {int(data['rowids'][i]): int(data['y'][i]) for i in selected}
    path = ROOT/'data/raw'/domain/('transactions.csv' if domain=='paysim' else 'Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv')
    manifest = json.loads((source/'data_manifest.json').read_text())
    if sha(path) != manifest['input_sha256']:
        raise ValueError('Raw data differs from frozen feature cache')
    records = []
    with path.open(encoding='utf-8-sig', newline='') as f:
        for i, raw in enumerate(csv.DictReader(f)):
            if i in wanted:
                event = raw_event(domain, {k.strip():v for k,v in raw.items() if k is not None}, i, manifest['input_sha256'][:12])
                records.append({'event':event.observed(), 'actual':'RISKY' if wanted[i] else 'SAFE'})
    save(out/'live_samples.json', {'seed':SEED, 'records':records, 'scope':'New balanced rows excluding V2 live cases, from previously aggregate-evaluated test partitions; not an independent external validation.'})
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('domain', choices=['paysim','cicids2017'])
    parser.add_argument('--per-class', type=int, default=32)
    args = parser.parse_args()
    source = ROOT/'research/models/v2'/args.domain
    out = ROOT/'research/models/v3'/args.domain
    out.mkdir(parents=True, exist_ok=True)
    protocol = {'seed':SEED, 'domain':args.domain, 'per_class':args.per_class,
                'script_sha256':sha(Path(__file__)), 'features_sha256':sha(source/'features.npz'),
                'source_model_sha256':sha(source/'model.joblib'),
                'selection':'Two fixed candidate configurations per trained baseline; validation macro F1; threshold selected on validation attack F1.',
                'scope':'Same V2 partitions, previously evaluated in aggregate. No new external-generalization claim.'}
    if (out/'protocol.json').exists() and json.loads((out/'protocol.json').read_text()) != protocol:
        raise ValueError('Frozen benchmark configuration differs')
    save(out/'protocol.json', protocol)
    with np.load(source/'features.npz') as data:
        x, y, split = data['x'], data['y'], data['split']
        train = np.flatnonzero(split==0)
        if args.domain=='paysim':
            rng = np.random.default_rng(20261202)  # EXACT same training subset as V2 specialist
            benign = train[y[train]==0]
            train = np.concatenate([rng.choice(benign, min(150000,len(benign)), replace=False), train[y[train]==1]])
        validation = np.flatnonzero(split==1)
        calibration, tuning = train_test_split(validation, test_size=.5, stratify=y[validation], random_state=SEED)
        test = np.flatnonzero(split==2)
        print(f'{args.domain}: train={len(train)}, calibration={len(calibration)}, tuning={len(tuning)}, test={len(test)}', flush=True)
        selected = select_records(args.domain, data, source, out, args.per_class)
        results = {}
        result_path = out/'benchmark.json'
        if result_path.exists(): results = json.loads(result_path.read_text())['models']
        for name, models in candidates().items():
            if name in results:
                print(f'{name}: restored completed result', flush=True); continue
            best, trials = None, []
            for model in models:
                start = time.perf_counter()
                with warnings.catch_warnings(record=True) as captured:
                    warnings.simplefilter('always')
                    model.fit(x[train], y[train])
                fit_seconds = time.perf_counter()-start
                val_scores = scores(model, x[tuning])
                threshold = .5 if name=='Dummy majority' else threshold_for(y[tuning], val_scores)
                metric = measurements(y[tuning], val_scores, threshold)
                objective = metric['classification']['macro avg']['f1-score']
                trials.append({'parameters':str(model), 'validation_macro_f1':objective, 'fit_seconds':fit_seconds,
                               'warnings':sorted({str(w.message) for w in captured})})
                if best is None or objective>best[0]: best = objective, model, threshold, fit_seconds
            _, model, threshold, fit_seconds = best
            filename = name.lower().replace(' ','_')+'.joblib'
            joblib.dump({'model':model, 'threshold':threshold, 'protocol':protocol}, out/filename)
            start = time.perf_counter(); test_scores = scores(model, x[test]); elapsed = time.perf_counter()-start
            results[name] = {'test':measurements(y[test], test_scores, threshold),
                             'matched_live_subset':measurements(y[selected], scores(model,x[selected]), threshold),
                             'training_rows':len(train), 'selected_fit_seconds':fit_seconds, 'test_seconds':elapsed,
                             'trials':trials, 'artifact_bytes':(out/filename).stat().st_size}
            np.savez_compressed(out/(filename+'.predictions.npz'), rowids=data['rowids'][test], actual=y[test], score=test_scores, threshold=threshold)
            save(result_path, {'protocol':protocol, 'models':results})
            print(f'{name}: accuracy={results[name]["test"]["classification"]["accuracy"]:.6f}; macroF1={results[name]["test"]["classification"]["macro avg"]["f1-score"]:.6f}', flush=True)
        if 'Calibrated specialist' not in results:
            artifact = joblib.load(source/'model.joblib')
            raw = artifact['model'].predict_proba(x[calibration])[:,1]
            logits = np.log(np.clip(raw,1e-7,1-1e-7)/np.clip(1-raw,1e-7,1))
            mapping = LogisticRegression(C=1e6, max_iter=1000, random_state=SEED).fit(logits.reshape(-1,1),y[calibration])
            artifact.update(calibration=mapping, probability_calibrated=True, version='v3-20261204', calibration_rows=len(calibration))
            calibrated = calibrated_probability(artifact, x[tuning])
            raw_tuning = artifact['model'].predict_proba(x[tuning])[:,1]
            comparison = {'raw_validation_brier':brier_score_loss(y[tuning],raw_tuning), 'calibrated_validation_brier':brier_score_loss(y[tuning],calibrated)}
            # Never promote calibration because of test performance. If validation
            # worsens, preserve uncalibrated scores and label them honestly.
            if comparison['calibrated_validation_brier'] > comparison['raw_validation_brier']:
                artifact.pop('calibration'); artifact['probability_calibrated']=False
                calibrated=raw_tuning
            artifact['threshold']=threshold_for(y[tuning], calibrated)
            joblib.dump(artifact,out/'model.joblib')  # freeze BEFORE test access
            start=time.perf_counter(); prob=calibrated_probability(artifact,x[test]); elapsed=time.perf_counter()-start
            results['Calibrated specialist']={'test':measurements(y[test],prob,artifact['threshold']),
                'matched_live_subset':measurements(y[selected],calibrated_probability(artifact,x[selected]),artifact['threshold']),
                'calibration':{**comparison,'promoted':artifact['probability_calibrated'], 'test_brier':brier_score_loss(y[test],prob), 'test_log_loss':log_loss(y[test],prob)},
                'test_seconds':elapsed,'training_rows':artifact['training_rows']}
            save(result_path, {'protocol':protocol,'models':results})
        print(f'Completed {args.domain}: {result_path}',flush=True)


if __name__=='__main__':
    with threadpool_limits(limits=4): main()
