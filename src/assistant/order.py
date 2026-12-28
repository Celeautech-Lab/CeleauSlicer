"""Order written by an AI that has no access to this computer, pasted by the user. The same content as the tool ``prepare_print``."""

from __future__ import annotations

import copy
import json
import re

from assistant import tools

MARK = "celeau_order"
BIGGEST = 200_000


class OrderError(ValueError):
    """What is wrong, for the user to send back to the AI."""


def _schema() -> dict:
    part = copy.deepcopy(tools.PART)
    part["properties"]["draw"] = tools.BY_NAME["draw_model"]["inputSchema"]
    part["required"] = ["use"]
    return {"type": "object", "properties": {MARK: {"type": "integer", "enum": [1]}, "parts": {"type": "array", "items": part, "minItems": 1, "maxItems": 40},
                                             "filament": {"type": "string", "maxLength": 120}, "note": {"type": "string", "maxLength": 2000}},
            "required": [MARK, "parts"], "additionalProperties": False}


SCHEMA = _schema()


def looks_like(text: str) -> bool:
    return MARK in text and len(text) <= BIGGEST


def read(text: str) -> dict:
    """The order inside this text, whatever surrounds it (a whole answer of the AI may be pasted)."""
    if not looks_like(text):
        raise OrderError("This text holds no order for CeleauSlicer")
    text = re.sub("[\u201c\u201d\u201e]", '"', text) if '"' + MARK not in text else text       # some chats turn the quotes
    text = text.replace("\u00a0", " ")
    found, wrong = None, ""
    for m in re.finditer(r"\{", text):
        try:
            data, _end = json.JSONDecoder().raw_decode(text, m.start())
        except (ValueError, RecursionError) as exc:
            wrong = wrong or str(exc)
            continue
        if isinstance(data, dict) and MARK in data:
            found = data
            break
    if found is None:
        raise OrderError(f"The order cannot be read: {wrong or 'it is cut'}. Ask the AI to write it again")
    try:
        tools.check(SCHEMA, found)
        for k, p in enumerate(found["parts"]):
            if ("model" in p) == ("draw" in p):
                raise ValueError(f"parts[{k}]: either “model” or “draw”")
    except ValueError as exc:
        raise OrderError(f"The order is not right: {exc}. Send this message to the AI") from None
    return found
