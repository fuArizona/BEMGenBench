#!/usr/bin/env python3
"""Make the schema excerpt of the T1 tiers (open-source LLM track) from the EnergyPlus epJSON schema.

  python tools/t1/make_t1_aid.py                      # schema found through EPLUS_DIR or the energyplus on PATH
  python tools/t1/make_t1_aid.py --schema /path/to/Energy+.schema.epJSON

Reads  tools/t1/classes.txt  (one class name per line, '#' comments) and writes  tools/t1/t1_schema_excerpt.txt :
for every class the fields IN THE ORDER OF THE IDF, with units, required marks, the allowed words and the default.
The excerpt comes from the schema only: it holds no value of any case. The generated file is committed, so a machine that runs a model
(the Ubuntu server) does not need EnergyPlus; tools/run_local_llm_t1.py writes its sha256 into metadata.json.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

HEADER = """EnergyPlus {version} input syntax: classes that are often needed, with their fields in the order of the IDF.
An object is written as   ClassName, field1, field2, ... , lastfield;   (commas between fields, a semicolon after the last one).
Fields are positional: an empty field is written as nothing between two commas. Fields after the last one you need can be left out.
'!' starts a comment. Legend: * = required field; {{unit}}; [a|b|c] = the allowed words; (default) = the value when the field is left empty.
A class that repeats a group of fields at the end is marked 'repeats': write as many groups as needed.
"""

FULL_MEMO = {"Schedule:Compact"}                # an irregular object: its whole note is needed
MAX_WORD = 28                                   # allowed words longer than this are left out of a long list (internal names of rarely used options)


def find_schema(arg):
    """The path of the EnergyPlus schema: the given `arg`, or `Energy+.schema.epJSON` in the folder of `EPLUS_DIR` or of the `energyplus` program on the PATH."""
    if arg:
        return arg
    d = os.environ.get("EPLUS_DIR")
    if not d:
        exe = shutil.which("energyplus")
        d = os.path.dirname(os.path.realpath(exe)) if exe else None
    if d and os.path.isfile(os.path.join(d, "Energy+.schema.epJSON")):
        return os.path.join(d, "Energy+.schema.epJSON")
    sys.exit("Energy+.schema.epJSON not found: give --schema or set EPLUS_DIR")


def words_of(prop):
    """The allowed words of a field: 'enum', or inside anyOf (number-or-word fields such as autosize)."""
    words = list(prop.get("enum") or [])
    for sub in prop.get("anyOf", []):
        words += list(sub.get("enum") or [])
    return [str(w) for w in words if w != ""]


def describe(prop):
    """The short text after a field name: allowed words, unit, default."""
    bits = []
    w = words_of(prop)
    if w:
        if len(w) > 8:
            short = [x for x in w if len(x) <= MAX_WORD]
            w = short + (["..."] if len(short) < len(w) else [])
        bits.append("[" + "|".join(w) + "]")
    if prop.get("units"):
        bits.append("{%s}" % prop["units"])
    if "default" in prop and prop["default"] != "":
        d = prop["default"]
        if isinstance(d, float) and d == int(d):
            d = int(d)
        bits.append("(%s)" % d)
    return " ".join(bits)


def memo_text(name, obj):
    """The memo of class `name` of the schema as one line: the whole memo for the classes in `FULL_MEMO`, otherwise its first sentence."""
    memo = obj.get("memo")
    if not memo:
        return ""
    memo = " ".join((memo if isinstance(memo, str) else " ".join(memo)).split())
    if name in FULL_MEMO:
        return memo
    first = memo.split(". ")[0].rstrip(".") + "."
    return first if len(first) <= 200 else first[:197].rsplit(" ", 1)[0] + " ..."


def class_block(name, obj):
    """The text block of class `name` for the schema excerpt: its memo as a comment, then the class name and each fixed field numbered in order with its name (a star when it is required) and a short description of its type, units, default and limits; an extensible group is listed once with a note that it repeats."""
    legacy = obj["legacy_idd"]
    pat = next(iter(obj["patternProperties"].values()))
    props = pat["properties"]
    req = set(pat.get("required", []))
    info = legacy.get("field_info", {})
    ext = legacy.get("extensibles") or []
    fixed = [k for k in legacy["fields"] if k not in ext]
    lines = []
    m = memo_text(name, obj)
    if m:
        lines.append("! " + m)
    lines.append("%s," % name)
    idx = 0

    def label(key):
        """The field name of a schema key, as the IDD writes it."""
        return info.get(key, {}).get("field_name", key.replace("_", " "))

    for key in fixed:
        idx += 1
        star = "*" if (key in req or key == "name") else ""
        d = describe(props.get(key, {}))
        lines.append("  %d. %s%s%s" % (idx, label(key), star, (" " + d) if d else ""))
    if ext:
        ext_prop = props.get(legacy.get("extension", ""), {})
        item = ext_prop.get("items", {}).get("properties", {}) if isinstance(ext_prop, dict) else {}
        lines.append("  then this group repeats, as many times as needed:")
        for key in ext:
            idx += 1
            d = describe(item.get(key, props.get(key, {})))
            lines.append("  %d. %s%s" % (idx, label(key), (" " + d) if d else ""))
    return "\n".join(lines)


def main():
    """Write the schema excerpt of the T1 tiers (`t1_schema_excerpt.txt`): the blocks of the classes listed in `classes.txt`, from the EnergyPlus schema."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--schema")
    ap.add_argument("--classes", default=os.path.join(HERE, "classes.txt"))
    ap.add_argument("--out", default=os.path.join(HERE, "t1_schema_excerpt.txt"))
    a = ap.parse_args()
    schema = json.load(open(find_schema(a.schema), encoding="utf-8"))
    version = schema.get("epJSON_schema_version", "23.1")
    want = []
    for line in open(a.classes, encoding="utf-8"):
        line = line.split("#")[0].strip()
        if line:
            want.append(line)
    props = schema["properties"]
    missing = [c for c in want if c not in props]
    if missing:
        sys.exit("classes not in the schema: %s" % missing)
    text = "\n\n".join([HEADER.format(version=version).rstrip("\n")] + [class_block(c, props[c]) for c in want]) + "\n"
    open(a.out, "w", encoding="utf-8", newline="\n").write(text)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print("%d classes, %d characters (about %d tokens at 3 characters per token), sha256 %s" % (len(want), len(text), len(text) // 3, sha[:16]))
    print("written", a.out)


if __name__ == "__main__":
    main()
