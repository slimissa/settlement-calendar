"""Read the testable rules out of schema.json, and name the rule an error broke.

A rule is one constraint at one place in the schema, such as one enum, one required field or
one field that a conditional refuses (written {"not": {}}, so that the error names the
field). Places are named after following every $ref, so a shared definition counts once
however many fields use it. A conditional is a rule of its own, broken by any error raised
inside its "then".
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import jsonschema

KEYWORDS = (
    "enum", "const", "pattern", "format", "minimum", "maximum", "minItems", "maxItems",
    "uniqueItems", "not",
)
Rule = tuple[str, ...]


def pointer(path: list[str]) -> str:
    return "/" + "/".join(path)


def follow(schema: dict[str, Any], node: Any, path: list[str]) -> tuple[Any, list[str]]:
    """Follow a $ref to the definition it names."""
    while isinstance(node, dict) and "$ref" in node:
        path = node["$ref"].removeprefix("#/").split("/")
        node = schema
        for key in path:
            node = node[key]
    return node, path


def validator(schema: dict[str, Any], entry: str) -> jsonschema.Draft7Validator:
    """A validator for one entry point: calendar or registry."""
    return jsonschema.Draft7Validator(
        {
            "$schema": schema["$schema"],
            "$ref": f"#/definitions/{entry}",
            "definitions": schema["definitions"],
        },
        format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER,
    )


def rules(schema: dict[str, Any]) -> set[Rule]:
    """Every rule reachable from the registry, which holds the calendar definition."""
    found: set[Rule] = set()
    seen: set[str] = set()

    def visit(node: Any, path: list[str]) -> None:
        node, path = follow(schema, node, path)
        here = pointer(path)
        if here in seen:
            return
        seen.add(here)
        found.update(("required", here, field) for field in node.get("required", []))
        found.update((key, here) for key in KEYWORDS if key in node)
        if node.get("additionalProperties") is False:
            found.add(("additionalProperties", here))
        if "type" in node and "then" in path:
            found.add(("type", here))
        for name, child in node.get("properties", {}).items():
            visit(child, [*path, "properties", name])
        if "items" in node:
            visit(node["items"], [*path, "items"])
        for index, child in enumerate(node.get("allOf", [])):
            visit(child, [*path, "allOf", str(index)])
        if "if" in node:
            found.add(("conditional", here))
            visit(node["then"], [*path, "then"])

    visit({"$ref": "#/definitions/registry"}, [])
    return found


def rules_broken_by(
    schema: dict[str, Any], entry: str, error: jsonschema.ValidationError
) -> Iterator[Rule]:
    """The rule an error reports, and any conditional it sits inside."""
    node: Any = {"$ref": f"#/definitions/{entry}"}
    path: list[str] = []
    # The library leaves $ref out of its paths, so follow references before each step.
    for step in [s for s in error.absolute_schema_path if s != "$ref"][:-1]:
        node, path = follow(schema, node, path)
        if step == "if":
            continue
        if step == "then":
            yield ("conditional", pointer(path))
        node = node[step]
        path = [*path, str(step)]
    node, path = follow(schema, node, path)
    if error.validator == "required":
        for field in error.validator_value:
            if f"'{field}'" in error.message:
                yield ("required", pointer(path), field)
    else:
        yield (str(error.validator), pointer(path))
