"""Experiment 3: compare SA with its DT and MLP variants on paired cases."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from validation.prediction_validation import OUT
from validation.algorithm_comparison import summarize, SOURCE, MODEL_SOURCE

NAMES = ['SA', 'SA + Decision Tree', 'SA + MLP']
WEBSITE_SNAPSHOT_SOURCE = 'website_hourly_reference_and_historical_profile'


def main():
    rows = pd.read_csv(OUT / 'algorithm_comparison.csv', keep_default_na=False)
    sources = rows['data_source'].unique()
    if len(sources) != 1 or sources[0] not in (SOURCE, WEBSITE_SNAPSHOT_SOURCE):
        raise ValueError('Use a comparison CSV with one supported data source.')
    source = sources[0]

    df = rows.loc[rows.algorithm.isin(NAMES)].copy()
    if df.empty or not df.risk_model_source.eq(MODEL_SOURCE).all():
        raise ValueError('The comparison is missing results from the supported guidance model.')
    if 'scenario' not in df.columns:
        if source != WEBSITE_SNAPSHOT_SOURCE or df.snapshot_time.nunique() != 1:
            raise ValueError('This comparison requires a scenario column.')
        # The bundled comparison has one website snapshot for all cases.
        df['scenario'] = df.snapshot_time

    keys = ['mode', 'scenario', 'case', 'algorithm_seed']
    columns = ['case_seed', 'snapshot_time', 'weekday', 'start', 'end', 'must', 'closed',
               'acquisition', 'matched_rides', 'missing_rides', 'operating_status']
    if df.groupby(keys, dropna=False)[columns].nunique(dropna=False).gt(1).any().any():
        raise ValueError('The compared routes do not share the same scenario.')

    print(f'Comparison data source: {source}')
    summarize(df, NAMES, 'sa_ablation.csv', data_source=source)


if __name__ == '__main__':
    main()
