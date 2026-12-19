import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from validation.prediction_validation import OUT
from validation.algorithm_comparison import summarize

NAMES = ['SA', 'SA + Decision Tree', 'SA + MLP']


def main():
    data = pd.read_csv(OUT / 'algorithm_comparison.csv')
    data = data[data['algorithm'].isin(NAMES)]

    # Check whether the experimental conditions are the same
    keys = ['mode', 'scenario', 'case', 'algorithm_seed']

    for column in ['snapshot_time', 'must']:
        if (data.groupby(keys)[column].nunique() > 1).any():
            raise ValueError('The algorithms do not share the same case.')

    summarize(data, NAMES, 'sa_ablation.csv')


if __name__ == '__main__':
    main()