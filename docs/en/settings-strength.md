[Documentation](index.md) › Every setting

# Settings: Strength

Every setting of this tab: what it does, its usual value, its limits.

> **Never printed.** The G-code is checked by calculation (automatic tests), not on a machine.

## Walls

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="wall_count"></a>**Wall loops**<br>`wall_count` | Lines around the part. The strength comes from them more than from the infill. For one object too. | 3 | 0 – 100 |
| <a id="wall_order"></a>**Wall order**<br>`wall_order` | Outer first: sizes closer to the model. Inner first: better overhangs. For one object too. | Inner then outer | Inner then outer, Outer then inner |
| <a id="thin_walls"></a>**Print thin walls**<br>`thin_walls` | Single line of variable width where two walls do not fit. For one object too. | turned on |  |
| <a id="adaptive_walls"></a>**Variable width walls**<br>`adaptive_walls` | Facing walls share the thickness left between them instead of leaving a gap or overlapping. For one object too. | turned on |  |
| <a id="gap_fill"></a>**Fill the gaps between walls**<br>`gap_fill` | A thin line closes what is left between two walls. For one object too. | turned on |  |
| <a id="avoid_crossing_walls"></a>**Travel inside the part**<br>`avoid_crossing_walls` | Travels go around holes instead of crossing walls: less stringing, fewer retractions. For one object too. | turned on |  |
| <a id="detect_overhangs"></a>**Slow down on overhangs**<br>`detect_overhangs` | The walls that hang in the air take the speed and the fan of the overhangs. For one object too. | turned on |  |
| <a id="brick_layers"></a>**Walls laid like bricks**<br>`brick_layers` | Made to resist better between the layers: measure it on your own machine, with and without. Walls are printed in two passes, a little slower. Patents are discussed around this pattern, mostly in the United States: check before you sell parts made this way there. For one object too. | turned off |  |
| <a id="overhang_gradual"></a>**Overhangs: gradual slow-down**<br>`overhang_gradual` | A quarter of the line in the air: a third of the way to the overhang speed and fan. Half: two thirds. More: all the way. For one object too. | turned off |  |

## Top and bottom

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="top_layers"></a>**Top layers**<br>`top_layers` | Closed layers on top. Too few let the infill show through. For one object too. | 5 | 0 – 1000 |
| <a id="top_thickness"></a>**Minimum top thickness**<br>`top_thickness` | More layers are added if the top is thinner than this. For one object too. | 0.8 mm | 0 – 100 |
| <a id="top_pattern"></a>**Pattern of the top**<br>`top_pattern` | In order: each line is drawn after its neighbour, always from the same side. The surface shines the same way everywhere. For one object too. | Zigzag | Zigzag, Zigzag, in order, Lines, in order, Aligned lines, Concentric, Hilbert curve, Spiral, Eight-pointed star |
| <a id="bottom_pattern"></a>**Pattern of the first layer**<br>`bottom_pattern` | Drawing of the face that lies on the bed. For one object too. | Zigzag | Zigzag, Zigzag, in order, Lines, in order, Aligned lines, Concentric, Hilbert curve, Spiral, Eight-pointed star |
| <a id="bottom_layers"></a>**Bottom layers**<br>`bottom_layers` | Closed layers at the bottom. For one object too. | 4 | 0 – 1000 |
| <a id="bottom_thickness"></a>**Minimum bottom thickness**<br>`bottom_thickness` | More layers are added if the bottom is thinner than this. For one object too. | 0 mm | 0 – 100 |

## Infill

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="infill_density"></a>**Infill density**<br>`infill_density` | Share of plastic inside. 15 % suits most parts; above 40 %, more walls bring more. For one object too. | 15 % | 0 – 100 |
| <a id="infill_pattern"></a>**Infill pattern**<br>`infill_pattern` | Both cubic patterns that get denser have the chosen density near the surfaces and up to four times less in the middle. For one object too. | Gyroid | Gyroid, Grid, Triangles, Cubic, Rectilinear, Aligned lines, Stars, Honeycomb, Cubic, denser near the surfaces, Cubic, denser under the tops, Schwarz P, Schwarz D, Concentric, Hilbert curve, Spiral, Eight-pointed star |
| <a id="infill_angle"></a>**Infill angle**<br>`infill_angle` | Direction of the lines of the infill. For one object too. | 45 ° | 0 – 180 |
| <a id="infill_overlap"></a>**Infill / wall overlap**<br>`infill_overlap` | How far the infill goes into the walls, so that both hold together. Too much shows outside. For one object too. | 15 % | 0 – 60 |
| <a id="tree_infill"></a>**Only under the ceilings**<br>`tree_infill` | The density then sets the distance between the branches under a top face. The part is almost hollow: do not use it for a part that carries a load. For one object too. | turned off |  |
| <a id="tree_infill_angle"></a>**Slope of the branches**<br>`tree_infill_angle` | How far each layer may hang out over the one below. Higher saves more, lower is safer. For one object too. | 40 ° | 5 – 60 |
| <a id="infill_every"></a>**Printed every**<br>`infill_every` | 2: the infill of two layers in one pass, twice as thick. Walls, tops and bottoms keep their layers. For one object too. | 1 layers | 1 – 10 |
| <a id="infill_thickest"></a>**Thickest infill line**<br>`infill_thickest` | Above 80 %, a line is hardly pressed on the one below and holds less. The number of layers is reduced to stay under it. For one object too. | 80 % of the nozzle | 30 – 100 |

## Denser infill near the surfaces

| Setting | What it does | At first | Limits or choices |
| --- | --- | --- | --- |
| <a id="dense_walls"></a>**Along the walls, over**<br>`dense_walls` | Width of the denser band. 0 = none. For one object too. | 0 mm | 0 – 500 |
| <a id="dense_top"></a>**Under the top surfaces, over**<br>`dense_top` | Height of the denser zone. 0 = none. For one object too. | 0 mm | 0 – 500 |
| <a id="dense_density"></a>**Density there**<br>`dense_density` | Twice or three times the normal density keeps the lines aligned, except with the gyroid. For one object too. | 30 % | 1 – 100 |
