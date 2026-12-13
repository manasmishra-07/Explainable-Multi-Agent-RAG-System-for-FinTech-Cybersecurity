"""Readable results and presentation trade-offs from measured artifacts only."""
import csv,html,json
from pathlib import Path
from backend.app.config.settings import ROOT

def table(headers,rows):
    return '<table><thead><tr>'+''.join('<th>'+html.escape(str(v))+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'

def pct(value):return '—' if value is None else f'{value*100:.2f}%'

def main():
    out=ROOT/'research/results/v4';out.mkdir(exist_ok=True)
    content=['<h1>FinPay: screening revision and baseline trade-offs</h1><p>V3 is preserved. V4 clarifies provisional security screening versus forensic confirmation; citation validation, disagreement review and analyst authorization are retained. Specialist-only performance is never labeled LLM performance.</p>']
    for phase in ['development','test']:
        path=out/phase/'summary.json'
        if not path.exists():continue
        summary=json.loads(path.read_text())
        content.append('<h2>'+phase.title()+' — '+html.escape(summary['state'])+'</h2>')
        content.append('<p>Development uses validation rows. Test uses new live rows excluding prior live experiments, but from partitions already evaluated in aggregate. This is not independent external validation. The matched one-call baseline receives the same observations, screening task, retrieval and specialist evidence.</p>')
        for domain,methods in summary['datasets'].items():
            rows=[]
            for name,m in methods.items():
                decision=m.get('decision_metrics') or {}
                interval=m.get('accuracy_wilson_95')
                rows.append([name,f"{m['attempted']}/{m['planned']}",pct(m['correct_over_planned']),pct(m['attack_recall_including_abstentions']),m['abstentions'],pct(m['decision_coverage']),pct(decision.get('accuracy')),pct(decision.get('macro_f1')),(' to '.join(pct(v) for v in interval)) if interval else '—',round(m['mean_api_ms_per_completed_record'] or 0,1),m['input_tokens']+m['output_tokens']])
            content.append('<h3>'+domain+'</h3>'+table(['Method','Completed','Correct / ALL planned','Attack recall including review','Review cases','Coverage','Accuracy on answered only','Macro F1 on answered only','Answered accuracy: Wilson 95% interval','API ms / record (no pacing)','Tokens'],rows))
        content.append('<p>An observed 100% on a small sample is not a guarantee of perfect accuracy. The interval describes uncertainty on answered cases only; it does not address dataset shift, review cases or the reused-partition limitation. Identical investigation requests share a cache across the one-call control and multi-agent workflow; the response stage remains an additional call. Tokens/API time describe logical workflow usage, not unique billable calls after experimental cache reuse.</p>')
    matched=out/'matched_classical.json'
    final_path=out/'test/summary.json'
    if final_path.exists() and json.loads(final_path.read_text())['state']=='complete':
        content.append('<h2>Final interpretation</h2><p>The V4 multi-agent workflow correctly decided 119 of 128 cases (92.97%) and referred nine for review. Its all-case correctness equals the matched one-call control. The review gate converted three false positives into review cases; six CIC attacks also remained under review. Conditional 100% accuracy excludes all nine review cases and must not be presented as perfect overall performance. The specialist detector correctly classified all 128 selected cases; these results do not establish a classification advantage for multi-agent.</p>')
    if matched.exists():
        rows=[]
        for domain,models in json.loads(matched.read_text())['datasets'].items():
            for name,m in models.items():
                c=m['metrics']['classification']
                rows.append([domain,name,m['metrics']['n'],pct(c['accuracy']),pct(c['RISKY']['recall']),pct(c['macro avg']['f1-score']),round(m['median_batch_seconds']*1000,3),round(m['artifact_bytes']/1048576,3)])
        content.append('<h2>Classical models on the exact V4 live records</h2><p>Unchanged artifacts and validation-selected thresholds. Median of five warm batches with four CPU threads; loading/features are excluded. Artifact file size is not peak RAM. This is a matched classification comparison, not a power-consumption claim.</p>'+table(['Dataset','Model','Records','Accuracy','Attack recall','Macro F1','Batch ms','Artifact MiB'],rows))
    rows=[]
    for domain in ['paysim','cicids2017']:
        results=json.loads((ROOT/'research/models/v3'/domain/'benchmark.json').read_text())
        for name,m in results['models'].items():
            c=m['test']['classification']
            rows.append([domain,name,m['test']['n'],f"{c['accuracy']*100:.4f}%",pct(c['RISKY']['recall']),pct(c['macro avg']['f1-score']),round(m['test_seconds'],3)])
    content.append('<h2>Full-test classical results (unchanged)</h2>'+table(['Dataset','Model','Test rows','Accuracy','Attack/fraud recall','Macro F1','Batch CPU test seconds'],rows))
    content.append('<p>CPU batch timings and provider-hosted per-request latency are different measurements; they do not measure comparable power consumption. No energy, cloud price or GPU advantage has been measured. Small conventional classifiers are much faster for tabular screening.</p>')
    early=json.loads((ROOT/'research/results/preauthorization/results.json').read_text())
    rows=[]
    for name,m in early['models'].items():
        c=m['test']['classification'];rows.append([name,pct(c['accuracy']),pct(c['RISKY']['recall']),pct(c['macro avg']['f1-score'])])
    content.append('<h2>PaySim feature-availability stress test</h2><p>Previously completed ablation removes post-transaction balances and reconciliation residuals from every model. This is a different operational question, not a deliberately weakened baseline for comparison to an unchanged full-feature multi-agent model.</p>'+table(['Model','Accuracy','Fraud recall','Macro F1'],rows))
    content.append('<h2>What you can defend in the presentation</h2><ul><li>PaySim majority prediction exceeds 99% accuracy but detects no fraud. Logistic regression detects 46.27% of fraud and Linear SVM 41.76%, despite exceeding 99% accuracy.</li><li>The tree models are strong on this benchmark. Their recall and F1 are also high; do not claim they are unsuitable classifiers.</li><li>All trained CIC classifiers perform strongly on one Friday DDoS capture. This does not establish cross-network, new-attack or production generalization.</li><li>Our system uses a strong classifier inside a wider SOC workflow. RAG supplies response guidance; agents preserve evidence and produce structured investigations; authorized humans approve controls enforced by the payment application.</li><li>A classifier by itself does not implement that complete workflow, but rules, retrieval and templates could also supply parts of it. Independent analyst-quality and time-saving studies are needed to prove the LLM adds value.</li><li>Do not claim multi-agent uses less computation, guarantees better accuracy, or beats all research papers. Present the measured trade-off: investigation capability and integration, at additional latency and API usage.</li></ul>')
    content.append('<p>Suggested pitch: “We do not replace an efficient detector just because it is simple. We integrate detection with evidence retrieval, investigation and an auditable, human-approved response. We evaluate detection separately from investigation so the contribution of each component is visible.”</p>')
    head='<html><head><meta charset="utf-8"><title>FinPay V4 evaluation</title><style>body{font:16px system-ui;color:#173247;margin:36px;line-height:1.55}table{border-collapse:collapse;width:100%;font-size:13px;margin-bottom:28px}td,th{border:1px solid #cbd7df;padding:8px;text-align:left}th{background:#e8f0f4}h2{margin-top:32px}li{margin:10px 0}</style></head><body>'
    (out/'report.html').write_text(head+''.join(content)+'</body></html>',encoding='utf-8')
    print('Saved research/results/v4/report.html')

if __name__=='__main__':main()
