"""Draw one illustrative figure each for Stages D, E and F from that stage's outputs.

Each figure is redrawn whenever its stage runs, from the stage's own output
files, and is saved as a PNG in stages/<stage>/outputs/figures/. The figures
show results from the fictional data only. If Matplotlib is not installed, the
stage still runs and the figure is skipped.

Run one figure on its own from the repository root, for example:
    python plot_figures.py D
"""
import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NOTE = 'Fictional data: illustration of workflow output'
SURFACE, INK, INK2, GRID = '#ffffff', '#191919', '#666666', '#e6e6e6'
BLUE = '#257de0'
# Sequential blue steps for the ordinal levels 0-4 (light to dark); U is neutral gray.
LEVEL_COLORS = {'U': '#b3b3b3', '0': '#9dc8f7', '1': '#519ced', '2': '#257de0', '3': '#1b64be', '4': '#0e3d7e'}
CODE_ORDER = ['ENG', 'EA', 'STEM', 'CAIE', 'ECU', 'AILR', 'SYS', 'TC']
CODE_NAMES = {'ENG': 'Student Engagement', 'EA': 'Epistemic Agency',
              'STEM': 'Applied AI, Data Science, and STEM Practices', 'CAIE': 'Critical AI Evaluation',
              'ECU': 'Emerging Conceptual Understanding', 'AILR': 'AI Limitations and Risks',
              'SYS': 'Systems-Level Impacts, Equity, and Governance', 'TC': 'Trust Calibration'}
LEVEL_NAMES = {'U': 'Unresolved', '0': 'No meaningful cross-role learning interaction',
               '1': 'Participation or instructional exposure',
               '2': 'Application, collaboration, or procedural scaffolding',
               '3': 'Reciprocal learning', '4': 'Reciprocal learning with joint knowledge construction'}


def _plt():
    try:
        import matplotlib
    except ImportError:
        return None
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': INK,
                         'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK,
                         'axes.edgecolor': GRID, 'svg.hashsalt': 'mda', 'figure.facecolor': SURFACE})
    return plt


def _read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def _save(plt, fig, stage, name):
    out = ROOT / 'stages' / stage / 'outputs' / 'figures'
    out.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, 0.01, NOTE, fontsize=8.5, color=INK2, ha='left', va='bottom', style='italic')
    target = out / name
    fig.savefig(target, dpi=200, facecolor=SURFACE, metadata={'Software': None})
    plt.close(fig)
    return target


def plot_D():
    """Directed cross-role transition network from role_network_edges.csv."""
    plt = _plt()
    if plt is None:
        return None
    from matplotlib.patches import FancyArrowPatch, Circle
    edges = [(r['source_role'], r['target_role'], int(r['weight']))
             for r in _read(ROOT / 'stages/D/outputs/role_network_edges.csv')]
    # Diamond layout: the pairs that share an axis (HS-DS, Teacher-MD) never cross another pair.
    pos = {'HS': (-1.0, 0.0), 'DS': (1.0, 0.0), 'Teacher': (0.0, 1.0), 'MD': (0.0, -1.0)}
    for a, b, _ in edges:
        for role in (a, b):
            if role not in pos:  # any further role is placed on a circle
                k = len(pos)
                pos[role] = (1.3 * math.cos(k), 1.3 * math.sin(k))
    top = max(w for *_, w in edges)
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    radius = 0.2
    for a, b, w in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        width = 1 + 7 * w / top
        arrow = FancyArrowPatch((x1, y1), (x2, y2), connectionstyle='arc3,rad=0.22',
                                arrowstyle=f'-|>,head_length={3 + width * 0.5},head_width={2 + width * 0.35}',
                                lw=width, color=BLUE, alpha=0.85, shrinkA=radius * 145, shrinkB=radius * 160,
                                zorder=1)
        ax.add_patch(arrow)
        # Label at the midpoint of the curved path, nudged to its outer side.
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        nx, ny = dy / length, -dx / length
        off = 0.22 * length * 0.5 + 0.06
        ax.text(mx + nx * off, my + ny * off, str(w), ha='center', va='center', fontsize=10, color=INK,
                bbox=dict(boxstyle='round,pad=0.18', fc=SURFACE, ec='none'), zorder=3)
    for role, (x, y) in pos.items():
        n = sum(w for a, b, w in edges if role in (a, b))
        ax.add_patch(Circle((x, y), radius, fc=SURFACE, ec=INK, lw=1.5, zorder=4))
        ax.text(x, y + 0.03, role, ha='center', va='center', fontsize=12, fontweight='bold', zorder=5)
        ax.text(x, y - 0.08, f'n = {n}', ha='center', va='center', fontsize=8.5, color=INK2, zorder=5)
    ax.set_xlim(-1.3, 1.3)
    ax.set_ylim(-1.3, 1.3)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.text(0.01, 0.045, 'Arrow width and label: number of directed transitions from one role to the next.\n'
             'n: transitions into and out of the role.', fontsize=8.5, color=INK2, ha='left', va='bottom')
    fig.subplots_adjust(left=0.02, right=0.98, top=0.99, bottom=0.11)
    return _save(plt, fig, 'D', 'D_role_network.png')


def plot_E():
    """Number of thematic-eligible episodes with each Appendix A code."""
    plt = _plt()
    if plt is None:
        return None
    rows = [r for r in _read(ROOT / 'stages/E/outputs/thematic_episodes.csv') if r['thematic_eligible'] in ('1', 'True')]
    counts = [sum(r[c] == '1' for r in rows) for c in CODE_ORDER]
    labels = [f'{c}  {CODE_NAMES[c]}' for c in CODE_ORDER]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    y = list(range(len(CODE_ORDER)))[::-1]
    ax.barh(y, counts, height=0.62, color=BLUE, zorder=2)
    for yi, n in zip(y, counts):
        ax.text(n + max(counts) * 0.01, yi, str(n), va='center', ha='left', fontsize=9.5, color=INK)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, max(counts) * 1.12)
    ax.set_xlabel(f'Episodes with the code (of {len(rows)} episodes with a student sentence)')
    ax.grid(axis='x', color=GRID, lw=0.8, zorder=0)
    ax.tick_params(length=0)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    fig.subplots_adjust(left=0.42, right=0.97, top=0.97, bottom=0.2)
    return _save(plt, fig, 'E', 'E_code_counts.png')


def plot_F():
    """Proposed interaction levels by activity, as stacked horizontal bars."""
    plt = _plt()
    if plt is None:
        return None
    rows = _read(ROOT / 'stages/F/outputs/interaction_windows.csv')
    # Activities in event order: by the earliest turn of each activity in the Stage C turns.
    first = {}
    for t in _read(ROOT / 'stages/C/outputs/common_turn_corpus.csv'):
        key = (t['day'], float(t['start_seconds']))
        first[t['activity']] = min(first.get(t['activity'], key), key)
    order = sorted({r['activity'] for r in rows}, key=lambda a: first.get(a, ('9', 0.0)))
    levels = [lv for lv in ['U', '0', '1', '2', '3', '4'] if any(r['proposed_level'] == lv for r in rows)]
    fig, ax = plt.subplots(figsize=(9, 6.6))
    y = list(range(len(order)))[::-1]
    left = [0] * len(order)
    for lv in levels:
        widths = [sum(r['activity'] == a and r['proposed_level'] == lv for r in rows) for a in order]
        ax.barh(y, widths, left=left, height=0.62, color=LEVEL_COLORS[lv], edgecolor=SURFACE, linewidth=2,
                label=f'Level {lv}: {LEVEL_NAMES[lv]}', zorder=2)
        left = [a + b for a, b in zip(left, widths)]
    for yi, total in zip(y, left):
        ax.text(total + 0.3, yi, str(total), va='center', ha='left', fontsize=9.5, color=INK)
    wrapped = [a if len(a) <= 34 else a[:a.rfind(' ', 0, 34)] + '\n' + a[a.rfind(' ', 0, 34) + 1:] for a in order]
    ax.set_yticks(y, wrapped)
    ax.set_xlim(0, max(left) * 1.1)
    ax.set_xlabel('Interaction windows')
    ax.grid(axis='x', color=GRID, lw=0.8, zorder=0)
    ax.tick_params(length=0)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.legend(loc='upper left', bbox_to_anchor=(0, -0.14), frameon=False, fontsize=9, title='Proposed level',
              title_fontsize=9.5, alignment='left')
    fig.subplots_adjust(left=0.3, right=0.97, top=0.98, bottom=0.37)
    return _save(plt, fig, 'F', 'F_levels_by_activity.png')


FIGURES = {'D': plot_D, 'E': plot_E, 'F': plot_F}


def draw(stage):
    """Draw a stage's figure; return its path, or None when Matplotlib is not installed."""
    target = FIGURES[stage]()
    if target is None:
        print(f'NOTE Stage {stage} figure skipped: Matplotlib is not installed', flush=True)
    return target


if __name__ == '__main__':
    for stage in (sys.argv[1:] or list(FIGURES)):
        print(draw(stage.upper()))
