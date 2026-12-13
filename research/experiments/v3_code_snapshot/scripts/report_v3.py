"""Export measured results without ranking incomparable tasks or hiding abstentions."""
import csv
import html
import importlib.metadata
import json
import platform
from scipy.stats import binomtest
from backend.app.config.settings import ROOT
from scripts.evaluate_external import save


def main():
    out=ROOT/'research/results/v3';out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for domain in ('paysim','cicids2017'):
        path=ROOT/'research/models/v3'/domain/'benchmark.json'
        if not path.exists():continue
        for name,model in json.loads(path.read_text())['models'].items():
            if name=='Calibrated specialist' and not model['calibration']['promoted']:
                name='Specialist (calibration rejected on validation)'
            for scope in ('test','matched_live_subset'):
                m=model[scope];c=m['classification'];tn,fp=m['confusion_matrix'][0];fn,tp=m['confusion_matrix'][1]
                rows.append({'dataset':domain,'scope':scope,'model':name,'n':m['n'],
                             'accuracy':c['accuracy'],'macro_f1':c['macro avg']['f1-score'],
                             'attack_precision':c['RISKY']['precision'],'attack_recall':c['RISKY']['recall'],
                             'attack_f1':c['RISKY']['f1-score'],'coverage':1,'correct_over_planned':c['accuracy'],
                             'false_positive_rate':fp/(tn+fp),'tn':tn,'fp':fp,'fn':fn,'tp':tp})
    if rows:
        with (out/'classical_comparison.csv').open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary_path=out/'summary.json'
    summary=json.loads(summary_path.read_text()) if summary_path.exists() else {'state':'not started'}
    predictions=out/'predictions.jsonl'
    latest=list(map(json.loads,predictions.read_text().splitlines())) if predictions.exists() else []
    comparisons=[]
    for domain in ('paysim','cicids2017'):
        group=[r for r in latest if r['domain']==domain and r['status']=='ok']
        names=sorted({r['architecture'] for r in group})
        multi={r['event_id']:r for r in group if r['architecture']=='Multi-Agent RAG'}
        for name in names:
            if name=='Multi-Agent RAG':continue
            baseline={r['event_id']:r for r in group if r['architecture']==name}
            common=sorted(multi.keys()&baseline.keys());better=worse=0
            for eid in common:
                a=multi[eid]['prediction']==multi[eid]['actual']
                b=baseline[eid]['prediction']==baseline[eid]['actual']
                better+=int(a and not b);worse+=int(b and not a)
            comparisons.append({'domain':domain,'baseline':name,'paired_rows':len(common),
                'multi_only_correct':better,'baseline_only_correct':worse,
                'mcnemar_exact_two_sided_p':float(binomtest(better,better+worse,.5).pvalue) if better+worse else 1.,
                'interpretation':'Abstentions count as not correct. Exploratory; no significance claim while run incomplete.'})
    ordered=sorted(comparisons,key=lambda r:r['mcnemar_exact_two_sided_p']);last=0
    for i,row in enumerate(ordered):
        last=max(last,min(1.,row['mcnemar_exact_two_sided_p']*(len(ordered)-i)))
        row['holm_adjusted_p']=last
    save(out/'paired_comparisons.json',{'state':summary['state'],'comparisons':comparisons})
    save(out/'environment.json',{'python':platform.python_version(),'platform':platform.platform(),
        'packages':{p:importlib.metadata.version(p) for p in ('numpy','scikit-learn','scipy','langchain-openai','langgraph')},
        'cpu_workers':4,'inference_hardware':'Local CPU for classical models; provider-hosted Gemini for LLM calls. GPU power/energy not measured.'})
    head='<html><meta charset="utf-8"><title>FinPay measured comparison</title><style>body{font:16px system-ui;margin:40px;color:#172c42}table{border-collapse:collapse;margin-bottom:24px}td,th{padding:10px;border:1px solid #ccd4db;text-align:left}th{background:#e8f0f3}small{color:#4d6070}</style>'
    body='<h1>FinPay research evaluation</h1><p>Live status: '+html.escape(summary['state'])+'</p><p>Classifier test results are not multi-agent accuracy. PaySim is simulated and uses post-transaction balances. CIC is one DDoS capture. These partitions were previously measured in aggregate.</p>'
    for scope in ('test','matched_live_subset'):
        body+='<h2>'+scope.replace('_',' ').title()+'</h2><table><tr><th>Dataset</th><th>Model</th><th>N</th><th>Accuracy</th><th>Macro F1</th><th>Attack recall</th></tr>'
        for row in rows:
            if row['scope']!=scope:continue
            body+='<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [row['dataset'],row['model'],row['n'],f"{row['accuracy']:.4%}",f"{row['macro_f1']:.4%}",f"{row['attack_recall']:.4%}"])+'</tr>'
        body+='</table>'
    for domain,architectures in summary.get('datasets',{}).items():
        body+='<h2>'+html.escape(domain)+' live comparison</h2><table><tr><th>Architecture</th><th>Completed</th><th>Decision accuracy</th><th>Decision macro F1</th><th>Coverage</th><th>Correct / planned</th></tr>'
        for name,m in architectures.items():
            decision=m.get('decision_metrics',{})
            values=[name,f"{m['attempted']}/{m['planned']}",f"{decision['accuracy']:.2%}" if decision else '—', f"{decision['macro_f1']:.2%}" if decision else '—',f"{m['decision_coverage']:.2%}",f"{m['correct_over_planned']:.2%}"]
            body+='<tr>'+''.join('<td>'+html.escape(v)+'</td>' for v in values)+'</tr>'
        body+='</table>'
    body+='<p>Unattempted records are not errors, but they prevent a complete evaluation claim. Decision accuracy excludes abstentions. Correct/planned counts only correct decisions against the entire planned sample.</p><p>No measured claim of superior explanation faithfulness, analyst productivity, or production readiness is made.</p></html>'
    (out/'report.html').write_text(head+body,encoding='utf-8')
    print('Report exported to',out/'report.html')


if __name__=='__main__':main()
