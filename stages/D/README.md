# Stage D: directed cross-role transitions

**Reads:** the Stage C turns.
**Writes:** `outputs/bird_transitions.csv` (each change from one role to another between consecutive turns) and `outputs/role_network_edges.csv` (transition counts for each directed pair of roles).

These counts are the input for a directed role network such as the one described in the article.

## Figure

![Directed cross-role transition network (fictional data)](outputs/figures/D_role_network.png)

Arrow width and label give the number of transitions from one role to the next; n is the number of transitions into and out of each role. The figure is redrawn from this stage's output each time the stage runs and shows fictional data only. To redraw it on its own: `python plot_figures.py D`.

Run from the repository root:

```bash
python workflow.py --stage D
```

or `python stages/D/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
