"""Independent data/protocol audit. Never changes models, samples or labels."""
import hashlib
import json
import numpy as np
from backend.app.config.settings import ROOT
from scripts.evaluate_external import save,sha


def fingerprints(x):
    return {hashlib.sha256(np.asarray(row,dtype=np.float32).tobytes()).digest() for row in x}


def main():
    results={}
    for domain in ('paysim','cicids2017'):
        source=ROOT/'research/models/v2'/domain
        metadata=json.loads((source/'data_manifest.json').read_text())
        with np.load(source/'features.npz') as data:
            x,y,split,ids=data['x'],data['y'],data['split'],data['rowids']
        train=np.flatnonzero(split==0)
        if domain=='paysim':
            rng=np.random.default_rng(20261202)
            benign=train[y[train]==0]
            train=np.concatenate([rng.choice(benign,min(150000,len(benign)),replace=False),train[y[train]==1]])
        test=np.flatnonzero(split==2)
        known=fingerprints(x[train])
        overlap=np.array([hashlib.sha256(np.asarray(row,dtype=np.float32).tobytes()).digest() in known for row in x[test]])
        forbidden={'isFraud','isFlaggedFraud','Label','ground_truth','scenario_id'}
        v2=json.loads((source/'live_samples.json').read_text())['records']
        v3=json.loads((ROOT/'research/models/v3'/domain/'live_samples.json').read_text())['records']
        old={r['event']['event_id'] for r in v2};new={r['event']['event_id'] for r in v3}
        results[domain]={'cache_sha256':sha(source/'features.npz'),'train_rows':len(train),'test_rows':len(test),
            'test_class_counts':{'SAFE':int((y[test]==0).sum()),'RISKY':int((y[test]==1).sum())},
            'majority_class_accuracy':float(max((y[test]==0).mean(),(y[test]==1).mean())),
            'train_test_original_row_overlap':int(len(set(ids[train])&set(ids[test]))),
            'test_rows_with_identical_training_features':int(overlap.sum()),
            'identical_feature_interpretation':'Identical numeric features can describe distinct events; this is not by itself proof of duplicated raw records or label leakage.',
            'label_fields_in_feature_names':sorted(forbidden&set(metadata['feature_names'])),
            'v2_v3_live_event_overlap':len(old&new),'v3_live_unique_events':len(new),
            'v3_live_label_counts':{label:sum(r['actual']==label for r in v3) for label in ('SAFE','RISKY')},
            'scope':'Chronological post-transaction simulated fraud; not pre-authorization prevention.' if domain=='paysim' else 'One Friday DDoS capture; deduplicated feature-group split, not cross-day/network generalization.',
            'external_generalization_established':False}
        print(domain,results[domain]['test_rows_with_identical_training_features'],'feature-overlap test rows',flush=True)
    save(ROOT/'research/results/v3/design_audit.json',results)


if __name__=='__main__':main()
