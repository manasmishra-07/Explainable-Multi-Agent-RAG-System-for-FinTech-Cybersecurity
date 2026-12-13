"""Post-freeze probability/ranking audit; does not select or modify models."""
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
import joblib
import numpy as np
from sklearn.metrics import brier_score_loss,log_loss,average_precision_score
from threadpoolctl import threadpool_limits
from backend.app.config.settings import ROOT
from backend.app.detection.probability import calibrated_probability
from scripts.evaluate_external import save,sha


def describe(y,prob):
    bins=np.minimum((prob*10).astype(int),9)
    reliability=[]
    for b in range(10):
        selected=bins==b
        if selected.any():
            reliability.append({'lower':b/10,'upper':(b+1)/10,'n':int(selected.sum()),
                                'mean_probability':float(prob[selected].mean()),'observed_attack_rate':float(y[selected].mean())})
    order=np.argsort(-prob,kind='stable')
    return {'n':len(y),'prevalence':float(y.mean()),'brier':float(brier_score_loss(y,prob)),
            'log_loss':float(log_loss(y,prob)),'average_precision':float(average_precision_score(y,prob)),
            'ece_10_equal_width_bins':sum(r['n']/len(y)*abs(r['mean_probability']-r['observed_attack_rate']) for r in reliability),
            'reliability_bins':reliability,
            'ranking':{str(fraction):{'reviewed':max(1,int(len(y)*fraction)),
                       'precision':float(y[order[:max(1,int(len(y)*fraction))]].mean()),
                       'attack_recall':float(y[order[:max(1,int(len(y)*fraction))]].sum()/y.sum())} for fraction in (.01,.05,.1)}}


def main():
    output=ROOT/'research/results/v3';output.mkdir(parents=True,exist_ok=True)
    report={'scope':'Detection likelihood on existing benchmark test partitions, not business-impact risk or independent external validation.',
            'selection':'Calibration promotion was fixed on validation Brier score before this audit. No changes based on these test metrics.',
            'datasets':{}}
    for domain in ('paysim','cicids2017'):
        source=ROOT/'research/models/v2'/domain
        path=ROOT/'research/models/v3'/domain/'model.joblib'
        artifact=joblib.load(path)
        with np.load(source/'features.npz') as data:
            mask=data['split']==2;x=data['x'][mask];y=data['y'][mask]
        raw=artifact['model'].predict_proba(x)[:,1]
        selected=calibrated_probability(artifact,x)
        report['datasets'][domain]={'artifact_sha256':sha(path),'calibration_promoted':artifact['probability_calibrated'],
                                    'raw':describe(y,raw),'selected':describe(y,selected)}
        print(domain,'probability audit complete',flush=True)
    save(output/'probability_audit.json',report)


if __name__=='__main__':
    with threadpool_limits(limits=4):main()
