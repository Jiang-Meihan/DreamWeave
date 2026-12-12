"""Experiment 3: paired ablation of SA, SA + Decision Tree and SA + MLP.
Read the seven-algorithm results, without running the searches a second time.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from validation.prediction_validation import OUT, write

NAMES = ['SA', 'SA + Decision Tree', 'SA + MLP']


def main():
    df = pd.read_csv(OUT / 'algorithm_comparison.csv', keep_default_na=False)
    df = df[df.algorithm.isin(NAMES)]
    paired = []
    summary = []
    for mode in ['full', 'relaxed']:
        g = df[df['mode'] == mode]
        ix = ['case', 'algorithm_seed']
        ok = g.pivot(index=ix, columns='algorithm', values='success')
        if set(ok.columns) != set(NAMES) or ok.empty or ok.isna().any().any():
            raise ValueError('Missing paired SA results; run algorithm_comparison first.')
        common = ok.index[ok.eq(1).all(axis=1)]
        baseline = g[g.algorithm == 'SA'].set_index(ix)
        for name in NAMES:
            x = g[g.algorithm == name].set_index(ix).loc[baseline.index]
            cols = ['world_seed', 'weekday', 'start', 'end', 'must', 'closed']
            if not x[cols].equals(baseline[cols]):
                raise ValueError('The compared routes do not share the same scenario.')
            shared = x.loc[common]
            summary.append(dict(mode=mode, algorithm=name, runs=len(x),
                                success_rate=x.success.mean(), avg_completed_all=x.completed.mean(),
                                common_success_runs=len(common), common_avg_time=shared.total_min.mean(),
                                common_avg_completed=shared.completed.mean()))
        baseline = g[g.algorithm == 'SA'].set_index(ix)
        for name in ['SA + Decision Tree', 'SA + MLP']:
            x = g[g.algorithm == name].set_index(ix)
            counts = [0, 0, 0]
            same = []
            for key, a in baseline.iterrows():
                b = x.loc[key]
                if a.success and b.success:
                    same.append((a.total_min, b.total_min, a.completed, b.completed))

                def rank(r):
                    return (0,) if not r.success else (1, -r.total_min, r.completed) if mode == 'relaxed' else (1, r.completed, -r.total_min)
                counts[0 if rank(b) > rank(a) else 1 if rank(b) == rank(a) else 2] += 1
            avg = np.mean(same, axis=0) if same else [np.nan] * 4
            paired.append(dict(mode=mode, algorithm=name, wins=counts[0], ties=counts[1], losses=counts[2], both_success=len(same), SA_time=avg[0], hybrid_time=avg[1], SA_count=avg[2], hybrid_count=avg[3]))
    write('sa_ablation.csv', paired)
    write('sa_ablation_summary.csv', summary)
    print(pd.DataFrame(paired).to_string(index=False))
    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == '__main__':
    main()
