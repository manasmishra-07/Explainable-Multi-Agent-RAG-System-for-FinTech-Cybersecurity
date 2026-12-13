"""Render publication figures only from measured experiment files."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    summary = json.loads((ROOT/'research/results/summary.json').read_text())
    target = ROOT/'research/figures'
    target.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout='constrained')
    for ax, metrics, names, title in [(axes[0], summary['detection'], ['accuracy','precision','recall','f1'], 'Rule detection: held-out synthetic scenarios'), (axes[1], summary['retrieval'], ['hit_at_k','recall_at_k','mrr_at_k'], 'Lexical retrieval baseline (K=5)')]:
        values = [metrics[name] for name in names]
        bars = ax.bar([name.replace('_',' ').title() for name in names], values, color='#476ca8', width=.6)
        ax.set_ylim(0,1.12);ax.set_ylabel('Score');ax.set_title(title, fontsize=10)
        ax.spines[['top','right']].set_visible(False)
        ax.bar_label(bars, labels=[f'{v:.3f}' for v in values], padding=4, fontsize=9)
        ax.tick_params(axis='x', labelsize=8)
    fig.suptitle(f"FinPay evaluation · {summary['provenance']['test_scenarios']} test scenarios · seed 42", fontsize=12)
    fig.savefig(target/'evaluation.png', dpi=200)
    fig.savefig(target/'evaluation.pdf')
    print(target/'evaluation.png')
