"""Experiment 3: compare SA with its DT and MLP variants."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from validation.prediction_validation import OUT
from validation.algorithm_comparison import summarize, SOURCE, MODEL_SOURCE

NAMES = ['SA', 'SA + Decision Tree', 'SA + MLP']


def main():
    df = pd.read_csv(OUT / 'algorithm_comparison.csv', keep_default_na=False)
    df = df[df.algorithm.isin(NAMES)]
    if df.empty or not df.data_source.eq(SOURCE).all() or not df.risk_model_source.eq(MODEL_SOURCE).all():
        raise ValueError('Run the current algorithm_comparison first.')
    # Check that all three algorithms used the same user request and data.
    keys = ['mode', 'scenario', 'case', 'algorithm_seed']
    columns = ['case_seed', 'snapshot_time', 'weekday', 'start', 'end', 'must',
               'data_source', 'acquisition', 'matched_rides', 'missing_rides', 'operating_status']
    if df.groupby(keys)[columns].nunique(dropna=False).gt(1).any().any():
        raise ValueError('The compared routes do not share the same scenario.')
    summarize(df, NAMES, 'sa_ablation.csv')


if __name__ == '__main__':
    main()
