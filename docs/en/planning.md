<!-- words: schedule end time split spool duration cost price production sheet pdf csv -->
[Documentation](index.md) › Several prints in a row

# Planning and costs

When each part will be finished, how to split a long series, and what it costs.

> **Tested on the computer.** Nothing to print here: checked by automatic tests.

- **{Start}:** when the first file starts. The table gives the end of every part.
- **{Split the output}:** several files, each under a limit of filament or of duration: a spool, a night, a shift. A part is never cut.
- **Production sheet:** PDF or CSV, with the parts, the durations and the costs.

## Costs

Type your values in **Settings** → **Time and costs**: price of the filament, machine per hour, power and price of the electricity, labour, share of failures, margin. An empty field is left out, and said to be missing.

## Limits

- The durations are estimates: [Real print times](true_times.md) corrects them from your own prints.
- Each file is supposed to start right after the previous one.
- No tax is included in the selling price.
