"""Score unchanged classical artifacts on the exact frozen V4 live rows."""
import json,time
import joblib,numpy as np
from threadpoolctl import threadpool_limits
from backend.app.config.settings import ROOT
from backend.app.detection.domain_features import vector
from backend.app.detection.probability import calibrated_probability
from scripts.benchmark_classical import scores
from scripts.train_domain_detectors import measurements
from scripts.evaluate_external import save,sha

def main():
    root=ROOT/'research/results/v4';sample_path=root/'samples.json'
    samples=json.loads(sample_path.read_text())['test'];result={}
    for domain,records in samples.items():
        x=np.asarray([vector(domain,r['event']) for r in records],dtype=np.float32)
        y=np.asarray([r['actual']=='RISKY' for r in records],dtype=np.int8)
        models=ROOT/'research/models/v3'/domain;result[domain]={}
        names={'Dummy majority':'dummy_majority.joblib','Logistic regression':'logistic_regression.joblib','Linear SVM':'linear_svm.joblib','Decision tree':'decision_tree.joblib','Random forest':'random_forest.joblib','Specialist detector':'model.joblib'}
        for name,filename in names.items():
            path=models/filename;artifact=joblib.load(path);elapsed=[]
            with threadpool_limits(limits=4):
                # Warm-up excluded. Timed batches include preprocessing/inference,
                # not artifact loading or feature extraction.
                predict=lambda:calibrated_probability(artifact,x) if name=='Specialist detector' else scores(artifact['model'],x)
                predict()
                for _ in range(5):
                    start=time.perf_counter();prediction=predict();elapsed.append(time.perf_counter()-start)
            result[domain][name]={'metrics':measurements(y,prediction,artifact['threshold']),'artifact_sha256':sha(path),'artifact_bytes':path.stat().st_size,'median_batch_seconds':float(np.median(elapsed)),'timing_repeats':5,'cpu_threads':4}
    save(root/'matched_classical.json',{'samples_sha256':sha(sample_path),'scope':'Same 64 live test records per domain, unchanged validation-selected artifacts/thresholds. Warm batch CPU timings exclude model loading/features; not comparable energy measurements.','datasets':result})
    print('Saved matched classical metrics for 6 models on both V4 datasets')

if __name__=='__main__':main()
