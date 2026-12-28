<!-- words: DOE design of experiments factorial taguchi plackett burman box behnken anova regression -->
[Documentation](index.md) › Engineer mode

# Plans of experiments

Change several settings at once, and learn more from fewer prints.

> **Not tested with real bars.** The statistics were compared with statsmodels and SciPy. No bar was printed nor broken.

![Experiments, with simulated results](../../media/experiments.png)

*Simulated results: no part was printed for this picture.*

1. In the **Lab** page, make a **New plan**: the settings to vary, their values, and what you will measure.
2. Choose the kind of plan: full, fraction X^(n-k) with 2 to 5 values per setting (resolution, generators that can be edited, defining relation, usual Taguchi tables), Plackett-Burman, Box-Behnken, central composite, or the most informative runs for a number that you choose.
3. The runs come out in a random order, as numbered parts, on plates that keep together what changes the whole machine.
4. Type the results, paste them, or read a CSV.
5. Read the effects, the analysis of variance, the curves, the maps and the checks of the model. **Best settings** gives values for one or several results, with an interval, and three parts to confirm them.

## Limits

- A setting that changes the whole plate, such as the temperature, is mixed with everything else that differs between two prints. The page says so.
- Outside the range that was tried, the model knows nothing.
