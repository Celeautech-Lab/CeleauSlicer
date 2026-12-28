<!-- words: pressure equalizer smoothing bowden -->
[Documentation](index.md) › Quality of the print

# Gradual changes of flow

Between a fast line and a slow one drawn without a stop, the fast one slows down little by little: no blob nor hollow where they meet. For printers without pressure advance, mostly with a long tube. In the speed settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*A plugin: off until you turn it on in the Plugins page.*

## How to use it

Tab **Speed**, group **Flow**: give **Largest change of flow** a high value, then lower it until the blob after the corners disappears. The lower, the longer the slow-down.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="flow_change"></a>**Largest change of flow**<br>`flow_change` | 0 = no limit. The lower, the longer the slow-down: start high and lower it until the blob after the corners disappears. With the pressure advance, leave it at 0. | 0 mm³/s² | 0 – 10000 |
<!-- /settings -->

## Limits

- With the pressure advance, leave it at 0.

## See also

<!-- see: coast benches -->
[Early stop at the end of the lines](coast.md) · [Test benches](benches.md)
