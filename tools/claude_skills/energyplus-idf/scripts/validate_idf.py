#!/usr/bin/env python3
"""
validate_idf.py -- plain-text IDF syntax checker for /energyplus-idf.
No MCP server, no third-party packages, no Energy+.schema.epJSON lookup.

Scope (deliberately limited): this checks the raw
TEXT FORMAT of an IDF file -- the same items already listed in this skill's
own "Validation Checklist" section that don't require per-class field
knowledge. It does NOT check field types, required-ness, enum values, or
min/max constraints against the schema; EnergyPlus's own input processor
and a simulation run catch those. Use /energyplus-schema for field
definitions instead.

What this DOES catch, deterministically:
  - Version object not first (or file has no objects at all)
  - An object left unterminated at EOF (missing final ';')
  - A `unique-object` class (per this skill's own IDD Object Reference
    section) appearing more than once
  - Two objects of the same (non-excluded) class sharing the same declared
    name
  - BuildingSurface:Detailed present without GlobalGeometryRules
  - A source line over 500 characters (IDD limit)
  - A field value over 100 characters (IDD alpha-field limit)
  - A "<...> Name" field (by its own "!- Field Name" comment, EXCLUDING any
    label containing "Node" -- node names are shared string literals across
    objects, not declared objects, and are deliberately not checked here)
    whose value does not match any declared object name in the file

Honest limitations:
  - Duplicate/name-reference checks use one heuristic per object: its first
    field is treated as "the name". This is correct for the large majority
    of EnergyPlus classes but not universal (see _NO_NAME_FIRST_FIELD below
    for the known exceptions this script excludes). Not schema-verified.
  - Reference checking only fires for a field that was ALONE on its source
    line (so its trailing "!- Field Name" comment unambiguously labels it).
    A field packed onto a line with others (e.g. Schedule:Compact's
    "Until: 17:00,1.00," -- two IDD fields on one physical line) is not
    reference-checked, since a single trailing comment can't be reliably
    attributed to more than one of them.
  - A referenced name is accepted if it matches ANY declared object name in
    the file, regardless of that object's class -- it does not verify the
    reference points to the *right kind* of object (e.g. a "Zone Name" field
    pointing at an existing Material by coincidence of name would pass).
    That class-correctness check needs the schema and is out of scope here.

Output: a single JSON object printed to stdout. Exit 0 if no errors (warnings
never fail the run), exit 1 if any error was found, exit 2 for a missing
input file.
"""
import argparse
import json
import os
import sys

# Classes marked `unique-object` in this skill's own SKILL.md Object
# Reference section -- at most one instance is valid anywhere in the file,
# regardless of what its own fields contain.
_UNIQUE_OBJECT_CLASSES = {
    "version", "simulationcontrol", "building", "timestep",
    "globalgeometryrules", "site:location", "outputcontrol:table:style",
    "output:table:summaryreports", "output:diagnostics",
}

# Classes whose first field is not a "Name" identifying one instance (so
# duplicate-name and reference-target checks must not treat it as one).
_NO_NAME_FIRST_FIELD = {
    "version", "simulationcontrol", "timestep", "globalgeometryrules",
    "output:variable", "output:meter", "output:variabledictionary",
    "outputcontrol:table:style", "output:table:summaryreports",
    "output:diagnostics",
}

_REFERENCE_SKIP_VALUES = {"", "autosize", "autocalculate", "yes", "no", "*"}

# Classes whose "...Name" fields are external-list / enumerated keywords, not
# references to another object declared in this file (e.g. Output:Variable's
# "Variable Name" is a system-generated RDD entry; Output:Table:SummaryReports'
# "Report N Name" is one of a fixed set of report keywords) -- reference
# checking is skipped entirely for these classes to avoid guaranteed false
# positives.
_NO_REFERENCE_CHECK_CLASSES = {
    "output:variable", "output:meter", "output:table:summaryreports",
}

_MAX_LINE_LENGTH = 500
_MAX_FIELD_LENGTH = 100


def _strip_comment(line):
    """Return (code_part, label) -- label is the trailing '!- ...' comment
    text (dash and surrounding whitespace stripped), or '' if none/plain '!'
    comment."""
    idx = line.find("!")
    if idx == -1:
        return line, ""
    code = line[:idx]
    comment = line[idx + 1:].strip()
    if comment.startswith("-"):
        comment = comment[1:].strip()
    return code, comment


def parse_idf(text):
    """Line-oriented IDF tokenizer. Unlike a naive one-field-per-line parser,
    this accumulates each object's code text across lines and splits the
    WHOLE thing on commas once its terminating ';' is found -- so a line
    carrying more than one field (e.g. Schedule:Compact's packed
    "Until: HH:MM,value," lines, or a `format: singleLine` object like
    Output:Variable written entirely on one line) still yields the correct
    individual field values, not one run-on string per line.

    Returns (objects, dangling, line_lengths) where each object is:
      {class_name, fields: [{value, label, packed}], line_start, line_end}
    `packed` is True if this field shared its source line with another field
    (comment attribution to a single field is unreliable in that case).
    dangling is the leftover buffer if the file ends mid-object (missing ';').
    """
    objects = []
    line_lengths = []
    buffer = ""
    buffer_labels = []  # (label, packed) parallel to comma-split of buffer, best-effort
    obj_start_line = None

    lines = text.splitlines()
    for lineno, raw_line in enumerate(lines, start=1):
        line_lengths.append((lineno, len(raw_line)))
        code, label = _strip_comment(raw_line)
        if not code.strip():
            continue
        if obj_start_line is None:
            obj_start_line = lineno

        # How many NEW field-separating commas/terminator does this line add?
        # We track (line_code, label) pairs and resolve labels after the
        # object is fully accumulated, based on how many fields this single
        # line's code contributed.
        buffer += code
        buffer_labels.append((code, label))

        if ";" in code:
            end_idx = buffer.index(";")
            obj_text = buffer[:end_idx]
            remainder = buffer[end_idx + 1:]
            raw_tokens = [t.strip() for t in obj_text.split(",")]
            class_name = raw_tokens[0]
            value_tokens = raw_tokens[1:]

            fields = _attribute_labels(value_tokens, buffer_labels)

            objects.append({
                "class_name": class_name,
                "fields": fields,
                "line_start": obj_start_line,
                "line_end": lineno,
            })

            buffer = remainder
            buffer_labels = [(remainder, "")] if remainder.strip() else []
            obj_start_line = lineno if remainder.strip() else None

    dangling = buffer.strip()
    return objects, dangling, line_lengths


def _attribute_labels(value_tokens, buffer_labels):
    """Best-effort: figure out how many of value_tokens came from each
    source line, so a line contributing exactly one field can have that
    field's comment attributed to it. Lines contributing >1 field get
    `packed=True` on all of those fields (label not attributed)."""
    # Count how many commas each line's code contributed, in order.
    per_line_counts = []
    for code, _label in buffer_labels:
        per_line_counts.append(code.count(","))

    # The very first comma in the whole object is always the separator
    # between the class name and field 1, not a field/field boundary -- it
    # always falls within the first line's count (whether the object is
    # written one-field-per-line or entirely on one `singleLine`-format
    # line). Discount it so field counting lines up with `value_tokens`,
    # which already has the class name sliced off.
    if per_line_counts:
        per_line_counts[0] -= 1

    fields = []
    token_idx = 0
    last_index = len(buffer_labels) - 1
    for i, ((code, label), comma_count) in enumerate(zip(buffer_labels, per_line_counts)):
        # A line with N commas in its code contributes N fields to the
        # overall split (the class-name line's first comma doesn't count as
        # a field boundary for `fields`, but by the time we're here the
        # class name has already been sliced off via raw_tokens[0], so we
        # approximate by just walking comma_count tokens per line, then
        # assign any final remainder (last line, no trailing comma before
        # the ';') as one more field). Compared by INDEX, not string identity
        # -- short/blank code strings (e.g. a lone "," for a blank optional
        # field) are common enough that identity comparison risked matching
        # the wrong line and corrupting every subsequent field's label.
        n = comma_count
        if i == last_index:
            n += 1  # the field before ';' has no trailing comma of its own
        for _ in range(n):
            if token_idx >= len(value_tokens):
                break
            packed = n > 1
            fields.append({
                "value": value_tokens[token_idx],
                "label": label if not packed else "",
                "packed": packed,
            })
            token_idx += 1
    # Any leftover tokens (shouldn't normally happen) get appended unlabeled.
    while token_idx < len(value_tokens):
        fields.append({"value": value_tokens[token_idx], "label": "", "packed": True})
        token_idx += 1
    return fields


def validate(text, idf_path):
    errors = []
    warnings = []

    objects, dangling, line_lengths = parse_idf(text)

    # 1. Version must be first object.
    if not objects:
        errors.append({
            "check": "no_objects_found",
            "message": "No complete IDF objects were parsed from this file.",
            "line": 1,
        })
    elif objects[0]["class_name"].strip().lower() != "version":
        errors.append({
            "check": "version_not_first",
            "message": f"First object is '{objects[0]['class_name'].strip()}', "
                       f"not 'Version'. Version must be the first non-comment object.",
            "line": objects[0]["line_start"],
        })

    # 2. Unterminated trailing object.
    if dangling:
        errors.append({
            "check": "unterminated_object",
            "message": "File ends with an unterminated object (missing final "
                       f"';'). Leftover text: {dangling[:120]!r}",
            "line": len(text.splitlines()),
        })

    # 3. Duplicate unique-object classes.
    class_occurrences = {}
    for obj in objects:
        key = obj["class_name"].strip().lower()
        class_occurrences.setdefault(key, []).append(obj)
    for key, occs in class_occurrences.items():
        if key in _UNIQUE_OBJECT_CLASSES and len(occs) > 1:
            lines = ", ".join(str(o["line_start"]) for o in occs)
            errors.append({
                "check": "duplicate_unique_object",
                "message": f"'{occs[0]['class_name'].strip()}' is a unique-object "
                           f"class but appears {len(occs)} times (lines {lines}).",
                "line": occs[1]["line_start"],
            })

    # 4. Duplicate named object within a class.
    name_seen = {}
    for obj in objects:
        key = obj["class_name"].strip().lower()
        if key in _NO_NAME_FIRST_FIELD or not obj["fields"]:
            continue
        name = obj["fields"][0]["value"].strip().lower()
        if not name:
            continue
        dupe_key = (key, name)
        if dupe_key in name_seen:
            warnings.append({
                "check": "duplicate_named_object",
                "message": f"'{obj['class_name'].strip()}' object named "
                           f"'{obj['fields'][0]['value'].strip()}' also appears "
                           f"at line {name_seen[dupe_key]} -- likely a duplicate "
                           f"(heuristic: first field treated as the name).",
                "line": obj["line_start"],
            })
        else:
            name_seen[dupe_key] = obj["line_start"]

    # 5. GlobalGeometryRules required if BuildingSurface:Detailed exists.
    has_surfaces = "buildingsurface:detailed" in class_occurrences
    has_ggr = "globalgeometryrules" in class_occurrences
    if has_surfaces and not has_ggr:
        errors.append({
            "check": "missing_global_geometry_rules",
            "message": "BuildingSurface:Detailed objects exist but no "
                       "GlobalGeometryRules object was found.",
            "line": class_occurrences["buildingsurface:detailed"][0]["line_start"],
        })

    # 6. Line length.
    for lineno, length in line_lengths:
        if length > _MAX_LINE_LENGTH:
            warnings.append({
                "check": "line_too_long",
                "message": f"Line is {length} characters (IDD limit "
                           f"{_MAX_LINE_LENGTH}).",
                "line": lineno,
            })

    # 7. Field value length.
    for obj in objects:
        for field in obj["fields"]:
            if len(field["value"]) > _MAX_FIELD_LENGTH:
                warnings.append({
                    "check": "field_too_long",
                    "message": f"Field value in '{obj['class_name'].strip()}' is "
                               f"{len(field['value'])} characters (IDD alpha-field "
                               f"limit {_MAX_FIELD_LENGTH}): "
                               f"{field['value'][:60]!r}...",
                    "line": obj["line_start"],
                })

    # 8. Dangling references: "<...> Name" fields (excluding "Name" alone
    #    and anything with "node" in the label) whose value isn't a known
    #    declared object name anywhere in the file.
    declared_names = set()
    for obj in objects:
        key = obj["class_name"].strip().lower()
        if key in _NO_NAME_FIRST_FIELD or not obj["fields"]:
            continue
        n = obj["fields"][0]["value"].strip().lower()
        if n:
            declared_names.add(n)

    for obj in objects:
        if obj["class_name"].strip().lower() in _NO_REFERENCE_CHECK_CLASSES:
            continue
        for field in obj["fields"]:
            label = field["label"].strip().lower()
            if field["packed"] or not label:
                continue
            if not label.endswith("name") or label == "name":
                continue
            if "node" in label:
                continue
            value = field["value"].strip()
            if value.lower() in _REFERENCE_SKIP_VALUES:
                continue
            if value.lower() not in declared_names:
                warnings.append({
                    "check": "dangling_reference",
                    "message": f"'{obj['class_name'].strip()}' field "
                               f"'{field['label']}' = '{value}' does not match any "
                               f"declared object name in this file.",
                    "line": obj["line_start"],
                })

    return {
        "idf_path": idf_path,
        "object_count": len(objects),
        "errors": errors,
        "warnings": warnings,
        "valid": len(errors) == 0,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Plain-text IDF syntax checker (no schema lookup) -- "
                     "see this file's module docstring for exact scope."
    )
    parser.add_argument("idf_path")
    args = parser.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    if not os.path.isfile(args.idf_path):
        print(json.dumps({"error": f"File not found: {args.idf_path}"}))
        sys.exit(2)

    with open(args.idf_path, encoding="utf-8", errors="replace") as f:
        text = f.read()

    result = validate(text, args.idf_path)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()
