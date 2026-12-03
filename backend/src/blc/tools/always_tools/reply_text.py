"""Text the Always items tool returns to the chat model (spec 044, 045)."""

from __future__ import annotations

from blc.tools.always_tools.result import ALWAYS_COUNT_ORDER

FIELD_LABELS: dict[str, str] = {"tables": "tables", "drip_trays": "drip trays"}
EXAMPLE_CALL = '{"tables": 2, "drip_trays": 3}'


def _lines(counts: dict[str, int], worked_out_trays: int | None = None) -> list[str]:
    lines = ["Bus tubs: check", "Towels: check"]
    lines += [f"{item.capitalize()}: {counts[item]}" for item in ALWAYS_COUNT_ORDER if item in counts]
    if worked_out_trays is not None:
        lines.append(f"Drip trays: {worked_out_trays}")
    return lines


def ok_text(counts: dict[str, int], worked_out_trays: int | None = None) -> str:
    """`worked_out_trays` is set only when the drip trays came from drinks."""
    return "\n".join(_lines(counts, worked_out_trays))


def need_info_text(counts: dict[str, int], missing: list[str], drink_hint: str = "") -> str:
    labels = " and ".join(FIELD_LABELS[name] for name in missing)
    question = f"Please tell me how many {labels} there are?"
    return "\n".join(_lines(counts) + ([drink_hint] if drink_hint else []) + [question])


def invalid_text(bad: list[str]) -> str:
    fields = ", ".join(bad) if bad else "arguments"
    return (
        f"invalid {fields}: each value must be a whole number of 0 or more. "
        f"Expected format, for example: {EXAMPLE_CALL}"
    )
