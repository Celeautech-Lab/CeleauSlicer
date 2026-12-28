<!-- words: bridge no support span -->
[Documentation](index.md) › Strength, supports and adhesion

# No support under the bridges

Leaves without support the spans held at both ends, up to a length you choose. What hangs on one side only is still supported. In the support settings.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

*Always there.*

## How to use it

Tab **Support**: turn **Leave the bridges without support** on, and give the longest span that your printer bridges well. What hangs on one side only is still supported.

## Settings

<!-- settings -->
| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="support_skip_bridges"></a>**Leave the bridges without support**<br>`support_skip_bridges` | Less support to remove, but the underside of a bridge sags a little: try yours with a test piece. For one object too. | turned off |  |
| <a id="support_bridge_max"></a>**Longest bridge without support**<br>`support_bridge_max` | Find yours with the bridge bench. For one object too. | 15 mm | 0 – 200 |
<!-- /settings -->

## Limits

- The underside of a bridge sags a little: find your longest span with the bridge [test bench](benches.md).

## See also

<!-- see: arc_overhangs overhang_steps print_check -->
[Overhangs in arcs, without support](arc_overhangs.md) · [Gradual slow-down on overhangs](overhang_steps.md) · [Check before printing](print_check.md)
