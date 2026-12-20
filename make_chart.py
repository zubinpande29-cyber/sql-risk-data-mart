"""Build outputs/desk_pnl_exposure.png from the saved report CSVs (offline, standard plotting only)."""
import csv
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read(name):
    with open(ROOT / 'reports' / name, newline='') as f:
        return list(csv.DictReader(f))


def by_desk(rows, value):
    series = {}
    for r in rows:
        series.setdefault(r['desk_id'], []).append((r['report_date'], float(r[value])))
    return series


cumulative = by_desk(read('04_rolling_pnl.csv'), 'cumulative_pnl')
gross = by_desk(read('02_desk_exposure.csv'), 'gross_exposure')
colors = {'Equity': '#2a6fdb', 'Macro': '#d9822b', 'RelativeValue': '#3a9d5d'}

fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
for ax, data, title, label in [
        (axes[0], cumulative, 'Cumulative net P&L by desk (synthetic trades, real prices)', 'USD'),
        (axes[1], gross, 'Gross exposure by desk', 'USD')]:
    for desk, points in data.items():
        ax.plot(range(len(points)), [v for _, v in points], label=desk, color=colors.get(desk), linewidth=1.6)
    ax.set_title(title, loc='left', fontsize=11)
    ax.set_ylabel(label)
    ax.grid(alpha=0.25)
    ax.spines[['top', 'right']].set_visible(False)
axes[0].axhline(0, color='#888', linewidth=0.8)
axes[0].legend(frameon=False, ncol=3, loc='upper left')
dates = [d for d, _ in next(iter(cumulative.values()))]
ticks = list(range(0, len(dates), 25))
axes[1].set_xticks(ticks)
axes[1].set_xticklabels([dates[i] for i in ticks], rotation=30, ha='right')
fig.tight_layout()
out = ROOT / 'outputs'
out.mkdir(exist_ok=True)
fig.savefig(out / 'desk_pnl_exposure.png', dpi=130)
print('wrote', out / 'desk_pnl_exposure.png')
