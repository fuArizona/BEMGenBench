#!/usr/bin/env python3
"""
examples_query.py -- self-contained EnergyPlus ExampleFiles/*.idf query tool.
No MCP server or third-party packages required. Uses Python standard library only.

Purpose
-------
/energyplus-schema answers "what fields exist / are valid for this class" (grammar,
from Energy+.schema.epJSON). This tool answers a different question: "what does a
real, EnergyPlus-shipped, tested object/system actually look like" -- concrete field
values (e.g. DX coil performance curve coefficients) and real multi-object wiring
(e.g. how AirLoopHVAC:UnitarySystem, its two coils, and shared node names connect),
sourced live from the installation's own ExampleFiles/*.idf every time, instead of a
hand-maintained reference file that can silently drift from the installed version.

Subcommands
-----------
  search --dir PATH --pattern TEXT [--limit N] [--sort occurrences|size|description]
        Case-insensitive substring search across all *.idf files under PATH.
        Outputs JSON: {"pattern", "files_scanned", "match_count", "sorted_by",
        "matches": [...]}. Each returned match is {"file", "occurrences", "size_kb",
        "description", "highlights"}; the last two are lifted from the file's own header
        comment (null if absent). Default order is most occurrences first; --sort size
        lists the smallest files first, --sort description puts files that have a header
        description first.

  get   --dir PATH --class NAME [--name OBJNAME] [--file FILENAME]
        [--max-files N] [--limit N]
        Extracts full object block(s) (fields + their "!- Field Name" comments,
        and the verbatim raw text) for a given class, optionally filtered to one
        object name and/or one file.
        Outputs JSON: {"class_name", "object_name_filter", "matches": [...], ...}

  trace --dir PATH --file FILENAME --class NAME [--name OBJNAME]
        [--max-objects N] [--max-fanout N]
        Within one example file, starts from an anchor object and walks any field
        value it shares with another object's field (a heuristic string-match graph,
        since node names are plain repeated strings in IDF, not their own objects)
        to reconstruct the connected system -- coils, fans, nodes, branches, etc.
        Outputs JSON: {"anchor", "objects": [...], "edges": [...], "note": "..."}

Output
------
  Always prints a single JSON object to stdout.
  Errors are reported as {"error": "..."} with exit code 1.

Requirements
------------
  Python standard library only (json, argparse, os, re, sys, glob).

Honest limitation (trace mode)
-------------------------------
`trace` links objects by exact (case-insensitive) field-value string match, not by
schema-verified reference-field metadata (the epJSON schema's "object-list"/
"reference" tags are not consulted here). This can occasionally miss an indirect
reference or -- more commonly -- over-match a very common value (e.g. a shared
availability schedule name referenced by dozens of unrelated objects in the same
file). The `--max-fanout` cap (default 6) treats any value shared by more objects
than that as "too common to be a meaningful link" and does not traverse it, but this
is a pragmatic heuristic, not a guarantee of a correct or complete wiring diagram.
Always sanity-check a traced system's node chain by hand,
rather than trusting it uncritically.
"""
import argparse
import glob
import json
import os
import re
import sys

_STOPWORDS = {
    "", "yes", "no", "none", "autosize", "autocalculate", "average", "detailed",
    "sum", "on", "off", "energy", "power", "always", "flow/schedule",
}
_NUMERIC_RE = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")
# Schedule:Compact/Schedule:Year field values often bundle a "For:"/"Until:"/
# "Through:" statement together with its own numeric value on one physical
# source line (verified live against ExampleFiles/HeatPumpAuto.idf, e.g.
# "Until: 17:00,1.00," is one raw line -- not one field per line as elsewhere
# in the same object). Left un-filtered, identical boilerplate text recurring
# across many unrelated schedules in the same file (e.g. "For: Weekdays
# Weekends Holidays CustomDay1 CustomDay2") creates spurious wiring edges
# between schedules that share no real connection -- exclude by prefix.
_SCHEDULE_SYNTAX_PREFIXES = ("for:", "until:", "through:", "interpolate:")


def _exit_error(msg: str):
    print(json.dumps({"error": msg}))
    sys.exit(1)


def _iter_idf_paths(dir_path: str):
    if not os.path.isdir(dir_path):
        _exit_error(f"Examples directory not found: {dir_path}")
    return sorted(glob.glob(os.path.join(dir_path, "*.idf")))


def _read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def _parse_idf_objects(text: str):
    """Parse IDF text into a list of objects, each:
    {"class_name": str, "fields": [{"value": str, "label": str}], "raw_text": str}
    A simple line-oriented state machine -- one field (or the class-name header)
    per line is the overwhelming convention in EnergyPlus's own shipped files."""
    objects = []
    current = None  # {"class_name", "fields", "raw_lines"}

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith("!"):
            continue  # full-line comment, not part of any object

        bang_idx = raw_line.find("!")
        if bang_idx == -1:
            code_part, comment_part = raw_line, ""
        else:
            code_part, comment_part = raw_line[:bang_idx], raw_line[bang_idx + 1:]

        code_part = code_part.strip()
        if not code_part:
            continue

        if code_part.endswith(";"):
            terminator = ";"
            value = code_part[:-1].strip()
        elif code_part.endswith(","):
            terminator = ","
            value = code_part[:-1].strip()
        else:
            continue  # malformed / continuation line we don't handle -- skip

        label = comment_part.strip().lstrip("-").strip()

        if current is None:
            current = {"class_name": value, "fields": [], "raw_lines": [raw_line]}
        else:
            current["raw_lines"].append(raw_line)
            current["fields"].append({"value": value, "label": label})

        if terminator == ";" and current is not None:
            current["raw_text"] = "\n".join(current["raw_lines"])
            del current["raw_lines"]
            objects.append(current)
            current = None

    return objects


def _object_name(obj: dict) -> str:
    return obj["fields"][0]["value"] if obj["fields"] else ""


# EnergyPlus's own example files open with a plain-language comment block written by the
# EnergyPlus team, e.g.
#     ! Basic file description:  1 story building divided into 3 interior conditioned zones.
#     !                          Roof with no plenum.
#     ! Highlights:              Example of heat pump air conditioner with autosizing
# In the 720 shipped files of v23.1: 613 have "Basic file description:" and
# 583 have "Highlights:", always within the first ~40 lines. `search` ranks only by
# occurrence count, so these are surfaced next to each hit to let a caller compare
# candidates on what each file is *for* before committing to one.
#
# Continuation rule matters: the first attempt (a continuation line must be indented
# >= 6 columns) truncated 53 files and returned an EMPTY description for 41 of them,
# because some files put the text on the line after the label with less indentation.
# The rule below instead stops at a blank comment line, an auto-generated "!-" line, or
# a new "Label:" line.
_HEADER_SCAN_LINES = 200
_HEADER_FIELD_MAX_CHARS = 300
_HEADER_LABELS = {
    "description": re.compile(r"^\s*!\s*Basic file description\s*:\s*(.*)$", re.IGNORECASE),
    "highlights": re.compile(r"^\s*!\s*Highlights\s*:\s*(.*)$", re.IGNORECASE),
}
_HEADER_NEW_LABEL_RE = re.compile(r"^\s{0,4}[A-Za-z][A-Za-z /&()\-]{1,35}:\s")


def _header_field(lines, key):
    label_re = _HEADER_LABELS[key]
    for i, line in enumerate(lines):
        m = label_re.match(line)
        if not m:
            continue
        parts = [m.group(1).strip()]
        for cont in lines[i + 1:]:
            stripped = cont.lstrip()
            if not stripped.startswith("!"):
                break
            body = stripped[1:]
            if not body.strip() or body.startswith("-") or _HEADER_NEW_LABEL_RE.match(body):
                break
            parts.append(body.strip())
        text = re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()
        if key == "description":
            # MultiStory.idf writes "Highlights:" mid-line inside the description paragraph
            text = re.split(r"\s+Highlights\s*:", text, maxsplit=1)[0].strip()
        if len(text) > _HEADER_FIELD_MAX_CHARS:
            text = text[:_HEADER_FIELD_MAX_CHARS].rstrip() + "..."
        return text or None
    return None


def _read_example_header(path: str) -> dict:
    lines = _read_text(path).splitlines()[:_HEADER_SCAN_LINES]
    return {
        "description": _header_field(lines, "description"),
        "highlights": _header_field(lines, "highlights"),
    }


def cmd_search(args):
    paths = _iter_idf_paths(args.dir)
    pattern = args.pattern.lower()
    matches = []
    for path in paths:
        text = _read_text(path)
        count = text.lower().count(pattern)
        if count > 0:
            matches.append({"file": os.path.basename(path), "occurrences": count,
                            "size_kb": round(os.path.getsize(path) / 1024, 1)})

    # Default ordering (occurrence count, descending) is unchanged. It favours large files,
    # which are also the ones most likely to have no header description (header present on 96% of files under 100 KB but only 29-43% above 300 KB; for
    # "Coil:Heating:Electric" none of the top 10 hits had one), so two opt-in orderings exist.
    if args.sort == "size":
        matches.sort(key=lambda m: (m["size_kb"], m["file"]))
    elif args.sort == "description":
        for m in matches:  # needs every hit's header, not just the returned ones
            m.update(_read_example_header(os.path.join(args.dir, m["file"])))
        matches.sort(key=lambda m: (m["description"] is None, -m["occurrences"], m["file"]))
    else:
        matches.sort(key=lambda m: (-m["occurrences"], m["file"]))
    truncated = len(matches) > args.limit
    shown = matches[:args.limit]
    for m in shown:  # only the returned hits -- keeps the extra work and output bounded
        if "description" not in m:
            m.update(_read_example_header(os.path.join(args.dir, m["file"])))
    order_text = {
        "occurrences": "occurrence count (descending)",
        "size": "file size (smallest first)",
        "description": "files with a header description first, then occurrence count",
    }[args.sort]
    print(json.dumps({
        "pattern": args.pattern,
        "examples_dir": args.dir,
        "files_scanned": len(paths),
        "match_count": len(matches),
        "sorted_by": args.sort,
        "matches": shown,
        "truncated": truncated,
        "note": (f"Sorted by {order_text}, not by fit. Occurrence-count order favours large "
                 "files (which usually have no description); `--sort size` lists the smallest "
                 "first, and `size_kb` is a rough proxy for scale (in the shipped v23.1 "
                 "examples, residential houses are ~30-120 KB; the ASHRAE 90.1 / reference "
                 "commercial buildings ~150 KB to several MB, median ~660 KB). A small file "
                 "may still mention the pattern only in passing -- check `occurrences`. "
                 "`description`/`highlights` are the file's own header comment (null if it has "
                 f"none), truncated to {_HEADER_FIELD_MAX_CHARS} characters; they say what the "
                 "file was written to demonstrate, not whether its sizes or components suit "
                 "your model."),
    }, ensure_ascii=False))


def cmd_get(args):
    class_lower = args.class_name.lower()
    name_filter = args.object_name.lower() if args.object_name else None

    if args.file:
        candidate_paths = [os.path.join(args.dir, args.file)]
        if not os.path.isfile(candidate_paths[0]):
            _exit_error(f"File not found: {candidate_paths[0]}")
    else:
        candidate_paths = _iter_idf_paths(args.dir)

    matches = []
    files_parsed = []
    files_checked = 0
    stopped_early = False

    for path in candidate_paths:
        files_checked += 1
        text = _read_text(path)
        if class_lower not in text.lower():
            continue

        objs = _parse_idf_objects(text)
        file_had_match = False
        for obj in objs:
            if obj["class_name"].lower() != class_lower:
                continue
            if name_filter is not None and _object_name(obj).lower() != name_filter:
                continue
            file_had_match = True
            matches.append({
                "file": os.path.basename(path),
                "object_name": _object_name(obj),
                "raw_text": obj["raw_text"],
                "fields": obj["fields"],
            })

        if file_had_match:
            files_parsed.append(os.path.basename(path))

        if len(files_parsed) >= args.max_files or len(matches) >= args.limit:
            stopped_early = files_checked < len(candidate_paths)
            break

    if not matches:
        print(json.dumps({
            "class_name": args.class_name,
            "object_name_filter": args.object_name,
            "examples_dir": args.dir,
            "files_checked": files_checked,
            "match_count": 0,
            "matches": [],
            "note": "No matching objects found. Verify the class name via "
                    "/energyplus-schema, or check spelling/--file.",
        }, ensure_ascii=False))
        return

    print(json.dumps({
        "class_name": args.class_name,
        "object_name_filter": args.object_name,
        "examples_dir": args.dir,
        "files_checked": files_checked,
        "files_with_matches": files_parsed,
        "match_count": len(matches),
        "matches": matches[:args.limit],
        "truncated_note": (
            "Stopped early after hitting --max-files or --limit; more matches may "
            "exist elsewhere. Narrow with --file or --name, or raise --max-files."
            if stopped_early else None
        ),
    }, ensure_ascii=False))


def cmd_trace(args):
    path = os.path.join(args.dir, args.file)
    if not os.path.isfile(path):
        _exit_error(f"File not found: {path}")

    text = _read_text(path)
    objects = _parse_idf_objects(text)

    class_lower = args.class_name.lower()
    name_filter = args.object_name.lower() if args.object_name else None

    anchor_idx = None
    for i, obj in enumerate(objects):
        if obj["class_name"].lower() != class_lower:
            continue
        if name_filter is not None and _object_name(obj).lower() != name_filter:
            continue
        anchor_idx = i
        break

    if anchor_idx is None:
        _exit_error(
            f"No object of class '{args.class_name}'"
            + (f" named '{args.object_name}'" if args.object_name else "")
            + f" found in {args.file}."
        )

    # value -> set of object indices that carry that value in any field
    value_index: dict = {}
    for i, obj in enumerate(objects):
        seen_in_this_obj = set()
        for f in obj["fields"]:
            v = f["value"].strip().lower()
            if not v or v in seen_in_this_obj:
                continue
            seen_in_this_obj.add(v)
            value_index.setdefault(v, set()).add(i)
        # include the class-name-line's own implied "name" (fields[0]) already
        # covered above since it's the first entry in "fields" for named objects

    def _followable(v: str) -> bool:
        vl = v.strip().lower()
        if not vl or vl in _STOPWORDS or _NUMERIC_RE.match(vl):
            return False
        if vl.startswith(_SCHEDULE_SYNTAX_PREFIXES):
            return False
        if len(value_index.get(vl, ())) > args.max_fanout:
            return False
        return True

    visited = {anchor_idx}
    frontier = [anchor_idx]
    edges = []
    while frontier and len(visited) < args.max_objects:
        next_frontier = []
        for oi in frontier:
            obj = objects[oi]
            for f in obj["fields"]:
                v = f["value"]
                if not _followable(v):
                    continue
                for ref_idx in value_index.get(v.strip().lower(), ()):
                    if ref_idx == oi or ref_idx in visited:
                        continue
                    visited.add(ref_idx)
                    next_frontier.append(ref_idx)
                    edges.append({
                        "from": f"{obj['class_name']}[{_object_name(obj)}]",
                        "to": f"{objects[ref_idx]['class_name']}"
                              f"[{_object_name(objects[ref_idx])}]",
                        "via_value": v,
                    })
                    if len(visited) >= args.max_objects:
                        break
                if len(visited) >= args.max_objects:
                    break
            if len(visited) >= args.max_objects:
                break
        frontier = next_frontier

    result_objects = [
        {
            "class_name": objects[i]["class_name"],
            "object_name": _object_name(objects[i]),
            "raw_text": objects[i]["raw_text"],
            "fields": objects[i]["fields"],
        }
        for i in sorted(visited)
    ]

    print(json.dumps({
        "file": args.file,
        "anchor_class": args.class_name,
        "anchor_name": _object_name(objects[anchor_idx]),
        "object_count": len(result_objects),
        "objects": result_objects,
        "edges": edges,
        "truncated": len(visited) >= args.max_objects,
        "note": (
            "Wiring reconstructed by matching shared field VALUES (e.g. node names) "
            "across objects in this one file -- a string-match heuristic, not a "
            "schema-verified reference graph. Values shared by more than "
            f"--max-fanout ({args.max_fanout}) objects were treated as too common "
            "(e.g. a broadly-referenced schedule) and not followed. Review the node "
            "chain before trusting it, as you would any other real example."
        ),
    }, ensure_ascii=False))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    parser = argparse.ArgumentParser(
        description="EnergyPlus ExampleFiles/*.idf query tool -- no MCP required"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_search = sub.add_parser("search", help="Search example files by substring")
    p_search.add_argument("--dir", required=True, help="Path to ExampleFiles/")
    p_search.add_argument("--pattern", required=True)
    p_search.add_argument("--limit", type=int, default=30)
    p_search.add_argument("--sort", choices=("occurrences", "size", "description"),
                          default="occurrences",
                          help="occurrences (default): most hits first; size: smallest file "
                               "first; description: files with a header description first")

    p_get = sub.add_parser("get", help="Extract matching object block(s)")
    p_get.add_argument("--dir", required=True)
    p_get.add_argument("--class", dest="class_name", required=True)
    p_get.add_argument("--name", dest="object_name", default=None)
    p_get.add_argument("--file", default=None,
                        help="Restrict to one file (basename, inside --dir)")
    p_get.add_argument("--max-files", type=int, default=20,
                        help="Max shortlisted files to fully parse")
    p_get.add_argument("--limit", type=int, default=10,
                        help="Max matching objects to return")

    p_trace = sub.add_parser("trace", help="Trace wired system from an anchor object")
    p_trace.add_argument("--dir", required=True)
    p_trace.add_argument("--file", required=True,
                          help="Basename of the example file to trace within")
    p_trace.add_argument("--class", dest="class_name", required=True)
    p_trace.add_argument("--name", dest="object_name", default=None)
    p_trace.add_argument("--max-objects", type=int, default=40)
    p_trace.add_argument("--max-fanout", type=int, default=6)

    args = parser.parse_args()
    {"search": cmd_search, "get": cmd_get, "trace": cmd_trace}[args.cmd](args)


if __name__ == "__main__":
    main()
