"""Building blocks for the transition G-code.

Values that depend on the machine, the filament or the plate are left as
``<SET_…>`` placeholders: the application warns while one remains, and a
firmware rejects the line, so a snippet can never run with a made-up value.
"""

from __future__ import annotations

SNIPPETS: list[tuple[str, str, str]] = [
    # (title, description, G-code)
    ("Lift the nozzle",
     "Relative Z move away from the part, then back to absolute coordinates.",
     "; lift the nozzle\nG91\nG1 Z<SET_LIFT_MM> F600\nG90"),
    ("Reset the extruder position",
     "Needed with absolute extrusion (M82) so the next part starts from E0.",
     "; reset extruder\nG92 E0"),
    ("Park the head",
     "Move the head away from the plate before ejection (absolute coordinates).",
     "; park the head\nG90\nG1 X<SET_PARK_X> Y<SET_PARK_Y> F6000"),
    ("Wait for the bed to cool (Klipper)",
     "Many materials release from the plate once it has cooled. Turns the bed off, "
     "waits, then reheats it for the next part.",
     "; cool the bed for release\nM140 S0\n"
     "TEMPERATURE_WAIT SENSOR=heater_bed MAXIMUM=<SET_RELEASE_TEMP>\n"
     "M190 S<SET_BED_TEMP>"),
    ("Wait for the release temperature (Klipper)",
     "Same, with the release temperature set on each part. Only for the parts sliced here.",
     "; cool the bed for release\nM140 S{RELEASE_TEMP}\n"
     "TEMPERATURE_WAIT SENSOR=heater_bed MAXIMUM={RELEASE_TEMP}"),
    ("Wait for someone to take the part off (Klipper)",
     "Stops the series until you resume. Needs [pause_resume] and a PAUSE macro that parks the head.",
     "; take the part off, then resume\nPAUSE"),
    ("Wait for the part on the scale (Klipper, CeleauGuard)",
     "Last line of the transition, after the ejection: the print goes on once the part has been weighed. "
     "Needs CeleauGuard and its CELEAU_CHECK macro on the printer.",
     "; the part must be on the scale before the next one\nCELEAU_CHECK PART={PART_INDEX} COUNT={PART_COUNT} MASS={PART_MASS}"),
    ("Wait for someone to take the part off (Marlin)",
     "Stops until the button of the printer is pressed. Check that your firmware obeys M0.",
     "; take the part off, then press the button\nM0 Take the part off"),
    ("Pause for a fixed time",
     "Dwell; P is in milliseconds.",
     "; dwell\nG4 P<SET_MS>"),
    ("Advance the belt (Klipper manual_stepper)",
     "Needs a [manual_stepper] section; the name, distance and speed are yours.",
     "; eject on the belt\nMANUAL_STEPPER STEPPER=<SET_STEPPER_NAME> "
     "MOVE=<SET_DISTANCE_MM> SPEED=<SET_SPEED>"),
    ("Show progress",
     "Display message; the firmware must support M117 (Klipper: [display_status]).",
     "M117 Done {PART_INDEX}/{PART_COUNT}"),
    ("Remember the last finished part (Klipper)",
     "Needs a [save_variables] section. After a stop, the value tells where to "
     "resume (Parts to print = value + 1 and a dash).",
     "SAVE_VARIABLE VARIABLE=last_part VALUE={PART_INDEX}"),
]
