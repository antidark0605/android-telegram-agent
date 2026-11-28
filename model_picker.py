"""Present the AGY catalog as models and their available effort levels."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from telegram_api import FORMATTED_TEXT_LIMIT
from vendor.telegram_ui import utf16_length

EFFORT_LABELS = {"low": "low", "medium": "medium", "high": "high", "xhigh": "Extra"}
EFFORT_SUFFIX = re.compile(r"\s+\((?:low|medium|high|xhigh|extra(?: high)?)\)$", re.I)


@dataclass
class ModelFamily:
    label: str
    variants: dict[str, str] = field(default_factory=dict)


def group_models(options: list[tuple[str, str]]) -> tuple[ModelFamily, ...]:
    families: dict[tuple[str, bool], ModelFamily] = {}
    for slug, label in options:
        base, _, effort = slug.rpartition("-")
        has_effort = effort in EFFORT_LABELS
        key = (base, True) if has_effort else (slug, False)
        if key not in families:
            name = EFFORT_SUFFIX.sub("", label) if has_effort else label
            families[key] = ModelFamily(name[:36])
        families[key].variants[effort if has_effort else ""] = slug
    return tuple(families.values())


def selected_variant(families: tuple[ModelFamily, ...],
                     current: str | None) -> tuple[int | None, str]:
    for index, family in enumerate(families):
        for effort, slug in family.variants.items():
            if slug == current:
                return index, effort
    return None, ""


def resolve_selection(families: tuple[ModelFamily, ...], current: str | None,
                      action: str) -> str | None:
    number, sep, effort = action.partition(":")
    if not number.isascii() or not number.isdecimal():
        return None
    index = int(number)
    if index >= len(families):
        return None
    variants = families[index].variants
    current_index, current_effort = selected_variant(families, current)
    if sep:
        # An effort button from a previous family must not change the model.
        if index != current_index or effort not in EFFORT_LABELS:
            return None
        return variants.get(effort)
    return (variants.get(current_effort) or variants.get("medium")
            or next(iter(variants.values())))


def model_menu(families: tuple[ModelFamily, ...], current: str | None
               ) -> tuple[str, dict, str | None]:
    index, effort = selected_variant(families, current)
    family = families[index] if index is not None else None
    effort_levels = [level for level in EFFORT_LABELS if family and level in family.variants]
    current_label = current[:80] if isinstance(current, str) and current else "not selected"
    if family is not None:
        current_label = family.label
    summary = EFFORT_LABELS.get(effort, "not available")

    def body(formatted: bool) -> str:
        bold = (lambda value: f"<b>{value}</b>") if formatted else str
        code = (lambda value: f"<code>{html.escape(value)}</code>") if formatted else str
        lines = [bold("🎛 Model"), "—————",
                 f"{bold('current')}: {code(current_label)}",
                 f"{bold('reasoning / effort')}: {code(summary)}", "",
                 bold("Select model")]
        for i, option in enumerate(families):
            suffix = "  current" if i == index else ""
            lines.append(f"{i + 1}. {code(option.label)}{suffix}")
        if effort_levels:
            lines.extend(["", bold("Select reasoning / effort"),
                          ", ".join(code(EFFORT_LABELS[level]) for level in effort_levels)])
        return "\n".join(lines)

    models = [
        {"text": ("✓ " if i == index else "") + option.label,
         "callback_data": f"model:{i}"}
        for i, option in enumerate(families)
    ]
    rows = [models[i:i + 2] for i in range(0, len(models), 2)]
    efforts = [
        {"text": ("✓ " if level == effort else "") + "Effort: " + EFFORT_LABELS[level],
         "callback_data": f"model:{index}:{level}"}
        for level in effort_levels
    ]
    rows.extend(efforts[i:i + 3] for i in range(0, len(efforts), 3))
    markup = {"inline_keyboard": rows}
    text = body(True)
    if utf16_length(text) > FORMATTED_TEXT_LIMIT:
        return body(False), markup, None
    return text, markup, "HTML"
