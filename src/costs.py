"""Cost of a series and selling price per piece.

Every value comes from the user; a cost whose data is missing is listed as
missing and never replaced by a guess.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FIELDS = (   # (setting, label, unit, help)
    ("filament_price_per_kg", "Filament price", "€/kg", ""),
    ("machine_rate_per_h", "Machine rate", "€/h", "Wear and purchase of the printer, spread over its hours of printing."),
    ("machine_power_w", "Average power", "W", "Measured with a plug-in meter over a whole print, not the power of the supply."),
    ("electricity_price", "Electricity price", "€/kWh", ""),
    ("labor_rate_per_h", "Labour rate", "€/h", "What an hour of your time must bring in."),
    ("labor_setup_min", "Preparation per series", "min", "Slicing, spool, starting the printer."),
    ("labor_piece_min", "Work per piece", "min", "Cleaning, checking, packing."),
    ("failure_pct", "Failure rate", "%", "Share of the pieces to print again."),
    ("margin_pct", "Margin", "% of the price", "50 % means that half of the selling price is margin."),
)


@dataclass
class Cost:
    pieces: int
    lines: list[tuple[str, float]]                 # (name, € for the series)
    missing: list[str] = field(default_factory=list)
    price: float | None = None                     # selling price per piece

    @property
    def total(self) -> float:
        return sum(v for _, v in self.lines)

    @property
    def per_piece(self) -> float:
        return self.total / self.pieces if self.pieces else 0.0


def compute(pieces: int, time_s: float | None, grams: float | None, values: dict) -> Cost:
    v = {k: values.get(k) for k, *_ in FIELDS}
    lines, missing = [], []

    def add(name, amount):
        (missing.append(name) if amount is None else lines.append((name, amount)))
    hours = None if time_s is None else time_s / 3600
    add("Material", None if grams is None or not v["filament_price_per_kg"] else grams / 1000 * v["filament_price_per_kg"])
    add("Machine", None if hours is None or not v["machine_rate_per_h"] else hours * v["machine_rate_per_h"])
    add("Electricity", None if hours is None or not v["machine_power_w"] or not v["electricity_price"]
        else hours * v["machine_power_w"] / 1000 * v["electricity_price"])
    minutes = (v["labor_setup_min"] or 0) + pieces * (v["labor_piece_min"] or 0)
    add("Labour", None if not v["labor_rate_per_h"] or not minutes else minutes / 60 * v["labor_rate_per_h"])
    fail = (v["failure_pct"] or 0) / 100
    if fail:
        # Failed pieces cost material, machine time and electricity again.
        again = sum(a for n, a in lines if n != "Labour") * fail / (1 - fail)
        lines.append(("Failures", again))
    cost = Cost(pieces, lines, missing)
    if pieces and lines and v["margin_pct"]:
        cost.price = cost.per_piece / (1 - v["margin_pct"] / 100)
    return cost
