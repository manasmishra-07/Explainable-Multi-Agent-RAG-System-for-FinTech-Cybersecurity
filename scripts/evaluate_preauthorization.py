"""Secondary feature-availability ablation; never replaces the frozen V3 test.

All methods receive only transaction amount/type, pre-transaction balances and
merchant-destination flag. Same training rows and temporal partitions as V3.
This is a re-evaluation of existing simulated data, not fresh external validation.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
import json
import time
from pathlib import Path
import numpy as np
import joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits
from backend.app.config.settings import ROOT
from scripts.benchmark_classical import candidates,scores,threshold_for,SEED
from scripts.train_domain_detectors import measurements
from scripts.evaluate_external import save,sha


def main():
    source=ROOT/'research/models/v2/paysim'
    output=ROOT/'research/results/preauthorization';output.mkdir(parents=True,exist_ok=True)
    artifact_root=ROOT/'research/models/preauthorization';artifact_root.mkdir(parents=True,exist_ok=True)
    names=json.loads((source/'data_manifest.json').read_text())['feature_names']
    forbidden={'payment_newbalanceOrig','payment_newbalanceDest','payment_origin_residual','payment_destination_residual'}
    keep=[i for i,name in enumerate(names) if name not in forbidden]
    protocol={'seed':SEED,'feature_names':[names[i] for i in keep],'excluded_post_transaction_fields':sorted(forbidden),
              'source_cache_sha256':sha(source/'features.npz'),'script_sha256':sha(Path(__file__)),
              'baseline_code_sha256':sha(ROOT/'scripts/benchmark_classical.py'),
              'scope':'Pre-transaction feature ablation on the existing chronological PaySim test; not production or independent external validation.'}
    if (output/'protocol.json').exists() and json.loads((output/'protocol.json').read_text())!=protocol:
        raise ValueError('Frozen preauthorization protocol differs')
    save(output/'protocol.json',protocol)
    with np.load(source/'features.npz') as data:
        x=data['x'][:,keep];y=data['y'];split=data['split']
    train=np.flatnonzero(split==0);rng=np.random.default_rng(20261202)
    benign=train[y[train]==0]
    train=np.concatenate([rng.choice(benign,150000,replace=False),train[y[train]==1]])
    _,validation=train_test_split(np.flatnonzero(split==1),test_size=.5,stratify=y[split==1],random_state=SEED)
    test=np.flatnonzero(split==2)
    models=candidates()
    models['Gradient boosting']=[HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=leaves,learning_rate=.08,l2_regularization=1,class_weight='balanced',random_state=20261202,early_stopping=False) for leaves in (15,31)]
    path=output/'results.json';results=json.loads(path.read_text())['models'] if path.exists() else {}
    for name,options in models.items():
        if name in results:continue
        best=None;trials=[]
        for model in options:
            start=time.perf_counter();model.fit(x[train],y[train]);fit_seconds=time.perf_counter()-start
            score=scores(model,x[validation]);threshold=.5 if name=='Dummy majority' else threshold_for(y[validation],score)
            metric=measurements(y[validation],score,threshold)
            objective=metric['classification']['macro avg']['f1-score']
            trials.append({'parameters':str(model),'validation_macro_f1':objective,'fit_seconds':fit_seconds})
            if best is None or objective>best[0]:best=objective,model,threshold
        _,model,threshold=best
        joblib.dump({'model':model,'threshold':threshold,'protocol':protocol},artifact_root/(name.lower().replace(' ','_')+'.joblib'))
        start=time.perf_counter();score=scores(model,x[test]);seconds=time.perf_counter()-start
        results[name]={'test':measurements(y[test],score,threshold),'test_seconds':seconds,'training_rows':len(train),'trials':trials}
        save(path,{'protocol':protocol,'models':results})
        c=results[name]['test']['classification']
        print(name, f"accuracy={c['accuracy']:.6f}, macro F1={c['macro avg']['f1-score']:.6f}, fraud recall={c['RISKY']['recall']:.6f}",flush=True)


if __name__=='__main__':
    with threadpool_limits(limits=4):main()
