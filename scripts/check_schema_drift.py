"""Compare Cloudflare's published Clairic schemas with the copies vendored in tests/fixtures.

Prints a summary of what changed, property by property, then the full line diff. Exits with
status 1 when a schema changed. Clairic is in preview and Cloudflare does not announce schema
changes, so a change here means the answer models or settings may need an update.

Options:
    --update         Overwrite the vendored copies with the published schemas and exit 0.
    --report PATH    Also write the summary as Markdown to PATH.

The scheduled workflow (.github/workflows/schema-drift.yml) runs it with both options and turns
the report into an issue and a pull request.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, cast

import httpx2

SCHEMAS = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "schemas"
BASE_URL = "https://developers.cloudflare.com/workers-ai/models/clairic"
NAMES = ("schema-input.json", "schema-output.json")

Kind = Literal["added", "removed", "changed", "values_added", "values_removed"]


@dataclass(frozen=True)
class Change:
    """One difference between two JSON documents, located by its key path.

    Attributes:
        kind: Kind
            What changed: a key added, removed or changed, or list values added or removed.
        path: tuple[str, ...]
            The keys leading to the change, from the document's root.
        old: Any
            The value before, for removals and changes.
        new: Any
            The value after, for additions and changes.
    """

    kind: Kind
    path: tuple[str, ...]
    old: Any = None
    new: Any = None


def diff(old: Any, new: Any, path: tuple[str, ...] = ()) -> list[Change]:
    """Return the differences between two JSON values, as precise as their structure allows.

    Objects are compared key by key. Lists of plain values (enums, `required`, `type` unions)
    are compared as sets, so a new enum member shows up as one added value. Lists of objects
    of the same length are compared item by item.

    Args:
        old: Any
            The vendored JSON value.
        new: Any
            The published JSON value.
        path: tuple[str, ...]
            The keys leading to both values, from the document's root.

    Usage:
    >>> diff({"enum": ["a"]}, {"enum": ["a", "b"]})
    [Change(kind='values_added', path=('enum',), old=None, new=['b'])]
    """

    if isinstance(old, dict) and isinstance(new, dict):
        old_obj, new_obj = cast("dict[str, Any]", old), cast("dict[str, Any]", new)
        changes: list[Change] = []
        for key in sorted(old_obj.keys() | new_obj.keys()):
            if key not in new_obj:
                changes.append(Change("removed", (*path, key), old=old_obj[key]))
            elif key not in old_obj:
                changes.append(Change("added", (*path, key), new=new_obj[key]))
            else:
                changes.extend(diff(old_obj[key], new_obj[key], (*path, key)))
        return changes
    if isinstance(old, list) and isinstance(new, list):
        old_list, new_list = cast("list[Any]", old), cast("list[Any]", new)
        if all(_is_scalar(v) for v in (*old_list, *new_list)):
            removed = [v for v in old_list if v not in new_list]
            added = [v for v in new_list if v not in old_list]
            changes = []
            if removed:
                changes.append(Change("values_removed", path, old=removed))
            if added:
                changes.append(Change("values_added", path, new=added))
            if not changes and old_list != new_list:
                changes.append(Change("changed", path, old=old_list, new=new_list))
            return changes
        if len(old_list) == len(new_list):
            changes = []
            pairs = zip(old_list, new_list, strict=True)
            for position, (old_item, new_item) in enumerate(pairs):
                item_path = (*path, str(position))
                changes.extend(diff(old_item, new_item, item_path))
            return changes
        change = Change("changed", path, old=old_list, new=new_list)
        return [change]
    if _is_same(cast("object", old), cast("object", new)):
        return []
    change = Change("changed", path, old=old, new=new)
    return [change]


def _is_same(old: object, new: object) -> bool:
    """Return whether two JSON scalars are equal and of the same type.

    `True == 1` in Python, but a schema that swaps one for the other has changed.
    """

    is_same_type = type(old) is type(new)
    is_same = is_same_type and old == new
    return is_same


def _is_scalar(value: Any) -> bool:
    """Return whether a JSON value is a scalar: null, a string, a number or a boolean."""

    is_scalar = value is None or isinstance(value, (str, int, float, bool))
    return is_scalar


@dataclass
class _Path:
    """A JSON Schema key path, rewritten as the property path a reader expects.

    Attributes:
        text: str
            The readable path, such as `answers.*.span.type`.
        names_property: bool
            Whether the last segment is a property name, not a schema keyword.
        keyword: str
            The last segment when it is a schema keyword.
    """

    text: str = ""
    names_property: bool = False
    keyword: str = ""


def _make_readable(path: tuple[str, ...]) -> _Path:
    """Turn a JSON Schema key path into the property path a reader expects.

    `properties.answers.additionalProperties.properties.span.type` becomes `answers.*.span.type`:
    `properties` introduces a property name, `additionalProperties` is any key (`*`), `items` is
    a list item (`[]`) and a number is a position in a list.

    Usage:
    >>> path = ("properties", "answers", "additionalProperties", "properties", "span", "type")
    >>> _make_readable(path).text
    'answers.*.span.type'
    """

    out = _Path()
    i = 0
    while i < len(path):
        segment = path[i]
        if segment == "properties" and i + 1 < len(path):
            out.text += f".{path[i + 1]}" if out.text else path[i + 1]
            out.names_property, out.keyword = True, ""
            i += 2
            continue
        if segment == "additionalProperties":
            token = ".*" if out.text else "*"
        elif segment == "items":
            token = "[]"
        elif segment.isdigit():
            token = f"[{segment}]"
        else:
            token = f".{segment}" if out.text else segment
        out.text += token
        out.names_property, out.keyword = False, segment
        i += 1
    if not out.text:
        out.text = "(root)"
    return out


def _format_value(value: Any, limit: int = 100) -> str:
    """Return a JSON value as inline Markdown code, cut to `limit` characters.

    Usage:
    >>> _format_value({"type": "text"})
    '`{"type": "text"}`'
    >>> _format_value("abcdefghij", limit=5)
    '`"abc…`'
    """

    text = json.dumps(value, ensure_ascii=False)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    code = f"`{text}`"
    return code


def _format_values(values: list[Any]) -> str:
    """Return JSON values as a comma-separated list of inline Markdown code."""

    codes: list[str] = []
    for value in values:
        codes.append(_format_value(value))
    joined = ", ".join(codes)
    return joined


def _describe_new_property(schema: Any) -> str:
    """Return the description of a new property's schema, or the schema itself."""

    if isinstance(schema, dict):
        description = cast("dict[str, Any]", schema).get("description")
        if isinstance(description, str):
            return description
    code = _format_value(schema)
    return code


@dataclass
class _Sections:
    """The lines of a report section, grouped from the most to the least disruptive.

    Attributes:
        removed: list[str]
            Properties and values removed.
        changed: list[str]
            Values changed.
        added: list[str]
            Properties and values added.
        descriptions: list[str]
            Descriptions added, removed or changed.
    """

    removed: list[str] = field(default_factory=list[str])
    changed: list[str] = field(default_factory=list[str])
    added: list[str] = field(default_factory=list[str])
    descriptions: list[str] = field(default_factory=list[str])


def summarize(name: str, changes: list[Change]) -> str:
    """Render the changes of one schema file as a Markdown section, most disruptive first.

    Usage:
    >>> change = Change("values_added", ("properties", "fields", "enum"), new=["x"])
    >>> print(summarize("schema-input.json", [change]), end="")
    ### `schema-input.json`: 1 change
    <BLANKLINE>
    **Added**
    <BLANKLINE>
    - `fields.enum`: new values `"x"`
    """

    sections = _Sections()
    for change in changes:
        where = _make_readable(change.path)
        path = f"`{where.text}`"
        if where.keyword == "additionalProperties" and _is_scalar(change.new or change.old):
            owner = f"`{_make_readable(change.path[:-1]).text}`"
            rule = {True: "extra keys allowed", False: "extra keys rejected"}.get(change.new)
            sections.changed.append(f"- {owner}: {rule or 'extra-keys rule removed'}")
        elif where.keyword == "description":
            owner = f"`{_make_readable(change.path[:-1]).text}`"
            if change.kind == "added":
                sections.descriptions.append(f"- {owner} (new): {change.new}")
            elif change.kind == "removed":
                sections.descriptions.append(f"- {owner} (removed): was {change.old}")
            else:
                sections.descriptions.append(
                    f"- {owner}:\n  - was: {change.old}\n  - now: {change.new}"
                )
        elif change.kind == "added" and where.names_property:
            sections.added.append(f"- {path}: {_describe_new_property(change.new)}")
        elif change.kind == "added":
            sections.added.append(f"- {path}: {_format_value(change.new)}")
        elif change.kind == "values_added":
            sections.added.append(f"- {path}: new values {_format_values(change.new)}")
        elif change.kind == "removed":
            what = "property removed" if where.names_property else "was"
            sections.removed.append(f"- {path}: {what} {_format_value(change.old)}")
        elif change.kind == "values_removed":
            sections.removed.append(f"- {path}: values removed {_format_values(change.old)}")
        else:
            sections.changed.append(
                f"- {path}: {_format_value(change.old)} → {_format_value(change.new)}"
            )

    lines = [f"### `{name}`: {len(changes)} change{'s' if len(changes) != 1 else ''}"]
    for title, items in (
        ("Removed", sections.removed),
        ("Changed", sections.changed),
        ("Added", sections.added),
        ("Descriptions", sections.descriptions),
    ):
        if items:
            lines += ["", f"**{title}**", "", *items]
    section = "\n".join(lines) + "\n"
    return section


def render_report(sections: list[str]) -> str:
    """Render the full Markdown report from the per-file sections."""

    if not sections:
        return "## Clairic schema drift\n\nThe published schemas match the vendored copies.\n"
    lines = [
        "## Clairic schema drift",
        "",
        f"Cloudflare's published schemas ({BASE_URL}/) differ from the copies in "
        "`tests/fixtures/schemas/`. Paths read like the request and response: "
        "`*` is any field name, `[]` a list item.",
        "",
        *sections,
    ]
    report = "\n".join(lines)
    return report


def _normalize(text: str) -> str:
    """Return JSON text indented and with sorted keys, so that diffs show real changes only."""

    value = json.loads(text)
    normalized = json.dumps(value, indent=2, sort_keys=True) + "\n"
    return normalized


def main(argv: list[str]) -> int:
    """Compare the published schemas with the vendored copies; return 1 when they differ."""

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--update", action="store_true", help="overwrite the vendored copies")
    parser.add_argument("--report", type=Path, help="also write the summary as Markdown here")
    args = parser.parse_args(argv)

    sections: list[str] = []
    line_diffs: list[str] = []
    for name in NAMES:
        response = httpx2.get(f"{BASE_URL}/{name}", timeout=30)
        response.raise_for_status()
        published = _normalize(response.text)
        vendored_path = SCHEMAS / name
        vendored = _normalize(vendored_path.read_text())
        if published == vendored:
            continue
        changes = diff(json.loads(vendored), json.loads(published))
        sections.append(summarize(name, changes))
        line_diffs += difflib.unified_diff(
            vendored.splitlines(keepends=True),
            published.splitlines(keepends=True),
            fromfile=f"vendored/{name}",
            tofile=f"published/{name}",
        )
        if args.update:
            vendored_path.write_text(published)

    summary = render_report(sections)
    print(summary)
    if line_diffs:
        print("## Full diff\n")
        sys.stdout.writelines(line_diffs)
    if args.report:
        args.report.write_text(summary)
    drifted = bool(sections) and not args.update
    exit_code = 1 if drifted else 0
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
