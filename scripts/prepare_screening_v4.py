"""Freeze validation-development and newly sampled test rows before live calls."""
import csv,json
import numpy as np
from backend.app.config.settings import ROOT
from scripts.train_domain_detectors import raw_event
from scripts.evaluate_external import save,sha

def main():
    out=ROOT/'research/results/v4';out.mkdir(parents=True,exist_ok=True)
    target=out/'samples.json'
    if target.exists():
        print('Frozen samples already exist; preserving them.');return
    result={'seed':20261207,'scope':'Validation development and previously aggregate-evaluated test partitions; new live rows, not independent external data. No selection on model outcomes.','development':{},'test':{}}
    for domain in ['paysim','cicids2017']:
        directory=ROOT/'research/models/v2'/domain
        manifest=json.loads((directory/'data_manifest.json').read_text())
        raw=ROOT/'data/raw'/domain/('transactions.csv' if domain=='paysim' else 'Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv')
        assert sha(raw)==manifest['input_sha256']
        excluded=set()
        for path in (ROOT/'research').rglob('*samples.json'):
            if '/v4/' in path.as_posix():continue
            try:records=json.loads(path.read_text()).get('records',[])
            except (ValueError,AttributeError):continue
            for record in records:
                event=record.get('event',{})
                if event.get('source')==('PAYSIM' if domain=='paysim' else 'CIC_IDS'):
                    excluded.add(int(event['event_id'].rsplit('-',1)[1]))
        wanted={};rng=np.random.default_rng(20261207)
        with np.load(directory/'features.npz') as cache:
            labels=cache['y'];splits=cache['split'];ids=cache['rowids']
            for phase,split,count in [('development',1,2),('test',2,32)]:
                result[phase][domain]=[]
                for label in [0,1]:
                    candidates=np.flatnonzero((splits==split)&(labels==label)&~np.isin(ids,list(excluded)))
                    for index in rng.choice(candidates,count,replace=False):
                        wanted[int(ids[index])]=(phase,label)
        with raw.open(encoding='utf-8-sig',newline='') as f:
            for i,row in enumerate(csv.DictReader(f)):
                if i not in wanted:continue
                phase,label=wanted[i]
                event=raw_event(domain,{k.strip():v for k,v in row.items() if k is not None},i,manifest['input_sha256'][:12])
                result[phase][domain].append({'event':event.observed(),'actual':'RISKY' if label else 'SAFE'})
        assert len(result['test'][domain])==64 and len(result['development'][domain])==4
        print(domain,'development 4; test 64; previous live rows excluded',flush=True)
    save(target,result)

if __name__=='__main__':main()
