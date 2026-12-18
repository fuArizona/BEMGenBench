#!/usr/bin/env python3
"""
schema_query.py — self-contained EnergyPlus epJSON schema query tool.
No MCP server or third-party packages required. Uses Python standard library only.

Subcommands
-----------
  list  --schema PATH
        Lists all class names defined in the epJSON schema.
        Outputs JSON: {"total_classes": N, "classes": [...]}

  get   --schema PATH --class NAME
        Returns field details for a specific EnergyPlus class.
        Outputs JSON: {"class_name": ..., "fields": [...], "required": [...]}

  search  --schema PATH --pattern TEXT
        Case-insensitive substring search across all class names.
        Outputs JSON: {"matches": [...]}

Output
------
  Always prints a single JSON object to stdout.
  Errors are reported as {"error": "..."} with exit code 1.

Requirements
------------
  Python standard library only (json, argparse, os, sys).
"""
import argparse
import json
import os
import sys

_schema_cache: dict = {}


def _load_schema(schema_path: str) -> dict:
    if schema_path not in _schema_cache:
        if not os.path.exists(schema_path):
            _exit_error(
                f"Schema file not found: {schema_path}\n"
                "Verify EnergyPlus is installed and 'schema_path' in config.json is correct."
            )
        try:
            with open(schema_path, "r", encoding="utf-8") as f:
                _schema_cache[schema_path] = json.load(f)
        except Exception as exc:
            _exit_error(f"Failed to parse schema file: {exc}")
    return _schema_cache[schema_path]


def _exit_error(msg: str):
    print(json.dumps({"error": msg}))
    sys.exit(1)


def _get_field_type(meta: dict) -> str:
    if "type" in meta:
        return meta["type"]
    if "anyOf" in meta:
        return " | ".join(
            t.get("type", t.get("$ref", "?").split("/")[-1])
            for t in meta["anyOf"]
        )
    if "$ref" in meta:
        return meta["$ref"].split("/")[-1]
    return "unknown"


def cmd_list(args):
    schema = _load_schema(args.schema)
    classes = sorted(schema.get("properties", {}).keys())
    print(json.dumps({
        "schema_path": args.schema,
        "total_classes": len(classes),
        "classes": classes,
    }))


def _extract_field(field_name: str, meta: dict, required_fields: list) -> dict:
    """Build one field-info dict from its epJSON schema metadata. Recurses into
    `items.properties` for array-typed fields so nested object structure (e.g.
    Foundation:Kiva's `blocks`, BuildingSurface:Detailed's `vertices`) is not
    silently discarded."""
    raw_note = meta.get("note", "")
    note = raw_note[0] if isinstance(raw_note, list) else raw_note

    bounds = {}
    for key in ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"):
        if key in meta:
            bounds[key] = meta[key]
    if "enum" in meta:
        bounds["enum"] = meta["enum"]

    field = {
        "name": field_name,
        "type": _get_field_type(meta),
        "required": field_name in required_fields,
        "default": meta.get("default"),
        "bounds": bounds,
        "note": note,
    }

    if meta.get("type") == "array":
        items = meta.get("items")
        if isinstance(items, dict) and isinstance(items.get("properties"), dict):
            item_required = items.get("required", [])
            field["item_required"] = item_required
            field["item_fields"] = [
                _extract_field(item_field_name, item_meta, item_required)
                for item_field_name, item_meta in items["properties"].items()
            ]

    return field


def cmd_get(args):
    schema = _load_schema(args.schema)
    props = schema.get("properties", {})

    # Case-insensitive lookup with exact-match priority
    class_name = args.class_name
    if class_name not in props:
        lower_map = {k.lower(): k for k in props}
        if class_name.lower() in lower_map:
            class_name = lower_map[class_name.lower()]
        else:
            close = [k for k in props if class_name.lower() in k.lower()]
            _exit_error(
                f"Class '{args.class_name}' not found in schema.\n"
                + (f"Did you mean one of: {close[:5]}" if close else
                   "Use 'search' subcommand to find the correct name.")
            )

    class_data = props[class_name]
    pattern_props = class_data.get("patternProperties", {})
    instance_rules = next(iter(pattern_props.values()), {})
    fields_info = instance_rules.get("properties", {})
    required_fields = instance_rules.get("required", [])

    if not fields_info:
        print(json.dumps({
            "class_name": class_name,
            "schema_path": args.schema,
            "note": "No field definitions found (may be abstract or empty object).",
            "fields": [],
            "required": [],
        }))
        return

    fields = [
        _extract_field(field_name, meta, required_fields)
        for field_name, meta in fields_info.items()
    ]

    print(json.dumps({
        "class_name": class_name,
        "schema_path": args.schema,
        "total_fields": len(fields),
        "required": required_fields,
        "fields": fields,
    }, ensure_ascii=False))


def cmd_search(args):
    schema = _load_schema(args.schema)
    pattern = args.pattern.lower()
    matches = sorted(k for k in schema.get("properties", {}) if pattern in k.lower())
    print(json.dumps({
        "pattern": args.pattern,
        "match_count": len(matches),
        "matches": matches,
    }))


def main():
    # Force UTF-8 stdout: field `note` text pulled from the schema (or class/field
    # names) can contain characters outside the default Windows console codepage
    # (cp1252), and cmd_get's json.dumps(..., ensure_ascii=False) writes them as
    # literal UTF-8 -- which crashes print() with UnicodeEncodeError on an
    # unconfigured Windows console. reconfigure() is Python 3.7+; guard it in case
    # stdout has already been replaced with a stream that doesn't support it.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    parser = argparse.ArgumentParser(
        description="EnergyPlus epJSON schema query tool — no MCP required"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # list
    p_list = sub.add_parser("list", help="List all class names")
    p_list.add_argument("--schema", required=True, help="Path to Energy+.schema.epJSON")

    # get
    p_get = sub.add_parser("get", help="Get field details for a class")
    p_get.add_argument("--schema", required=True)
    p_get.add_argument("--class", dest="class_name", required=True,
                       help="EnergyPlus class name (e.g. 'Material')")

    # search
    p_search = sub.add_parser("search", help="Search class names by substring")
    p_search.add_argument("--schema", required=True)
    p_search.add_argument("--pattern", required=True,
                          help="Case-insensitive substring to search for")

    args = parser.parse_args()
    {"list": cmd_list, "get": cmd_get, "search": cmd_search}[args.cmd](args)


if __name__ == "__main__":
    main()
