from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

# File locations
root = Path(__file__).resolve().parent
file = root / 'output' / 'algorithm_summary.csv'
output = root / 'output' / 'algorithm_charts'
output.mkdir(parents=True, exist_ok=True)

# Read the summary table
data = pd.read_csv(file)
data['algorithm'] = data['algorithm'].replace('SA + Decision Tree', 'SA + DT')
algorithms = ['Greedy', 'DFS + Pruning', 'A*', 'GA', 'SA', 'SA + DT', 'SA + MLP']

def draw_graph(mode, time_column, time_label):
    # Select data and arrange algorithms
    table = data[data['mode'] == mode]
    table = table.set_index('algorithm').loc[algorithms]

    projects = table['avg_projects'].tolist()
    times = table[time_column].tolist()
    x = list(range(len(algorithms)))

    # Create two Y-axes
    fig, ax1 = plt.subplots(figsize=(10, 5.2))
    ax2 = ax1.twinx()

    line1, = ax1.plot(
        x, projects, 'o-', color='#1f77b4',
        label='Average projects (higher is better)'
    )

    line2, = ax2.plot(
        x, times, 's--', color='#4B5563',
        label=time_label + ' (lower is better)'
    )

    ax1.set_xticks(x, algorithms)
    ax1.set_xlabel('Algorithm')

    ax1.set_ylabel('Average number of projects', color='#1f77b4')
    ax2.set_ylabel(time_label + ' (min)', color='#4B5563')

    ax1.tick_params(axis='y', labelcolor='#1f77b4')
    ax2.tick_params(axis='y', labelcolor='#4B5563')

    ax1.grid(axis='y', alpha=0.2)
    ax1.margins(y=0.25)
    ax2.margins(y=0.25)

    # Show the value of each point
    for i in x:
        ax1.annotate(
            f'{projects[i]:.2f}', (i, projects[i]),
            xytext=(0, 10), textcoords='offset points',
            ha='center', fontsize=9, color='#1f77b4'
        )

        ax2.annotate(
            f'{times[i]:.2f}', (i, times[i]),
            xytext=(0, -15), textcoords='offset points',
            ha='center', fontsize=9, color='#4B5563'
        )

    fig.suptitle(mode.title() + ' Mode', fontsize=16, y=0.90)

    ax1.legend(
        handles=[line1, line2],
        loc='lower center',
        bbox_to_anchor=(0.5, 1.01),
        ncol=2, frameon=False, fontsize=9
    )

    fig.tight_layout(rect=(0, 0, 1, 0.90))
    fig.savefig(output / (mode + '_mode.png'), dpi=300)

draw_graph('full', 'avg_total_time_min', 'Total visiting time')
draw_graph('relaxed', 'avg_waiting_walking_min', 'Waiting + walking time')
plt.show()
