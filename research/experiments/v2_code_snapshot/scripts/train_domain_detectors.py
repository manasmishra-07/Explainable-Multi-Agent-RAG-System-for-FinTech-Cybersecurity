"""Train domain specialists on development splits; freeze before unseen evaluation.

PaySim: step <=300 train, 301..500 validation, >500 test.
CIC: deduplicated feature-group hash 60/20/20 split (NOT temporal generalization).
Previously inspected diagnostic rows are excluded from the new test set.
"""
import argparse
import csv
import hashlib
import json
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta, timezone
import numpy as np
import joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import precision_recall_curve, classification_report, confusion_matrix, roc_auc_score, average_precision_score
from backend.app.config.settings import ROOT
from backend.app.detection.domain_features import payment_features, flow_features, vector, feature_names, finite
from backend.app.schemas.events import SecurityEvent
from scripts.evaluate_external import sha, save


def inspect_exclusions(domain):
    name='paysim_20261201' if domain=='paysim' else 'cic_ddos_live_20261201'
    path=ROOT/'research/results/external'/name/'samples.json'
    return {int(r['event']['event_id'].rsplit('-',1)[1]) for r in json.loads(path.read_text())['records']} if path.exists() else set()


def raw_event(domain,row,index,namespace):
    if domain=='paysim':
        features=payment_features(row)
        features['transaction_type']=row['type']
        return SecurityEvent(event_id=f'PAYSIM-{namespace}-{index}',timestamp=datetime(2020,1,1,tzinfo=timezone.utc)+timedelta(hours=int(row['step'])),
                             source='PAYSIM',event_type=row['type'],user_id=row['nameOrig'],amount=float(row['amount']),features=features)
    features=flow_features(row)
    if finite(row.get('Flow Duration')) is None or finite(row.get('Destination Port')) is None or float(row['Flow Duration'])<0:
        return None
    features.update(flow_duration=float(row['Flow Duration']),destination_port=int(float(row['Destination Port'])))
    if finite(row.get('Flow Packets/s')) is not None:
        features['packets_per_second']=float(row['Flow Packets/s'])
    return SecurityEvent(event_id=f'CIC-{namespace}-{index}',timestamp=datetime(2017,7,7,tzinfo=timezone.utc)+timedelta(seconds=index),
                         source='CIC_IDS',event_type='NETWORK_FLOW',user_id=f'FLOW-{namespace}-{index}',features=features)


def cache_data(domain,path,output):
    cache=output/'features.npz'
    digest=sha(path)
    if cache.exists():
        metadata=json.loads((output/'data_manifest.json').read_text())
        if metadata['input_sha256']!=digest or metadata['feature_names']!=feature_names(domain):
            raise ValueError('Feature cache differs; use a new output directory')
        return np.load(cache),metadata
    with path.open(encoding='utf-8-sig',newline='') as f:
        count=sum(1 for _ in csv.reader(f))-1
    x=np.empty((count,len(feature_names(domain))),dtype=np.float32)
    y=np.empty(count,dtype=np.int8); splits=np.empty(count,dtype=np.int8); rowids=np.empty(count,dtype=np.int64)
    fingerprints=[]; seen={}; conflicting=set(); excluded=inspect_exclusions(domain); forbidden=set(); n=0; rejected=0
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        for i,raw in enumerate(reader):
            row={k.strip():v for k,v in raw.items() if k is not None}
            label=row.get('isFraud') if domain=='paysim' else row.get('Label','').strip()
            if not label or (domain=='paysim' and label not in ('0','1')):
                rejected+=1;continue
            # Build numeric vectors without constructing millions of event objects.
            if domain=='paysim':
                features=payment_features(row);features['transaction_type']=row['type']
                values=vector(domain,{'amount':float(row['amount']),'features':features})
                step=int(row['step']); split=0 if step<=300 else 1 if step<=500 else 2
                target=int(label)
            else:
                if finite(row.get('Flow Duration')) is None or float(row['Flow Duration'])<0 or finite(row.get('Destination Port')) is None:
                    rejected+=1;continue
                values=vector(domain,{'features':flow_features(row)})
                target=int(label.upper()!='BENIGN')
                fingerprint=hashlib.sha256(np.asarray(values,dtype=np.float32).tobytes()).digest()
                if i in excluded: forbidden.add(fingerprint)
                if fingerprint in seen:
                    if seen[fingerprint]!=target: conflicting.add(fingerprint)
                    rejected+=1;continue
                seen[fingerprint]=target;fingerprints.append(fingerprint)
                bucket=int.from_bytes(fingerprint[:4],'big')%100
                split=0 if bucket<60 else 1 if bucket<80 else 2
            x[n]=values;y[n]=target;splits[n]=split;rowids[n]=i
            if domain=='paysim' and i in excluded and split==2: splits[n]=3
            n+=1
            if i%1000000==0: print(f'{domain}: scanned {i:,} rows',flush=True)
    x,y,splits,rowids=x[:n],y[:n],splits[:n],rowids[:n]
    if domain=='cicids2017':
        keep=np.array([fingerprint not in conflicting for fingerprint in fingerprints])
        for j,fingerprint in enumerate(fingerprints):
            if fingerprint in forbidden and splits[j]==2: splits[j]=3
        x,y,splits,rowids=x[keep],y[keep],splits[keep],rowids[keep]
    np.savez_compressed(cache,x=x,y=y,split=splits,rowids=rowids)
    metadata={'domain':domain,'input_sha256':digest,'feature_names':feature_names(domain),'raw_rows':count,
              'accepted_unique_or_temporal_rows':len(y),'rejected_or_duplicate_rows':rejected,'conflicting_groups':len(conflicting),
              'split_policy':'PaySim chronological step 300/500; CIC deduplicated feature-hash 60/20/20, not chronological',
              'counts':{str(k):dict(Counter(map(str,y[splits==k]))) for k in (0,1,2,3)},
              'previous_diagnostic_rows_excluded_from_test':sorted(excluded)}
    save(output/'data_manifest.json',metadata)
    return np.load(cache),metadata


def measurements(y,prob,threshold):
    predicted=(prob>=threshold).astype(int)
    return {'n':len(y),'threshold':float(threshold),'classification':classification_report(y,predicted,labels=[0,1],target_names=['SAFE','RISKY'],output_dict=True,zero_division=0),
            'confusion_matrix':confusion_matrix(y,predicted,labels=[0,1]).tolist(),'roc_auc':float(roc_auc_score(y,prob)),
            'average_precision':float(average_precision_score(y,prob))}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',choices=['paysim','cicids2017']);p.add_argument('input',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--live-per-class',type=int,default=16)
    args=p.parse_args();output=args.output;output.mkdir(parents=True,exist_ok=True)
    if (output/'model.joblib').exists(): raise ValueError('Model already frozen; choose a new directory to retrain')
    data,metadata=cache_data(args.domain,args.input,output)
    x,y,split=data['x'],data['y'],data['split']; rng=np.random.default_rng(20261202)
    train=np.flatnonzero(split==0)
    if args.domain=='paysim':
        benign=train[y[train]==0];fraud=train[y[train]==1]
        train=np.concatenate([rng.choice(benign,min(150000,len(benign)),replace=False),fraud])
    model=HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,learning_rate=.08,l2_regularization=1,class_weight='balanced',random_state=20261202,early_stopping=False)
    print(f'Training {args.domain} on {len(train):,} development records',flush=True)
    model.fit(x[train],y[train]); validation=np.flatnonzero(split==1)
    val_prob=model.predict_proba(x[validation])[:,1]
    precision,recall,thresholds=precision_recall_curve(y[validation],val_prob)
    f1=2*precision[:-1]*recall[:-1]/np.maximum(precision[:-1]+recall[:-1],1e-12)
    threshold=float(thresholds[int(np.argmax(f1))])
    artifact={'model':model,'domain':args.domain,'feature_names':feature_names(args.domain),'threshold':threshold,'version':'v2-20261202',
              'scope':'PaySim post-transaction fraud' if args.domain=='paysim' else 'CIC Friday DDoS subset only',
              'input_sha256':metadata['input_sha256'],'training_rows':len(train),'probability_calibrated':False}
    joblib.dump(artifact,output/'model.joblib')
    save(output/'validation.json',measurements(y[validation],val_prob,threshold))
    # Test is accessed only AFTER model and validation-selected threshold are saved.
    test=np.flatnonzero(split==2);prob=model.predict_proba(x[test])[:,1]
    save(output/'test_metrics.json',measurements(y[test],prob,threshold))
    selected=np.concatenate([rng.choice(test[y[test]==label],args.live_per_class,replace=False) for label in (0,1)])
    ids={int(data['rowids'][j]):int(y[j]) for j in selected};records=[]
    with args.input.open(encoding='utf-8-sig',newline='') as f:
        for i,raw in enumerate(csv.DictReader(f)):
            if i in ids:
                row={k.strip():v for k,v in raw.items() if k is not None}
                event=raw_event(args.domain,row,i,metadata['input_sha256'][:12])
                records.append({'event':event.observed(),'actual':'RISKY' if ids[i] else 'SAFE'})
    save(output/'live_samples.json',{'seed':20261202,'records':records,'model_sha256':sha(output/'model.joblib'),
                                    'scope':'balanced diagnostic subsample of untouched test partition; not population accuracy'})
    print(json.dumps({'domain':args.domain,'validation':json.loads((output/'validation.json').read_text()),'test':json.loads((output/'test_metrics.json').read_text())}),flush=True)


if __name__=='__main__':main()
