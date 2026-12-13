"""Export readable tables from saved external predictions without rerunning models."""
import csv
import json
from pathlib import Path
from backend.app.config.settings import ROOT


def main():
    root=ROOT/'research/results/external'
    rows=[]
    for name in ('paysim_20261201','cic_ddos_live_20261201'):
        directory=root/name
        summary=json.loads((directory/'summary.json').read_text())
        samples=json.loads((directory/'samples.json').read_text())
        predictions=[json.loads(line) for line in (directory/'predictions.jsonl').read_text().splitlines()]
        positives=sum(r['event']['ground_truth']=='RISKY' for r in samples['records'])
        for architecture,s in summary['architectures'].items():
            records=[r for r in predictions if r['architecture']==architecture]
            tp=sum(r.get('prediction')=='RISKY' and r['actual']=='RISKY' for r in records if r['status']=='ok')
            metrics=s.get('decision_metrics',{})
            rows.append({'dataset':name,'architecture':architecture,'planned':s['planned'],
                         'attempted':s['attempted'],'failures':s['failures'],'abstentions':s['abstentions'],
                         'decision_coverage':s['decision_coverage'],'accuracy_decided':metrics.get('accuracy'),
                         'precision_decided':metrics.get('precision'),'recall_decided':metrics.get('recall'),
                         'f1_decided':metrics.get('f1'),'macro_f1_decided':metrics.get('macro_f1'),
                         'detected_attacks_over_all_sample_attacks':tp/positives,
                         'correct_over_all_sample_records':s['correct_over_planned'],
                         'llm_calls':sum(len(r.get('result',{}).get('usage',[])) for r in records),
                         'mean_latency_ms':s['mean_latency_ms']})
    with (root/'comparison.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    text=['# External benchmark evaluation — 1–2 December 2026','',
          'These are diagnostic results from the existing application, not production-readiness certification.',
          'PaySim: independently published simulated mobile-money transactions. CIC: controlled network capture, Friday DDoS/benign subset only.',
          'Each live comparison uses 32 records: 16 benign and 16 fraud/attack. Balanced samples do not preserve natural prevalence.',
          'PaySim records were sampled from the final 20% of chronological rows; customer features use preceding records only. This is post-transaction triage, not payment authorization.',
          'CIC sampling is per-flow, not a temporal split. The current adapter supplies only port, duration and packet rate.',
          'No model was trained or fine-tuned. Rules, prompts and the retrieval corpus were not tuned on these test answers.',
          '', '| Dataset | Architecture | Attempted | Coverage | Accuracy on decisions | Fraud/attack F1 on decisions | Attacks detected / all sampled attacks | Failures | Abstentions | LLM calls |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    fmt=lambda x:'—' if x is None else f'{100*x:.2f}%'
    for r in rows:
        text.append(f'| {r["dataset"]} | {r["architecture"]} | {r["attempted"]}/{r["planned"]} | {fmt(r["decision_coverage"])} | {fmt(r["accuracy_decided"])} | {fmt(r["f1_decided"])} | {fmt(r["detected_attacks_over_all_sample_attacks"])} | {r["failures"]} | {r["abstentions"]} | {r["llm_calls"]} |')
    text += ['', '## Interpretation', '',
             '- Failed API calls and abstentions are excluded from decided-record metrics, but are visible in coverage and all-sample measures. Do not compare conditional accuracy without those columns.',
             '- Multi-Agent RAG is the deployed rule-gated workflow. When the gate says SAFE, no downstream LLM investigation occurs. Zero LLM calls means this row evaluates the gate, not LLM reasoning.',
             '- Small sample uncertainty is substantial; Wilson intervals are saved in each summary.json.',
             '- RAG uses the existing lexical retrieval configuration and application corpus. This is not a semantic-embedding or specialized network-IDS model benchmark.',
             '- Adding data does not train the existing detector. Improvement requires development data and new features/detectors, followed by a fresh untouched test set.',
             '- Public-benchmark contamination in pretrained LLMs cannot be ruled out.',
             '- Original source manifests, hashes, samples, full outputs and retry attempts are retained alongside these results.',
             '- Detailed confusion matrices (including abstentions/failures), MCC, specificity, balanced accuracy, macro/weighted F1, token usage and timing are in detailed_measurements.json.',
             '- Latencies include rate-limiter waiting on resumed calls and must not be treated as an unthrottled speed comparison.',
             '- ROC-AUC and PR-AUC are not reported because the architectures do not emit comparable continuous prediction scores. Semantic grounding and recommendation quality require human review.',
             '', '## Full CIC subset rule baseline', '']
    full=json.loads((root/'cic_full_rules.json').read_text())
    text += [f'All {full["n"]:,} valid flows; 2 rejected by adapter. Accuracy: {fmt(full["accuracy"])}; precision: {fmt(full["precision"])}; attack recall: {fmt(full["recall"])}; F1: {fmt(full["f1"])}.',
             f'Confusion matrix: {full["confusion_matrix"]}. This confirms the packet-rate rule is inadequate for this DDoS subset.',
             '', 'Sources: https://www.kaggle.com/datasets/ealaxi/paysim1 ; https://www.unb.ca/cic/datasets/ids-2017.html ; mirror https://huggingface.co/datasets/muzom/CIC-IDS2017']
    retrieval_path=root/'retrieval_measurements.json'
    if retrieval_path.exists():
        retrieval=json.loads(retrieval_path.read_text())
        text += ['', '## Separate knowledge retrieval check', '', retrieval['scope'],
                 f'Retrieval mode: {retrieval["retrieval_mode"]}. Metrics: {retrieval["metrics"]}.',
                 'These 10 hand-labelled queries evaluate retrieval, not external attack detection or semantic truth of generated explanations.']
    (root/'report.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
    print(json.dumps(rows,indent=2))


if __name__=='__main__':
    main()
