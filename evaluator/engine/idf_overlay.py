"""idf_overlay.py - the STRUCTURE of the reference put under the documented values.

  overlay(documented_text, reference_text)  -> (text, report)

documented_only.idf holds only what the documents give. The comparison of the engine also needs the structure that the documents do not give but every IDF has: the zones, the surfaces and their
vertices, the constructions (which material is which layer), the run period, the schedule type limits ... They pair the objects of the candidate with those of the reference (a material by the layer it
is in, a zone by its surfaces), give the floor area, the wall area and the volume that turn a power per m2 into a total and back, and are what the equivalence of two writings of a construction reads.

The overlay is documented_only.idf with two things added from reference.idf:
  1. every object that documented_only.idf does not have (same class and same name; a class without names: the class), as it is, with its comments;
  2. in an object that documented_only.idf has, every field that is BLANK there takes the value and the comment of the reference (a surface that has its name and its documented construction but no vertices
     in documented_only.idf gets its vertices; a schedule that has its documented values but a blank where the reference holds a derived value gets that value).
The objects stand in the ORDER OF THE REFERENCE (an object that documented_only.idf has keeps the place that it has in the reference): the pairing of objects with the same content, two constant schedules with
the value 1 for example, depends on the order, and the base must pair like the reference (the change of 2026-12-02: before, the added objects came last).
The comments of the fields added say "Not in the documents" (or say nothing), so they are `nodoc` or `undet`: they are in no numerator and no denominator. A field that documented_only.idf has is never
changed. The documented values judged are therefore exactly those of documented_only.idf, and the score of the reference against the overlay is 100 % (checked on the 22 cases, tests/test_overlay.py).

The report says what was added (objects by class, fields filled) and whether a field that was filled has a comment that marks it as documentary (it should have none: that would be a documented value that is
missing from documented_only.idf).
"""
import re

import idf_flatten

_NAMELESS = {"version", "building", "globalgeometryrules", "runperiod", "simulationcontrol", "timestep", "site:location", "sizing:parameters", "shadowcalculation", "surfaceconvectionalgorithm:inside",
             "surfaceconvectionalgorithm:outside", "heatbalancealgorithm", "zoneairheatbalancealgorithm", "convergencelimits", "output:table:summaryreports", "outputcontrol:table:style"}


def split_objects(text):
    """[(class, name or "", raw text)] of an IDF text; the raw text keeps the comments of the lines of the object. Comment lines between objects are dropped."""
    out, cur = [], []
    for line in text.splitlines():
        code = line.split("!", 1)[0]
        if not cur and not code.strip():
            continue
        cur.append(line)
        if ";" in code:
            raw = "\n".join(cur)
            codes = " ".join(l.split("!", 1)[0] for l in cur)
            parts = [p.strip() for p in codes.split(";")[0].split(",")]
            out.append((parts[0], parts[1] if len(parts) > 1 else "", raw))
            cur = []
    return out


def _key(cls, name, nameless_classes=_NAMELESS):
    c = cls.lower()
    return (c, "") if (c in nameless_classes or not name) else (c, name.strip().lower())


def _write(cls, ccom, values, comments):
    """The text of one object, one field per line, in the layout of tools/make_documented_only_idf.py."""
    n = len(values)
    lines = ["  %s," % cls if n else "  %s;" % cls]
    if ccom and not ccom.startswith("-"):
        lines[0] += "   ! " + ccom
    for i, v in enumerate(values):
        sep = ";" if i == n - 1 else ","
        cm = comments[i] if i < len(comments) else ""
        lines.append(("    %-30s!%s%s" % (v + sep, "" if cm.startswith("-") else " ", cm)) if cm else "    %s" % (v + sep))
    return "\n".join(lines)


def _parsed(text):
    """{key: (class, values, comments, class comment)} of the objects of a text (the first one of a key)."""
    out = {}
    for cls, values, comments, ccom in idf_flatten.parse_idf_comments(text):
        out.setdefault(_key(cls, values[0] if values else ""), (cls, values, comments, ccom))
    return out


def overlay(documented_text, reference_text):
    """Put the structure of the reference under documented_only.idf: add every object of `reference_text` that `documented_text` lacks, and give a blank field of an object that both have the value and comment of the reference. Returns (text, report) with the counts of added objects and filled fields."""
    doc = split_objects(documented_text)
    ref = split_objects(reference_text)
    pdoc, pref = _parsed(documented_text), _parsed(reference_text)
    have = {_key(c, n) for c, n, _ in doc}
    have_classes = {c.lower() for c, _, _ in doc}
    pieces, filled_fields, filled_objects, doc_marked = [], 0, 0, []
    for c, n, raw in doc:
        k = _key(c, n)
        d, r = pdoc.get(k), pref.get(k)
        if d is None or r is None:
            pieces.append(raw)
            continue
        dcls, dvals, dcoms, dccom = d
        rcls, rvals, rcoms, rccom = r
        vals, coms, nfill = [], [], 0
        for i in range(max(len(dvals), len(rvals))):
            dv = dvals[i] if i < len(dvals) else ""
            if dv != "":
                vals.append(dv)
                coms.append(dcoms[i] if i < len(dcoms) else "")
            else:
                rv = rvals[i] if i < len(rvals) else ""
                vals.append(rv)
                coms.append(rcoms[i] if i < len(rcoms) else "")
                if rv != "":
                    nfill += 1
                    if re.search(r"\bSource:", rcoms[i] if i < len(rcoms) else ""):
                        doc_marked.append((rcls, rvals[0] if rvals else "", i + 1))
        if nfill:
            filled_fields += nfill
            filled_objects += 1
            pieces.append(_write(dcls, dccom, vals, coms))
        else:
            pieces.append(raw)
    added = []
    for c, n, raw in ref:
        k = _key(c, n)
        if k in have:
            continue
        if k[1] == "" and c.lower() in have_classes:
            continue          # a class without names that documented_only.idf has (its own, with its own fields)
        added.append((c, n, raw))
        have.add(k)
    by_class = {}
    for c, _, _ in added:
        by_class[c] = by_class.get(c, 0) + 1
    # the objects in the ORDER OF THE REFERENCE: the pairing of objects that have the same content (two constant schedules with the value 1) depends on the order, and the overlay must pair like the reference
    first = {}
    for idx, (c, n, raw) in enumerate(doc):
        first.setdefault(_key(c, n), idx)
    used, ordered = set(), []
    added_by_key = {_key(c, n): raw for c, n, raw in added}
    for c, n, raw in ref:
        k = _key(c, n)
        if k in first and first[k] not in used:
            ordered.append(pieces[first[k]])
            used.add(first[k])
        elif k in added_by_key:
            ordered.append(added_by_key.pop(k))
    for idx, piece in enumerate(pieces):
        if idx not in used:
            ordered.append(piece)                    # an object that only documented_only.idf has, and a repeated key
    for raw in added_by_key.values():
        ordered.append(raw)                          # an added object that the loop above did not reach
    text = "\n\n".join(ordered) + "\n\n! ---- structure of the reference added (nodoc): %d objects, %d fields of %d objects; all objects in the order of the reference ----\n" % (len(added), filled_fields, filled_objects)
    return text, dict(added=len(added), by_class=by_class, filled_fields=filled_fields, filled_objects=filled_objects, filled_with_source_comment=doc_marked,
                      with_source_comment=[(c, n) for c, n, raw in added if re.search(r"!.*\bSource:", raw)])
