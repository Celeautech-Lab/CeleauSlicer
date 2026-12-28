"""What an AI can ask for. The same list for every client; carried out by ``ui/assistant_bench.py``.

Schemas stay simple on purpose (no references, no alternatives): every client understands them. Texts are in English, the AI
translates for the user.
"""

from __future__ import annotations

import math

from slicer import usage

USE_LIST = tuple(usage.USES)
_USES = "; ".join(f"{k}: {u['title']} ({u['text'].rstrip('.')})" for k, u in usage.USES.items())
ID = {"type": "string", "description": "print_id given by prepare_print", "maxLength": 60}
PRINTER = {"type": "string", "description": "Name of the connected printer, as given by get_status. Needed when there are several.", "maxLength": 120}
POINT = {"type": "array", "items": {"type": "number", "minimum": -2000, "maximum": 2000}, "minItems": 2, "maxItems": 2}
XYZ = {"type": "array", "items": {"type": "number", "minimum": -2000, "maximum": 2000}, "minItems": 3, "maxItems": 3}
SIZE = {"type": "number", "minimum": 0.1, "maximum": 2000}

SOLID = {
    "type": "object",
    "properties": {
        "shape": {"type": "string", "enum": ["box", "cylinder", "cone", "sphere", "prism", "turned"],
                  "description": "box: size. cylinder: diameter, height. cone: diameter, top_diameter, height. sphere: diameter. prism: outline (closed polygon in x, y) raised by height. "
                                 "turned: outline as [radius, z] points, turned around the z axis."},
        "action": {"type": "string", "enum": ["add", "cut"], "description": "add material (default), or cut a hole. Applied in the order of the list."},
        "size": {**XYZ, "description": "box only: x, y, z in mm"},
        "diameter": SIZE, "top_diameter": {"type": "number", "minimum": 0, "maximum": 2000}, "height": SIZE,
        "outline": {"type": "array", "items": POINT, "minItems": 3, "maxItems": 200},
        "at": {**XYZ, "description": "Center of the base of the solid, in mm (its bottom face for box, cylinder, cone and prism; its lowest point for sphere; z = 0 and r = 0 of the outline for turned; "
                                     "origin of the outline for prism). Default 0, 0, 0."},
        "turn": {**XYZ, "description": "Rotation in degrees around x, then y, then z, about the point 'at'"},
        "round_edges": {"type": "number", "minimum": 0, "maximum": 500, "description": "Radius of the edges parallel to the height of a box or prism, in mm"}},
    "required": ["shape"], "additionalProperties": False}

PART = {
    "type": "object",
    "properties": {
        "model": {"type": "string", "description": "File name from find_models or draw_model, or a full path inside a folder that the user allowed", "maxLength": 600},
        "use": {"type": "string", "enum": list(USE_LIST), "description": f"What the part is for. {_USES}"},
        "copies": {"type": "integer", "minimum": 1, "maximum": 200},
        "scale_percent": {"type": "number", "minimum": 1, "maximum": 10000, "description": "Only if the user asked for another size. 2540 for a model drawn in inches."},
        "turn": {**XYZ, "description": "Rotation in degrees around x, y, z before laying the part on the bed"},
        "lay_down": {"type": "boolean", "description": "Let the software look for the way to lay the part that leaves the least in the air. It may weaken a part that is pulled or bent."},
        "settings": {"type": "object", "description": "Only when the user wants something precise that the use does not give, such as {\"infill_density\": 60}. Names, units and limits: find_settings.",
                     "additionalProperties": {"type": ["number", "string", "boolean"]}}},
    "required": ["model", "use"], "additionalProperties": False}


def _tool(name: str, title: str, description: str, properties: dict, required=(), read=True, destroys=False, repeats=True) -> dict:
    return {"name": name, "title": title, "description": description,
            "inputSchema": {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False},
            "annotations": {"title": title, "readOnlyHint": read, "destructiveHint": destroys, "idempotentHint": repeats, "openWorldHint": False}}


TOOLS = [
    _tool("get_guide", "Read the guide", "Read this once before the first print of a conversation: what to ask the user, how to choose the use and the material, what to check before a start, what never to do.", {}),
    _tool("get_status", "See the printers", "Printer and filament chosen in CeleauSlicer, filaments that can be chosen, connected printers with their state (temperatures, progress, loaded filaments), and what you are "
          "allowed to do.", {}),
    _tool("find_models", "Look for models", "Lists the 3D models (STL, 3MF, OBJ, STEP) of the folders that the user allowed, the most recent first.",
          {"search": {"type": "string", "description": "Words that the file name holds; empty for the latest files", "maxLength": 200}}),
    _tool("find_settings", "Look for settings", "Finds slicing settings by words, with their unit, limits and current value. Only needed for a precise request that the use does not cover.",
          {"search": {"type": "string", "description": "English words, such as 'infill density' or 'seam'", "maxLength": 100}}, ["search"]),
    _tool("draw_model", "Draw a simple part", "Makes a simple part from boxes, cylinders, cones, spheres, prisms and turned outlines, added and cut in order. For wedges, spacers, brackets, boxes, hooks, washers. "
          "Dimensions in mm, z up, the part stands on z = 0. Tell the user the dimensions you chose, and ask when one that matters is missing. Returns the name to give to prepare_print.",
          {"name": {"type": "string", "description": "Short name for the file", "maxLength": 60}, "solids": {"type": "array", "items": SOLID, "minItems": 1, "maxItems": 100}},
          ["name", "solids"], read=False, repeats=False),
    _tool("get_upload_link", "Receive a model", "Gives a web page where the user can drop a model from this device, such as a phone. It lasts 30 minutes and takes one file, which then appears in find_models.",
          {}, read=False, repeats=False),
    _tool("prepare_print", "Prepare a print", "Puts the parts on a new plate and slices it. Each part has its own use, from which quality, strength, speed, supports and brim are decided. Nothing moves on the printer. "
          "Returns a print_id, the time, the grams, what was decided and why, and the warnings. When the state is 'working', call check_print until it changes.",
          {"parts": {"type": "array", "items": PART, "minItems": 1, "maxItems": 40},
           "filament": {"type": "string", "description": "Filament profile, from get_status. It must be the one that is loaded.", "maxLength": 120},
           "printer_profile": {"type": "string", "description": "Printer profile, from get_status, when there are several", "maxLength": 120},
           "replaces": {**ID, "description": "print_id of an earlier version of the same print, which is thrown away"}},
          ["parts"], read=False, repeats=False),
    _tool("check_print", "Follow a print", "State of a prepared print: working, ready, problem, waiting_for_user, sending, printing, finished…, with time left.", {"print_id": ID}, ["print_id"]),
    _tool("see", "Look at a picture", "Picture of the prepared plate, or of the camera of the printer when it has one.",
          {"what": {"type": "string", "enum": ["plate", "camera"]}, "print_id": ID, "printer": PRINTER}, ["what"]),
    _tool("start_print", "Start a print", "Sends a ready print to the printer and starts it: it heats and moves at once. Only after the user, in this conversation, was told the time and the warnings, and answered that the "
          "bed is empty and clean and that the right filament is loaded. Never assume it, never decide it from a picture alone. A window may also ask for the agreement on the computer.",
          {"print_id": ID, "printer": PRINTER,
           "user_says_bed_is_empty": {"type": "boolean", "description": "true only if the user just said so for this print"},
           "user_says_filament_is_loaded": {"type": "boolean", "description": "true only if the user just said so for this print"}},
          ["print_id", "user_says_bed_is_empty", "user_says_filament_is_loaded"], read=False, destroys=True, repeats=False),
    _tool("control_print", "Pause, resume or stop", "Acts on the print under way. 'stop' loses the part. Only when the user asks for it.",
          {"action": {"type": "string", "enum": ["pause", "resume", "stop"]}, "printer": PRINTER}, ["action"], read=False, destroys=True, repeats=False),
    _tool("save_print", "Save the G-code", "Writes the G-code of a ready print in the CeleauSlicer folder of the user, to copy on a card or a USB key when the printer is not connected.", {"print_id": ID}, ["print_id"],
          read=False, repeats=False),
]
BY_NAME = {t["name"]: t for t in TOOLS}


def listing() -> list[dict]:
    return TOOLS


def failure(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": True}


TYPES = {"string": str, "boolean": bool, "object": dict, "array": list}


def _is(value, kind: str) -> bool:
    if kind in ("number", "integer"):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and (kind == "number" or value == int(value))
    return isinstance(value, TYPES[kind])


def check(schema: dict, value, where: str = "") -> None:
    """Raises ValueError with a sentence that the model can use to correct itself."""
    at = where or "the arguments"
    kinds = schema.get("type")
    kinds = [kinds] if isinstance(kinds, str) else kinds or []
    if kinds and not any(_is(value, k) for k in kinds):
        raise ValueError(f"{at}: expected {' or '.join(kinds)}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{at}: must be one of {', '.join(map(str, schema['enum']))}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not schema.get("minimum", -math.inf) <= value <= schema.get("maximum", math.inf):
            raise ValueError(f"{at}: must be between {schema.get('minimum', '-')} and {schema.get('maximum', '-')}")
    if isinstance(value, str) and len(value) > schema.get("maxLength", 100_000):
        raise ValueError(f"{at}: too long")
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 10_000):
            raise ValueError(f"{at}: must hold {schema.get('minItems', 0)} to {schema.get('maxItems', 10_000)} items")
        for k, v in enumerate(value):
            check(schema.get("items", {}), v, f"{where}[{k}]")
    if isinstance(value, dict):
        known, more = schema.get("properties", {}), schema.get("additionalProperties", True)
        for k in schema.get("required", []):
            if k not in value:
                raise ValueError(f"{at}: “{k}” is missing")
        for k, v in value.items():
            name = f"{where}.{k}" if where else str(k)
            if k in known:
                check(known[k], v, name)
            elif more is False:
                raise ValueError(f"{name}: unknown. Known: {', '.join(known) or 'nothing'}")
            elif isinstance(more, dict):
                check(more, v, name)
