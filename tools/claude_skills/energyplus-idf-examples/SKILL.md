---
name: energyplus-idf-examples
description: Query EnergyPlus's own shipped ExampleFiles/*.idf to get real, tested object values and multi-object wiring — e.g. DX coil performance curve coefficients, or how AirLoopHVAC:UnitarySystem/UnitaryHeatPump, its coils, fan, and shared node names connect into a working system. Use instead of a hand-maintained reference file whenever /energyplus-idf needs a concrete worked example rather than just field grammar. Trigger for "what does a real example of X look like", "how do these objects wire together", "what curve coefficients does EnergyPlus itself use for Y", or when a hand-copied reference file's values are suspected stale/wrong.
argument-hint: search <pattern> [--sort size] | get <ClassName> [object_name] [--file NAME] | trace <ClassName> [object_name] --file NAME
allowed-tools: [Bash, Read]
---

# EnergyPlus ExampleFiles Query

Look up real, EnergyPlus-shipped, tested objects and multi-object systems directly
from the installation's own `ExampleFiles/*.idf` (about 720 files in v23.1). No MCP server
required — a bundled Python script reads the files directly.

**Why this exists:** a hand-maintained reference file of HVAC field lists and values drifts from the installed EnergyPlus version, and a stale or mis-copied value (for example DX coil coefficients taken from an unrelated example) gives silently wrong results. This skill removes the maintenance burden for the two things a static reference file
gets wrong over time — concrete values and object wiring — by reading them fresh
from EnergyPlus's own installation every time instead.

**Division of labor with the other two EnergyPlus reference skills:**
- `/energyplus-schema` → "what fields exist for this class, and what are their
  constraints" (grammar, from `Energy+.schema.epJSON`)
- `/energyplus-rag` → "what does this field/algorithm do" (behavior, from the
  documentation)
- `/energyplus-idf-examples` (this skill) → "what does a real, working instance of
  this look like — concrete values, and how it wires to other objects" (from
  `ExampleFiles/*.idf`)

None of the three replaces the others; `/energyplus-idf` should draw on whichever
is relevant while authoring or fixing an IDF.

## Usage

```
/energyplus-idf-examples search HPACCoolCapFT
/energyplus-idf-examples get Curve:Cubic HPACHeatCapFT --file HeatPumpAuto.idf
/energyplus-idf-examples get Coil:Heating:DX:SingleSpeed
/energyplus-idf-examples trace AirLoopHVAC:UnitaryHeatPump:AirToAir --file HeatPumpAuto.idf
```

---

## Step 0 — Read configuration

Read `config.json` in this skill's own folder (next to this `SKILL.md`) to extract:
- `python` — Python executable
- `script` — path to `examples_query.py` (relative paths are relative to the skill folder)
- `examples_dir` — path to the installation's `ExampleFiles/` directory

---

## Step 1 — Determine mode from `$ARGUMENTS`

| Input pattern | Mode | Action |
|---|---|---|
| `search <pattern>` | **search** | Substring search across all example files |
| `get <ClassName> [object_name] [--file NAME]` | **get** | Extract matching object block(s) |
| `trace <ClassName> [object_name] --file NAME` | **trace** | Reconstruct the wired system from an anchor object |

If the mode word is missing or ambiguous, ask the user which of the three they mean
rather than guessing — `get` vs `trace` produce very different-shaped answers.

---

## Step 2 — Run the query

### Mode: search

Use this first when you don't yet know which example file(s) contain what you need
(a class name, a curve name, an object name you saw in a warning message, etc.).

```bash
"<python>" "<script>" search --dir "<examples_dir>" --pattern "<text>" [--limit N] \
    [--sort occurrences|size|description]
```

Output JSON: `{"pattern", "files_scanned", "match_count", "sorted_by", "matches": [{"file", "occurrences", "size_kb", "description", "highlights"}], "truncated", "note"}`.
`description` / `highlights` are lifted from the file's own header comment (`Basic file
description:` / `Highlights:`), each truncated to 300 characters, and are `null` when the
file has none. `size_kb` is the file size in KB. Present as a table (file, occurrences,
size, description), sorted as returned. If `truncated`, mention that more files matched than
shown and suggest a more specific pattern or `--limit`. Relay `note`.

`--sort` (default `occurrences`, unchanged: most hits first):
- `size` — smallest file first. `size_kb` is a rough proxy for scale: in the shipped v23.1
  examples the residential houses are ~30-120 KB, while the ASHRAE 90.1 / reference
  commercial buildings are ~150 KB to several MB (median ~660 KB). Use it to bring
  single-building examples to the top. A small file can still mention the pattern only in
  passing, so check `occurrences` before trusting it.
- `description` — files that have a header description first, then by occurrences.

**Read `null` correctly.** The header is missing mostly on the *large* files (in the
v23.1 files: 96% of files under 100 KB have one, 94% at 100-300 KB, but only
29% at 300 KB-1 MB and 43% above 1 MB), and occurrence-count ranking puts large files first —
e.g. for `Coil:Heating:Electric`, none of the top 10 hits had a description, while 41 of the
47 hits ranked 31-77 did. So a `null` near the top of the list usually means "big
commercial-prototype file", not "unusable"; it also means the small single-building examples
you may want are often further down. Look past the first few rows, or re-run with
`--sort size` (for `Coil:Heating:Electric` all of the 10 smallest hits have a description,
versus none of the top 10 in the default order).

### Mode: get

Use this to pull one or more full object blocks verbatim — the concrete field
values (e.g. curve coefficients) plus each field's `!- Field Name` label.

```bash
"<python>" "<script>" get --dir "<examples_dir>" --class "<ClassName>" \
    [--name "<ObjectName>"] [--file "<basename.idf>"] \
    [--max-files N] [--limit N]
```

- Omit `--file` to auto-shortlist candidate files across the whole directory (bounded
  by `--max-files`, default 20, and `--limit` total matches, default 10) — good for
  "show me a few real examples of this class."
- Pass `--file` (from a prior `search` result) once you know exactly which file to
  pull from — faster and unambiguous.
- Pass `--name` to get one specific named object (e.g. a specific curve name) instead
  of the first several matches.

Output JSON: `{"class_name", "object_name_filter", "files_with_matches", "match_count", "matches": [{"file", "object_name", "raw_text", "fields"}], "truncated_note"}`.

If `match_count == 0`, the response's `note` suggests checking the class name via
`/energyplus-schema` or re-checking spelling — relay that suggestion.

### Mode: trace

Use this for "how do these objects wire together" — reconstructs the full connected
system (coils, fans, nodes, branches, curves, etc.) starting from one anchor object,
**within a single named example file** (wiring only makes sense inside one file's own
object graph — always pass `--file`, found via a prior `search`).

```bash
"<python>" "<script>" trace --dir "<examples_dir>" --file "<basename.idf>" \
    --class "<ClassName>" [--name "<ObjectName>"] \
    [--max-objects N] [--max-fanout N]
```

- Omit `--name` to trace from the first object of that class in the file.
- `--max-objects` (default 40) caps how large the reconstructed system can grow.
- `--max-fanout` (default 6) is the "too common to be a meaningful link" cutoff —
  raise it only if a genuinely relevant object is being excluded because it shares a
  value with many others (rare); lowering it trims noise further at the risk of also
  cutting a real link.

Output JSON: `{"file", "anchor_class", "anchor_name", "object_count", "objects": [...], "edges": [{"from", "to", "via_value"}], "truncated", "note"}`.

**Always relay the `note` field to the user verbatim or in your own words** — it
states the honest limitation below every time, not just once in this doc.

---

## Step 2b — Choosing among candidate files (when more than one file plausibly fits)

`search` ranks files only by how often the pattern appears, which mostly tracks file
size and verbosity, not how well an example fits your task. Before committing to a file:

1. **Read its description.** 613 of the 720 shipped files open with
   a `! Basic file description:` block, and 583 also have `! Highlights:` — a short
   plain-language summary written by the EnergyPlus team (building type and size, number
   of zones, what the file demonstrates). `search` now returns both next to each hit
   (truncated to 300 characters), so read them there first. Only when a hit shows `null`
   or the text is cut off, use the Read tool on the first ~40 lines of that file (path =
   `examples_dir` + the basename). A file with no header at all — common among the large
   files that rank first, see Mode: search — falls back to the class and object checks
   below.
2. **Compare the candidates on what matters for the task**, roughly in this order:
   - **System type** — the anchor class *and* the component classes you actually need
     (coil types, fan class, fuel), not just a matching class name.
   - **Scale** — a single-zone or single-house example fits a house better than a
     multi-zone commercial prototype. `size_kb` in the `search` output is a quick proxy
     (houses ~30-120 KB, commercial prototypes mostly several hundred KB to several MB);
     the description's zone count and floor area are the better evidence.
   - **Extras you do not need** — AirflowNetwork, a dedicated outdoor air system (DOAS),
     plant or condenser loops, or several near-identical units side by side (the last
     also makes `trace` hit its `--max-objects` and fan-out limits). Prefer a file
     without them, or plan explicitly to drop them.
   - **Sizing** — autosized fields versus absolute capacities. Absolute numbers taken
     from a large-building file must be rescaled for a small one (see
     `/energyplus-idf`'s `references/hvac-examples-index.md`, row 5).
   - **Object family** — if two files differ mainly by an older versus a newer object
     family for the same job, prefer the newer one (for example the
     EquationFit water-to-air coil over the older model).
3. **Use an index row when one exists.** `/energyplus-idf`'s
   `references/hvac-examples-index.md` already records a verified file per archetype;
   use it instead of re-deriving the choice, and fall back to this comparison only for
   archetypes it does not list.
4. **Record the choice.** Name the file you picked, and give one line for each closest
   candidate you rejected and why (see `/energyplus-idf`'s "Reporting Changes" →
   "Example provenance").

This is a checklist of what a human modeler would look at by eye, not a scoring rule. If
no candidate is a good fit, say so instead of forcing the closest one.

---

## Step 3 — Format and present results

### For `get` results

Render each matched object as a fenced code block containing its `raw_text` exactly
as returned (already valid, copy-pasteable IDF syntax) — do not reformat or
re-derive it. Precede it with the source file name so the modeler knows provenance
(e.g. "from `HeatPumpAuto.idf`, EnergyPlus v23.1's own shipped example").

### For `trace` results

Present as:
1. A short prose summary of the system (what's in it — N coils, a fan, an OA
   system, etc.)
2. The edge list rendered as a simple wiring table or indented tree (`from → to (via
   <shared value>)`) so the modeler can see the actual node/name chain, mirroring
   what a human would trace by hand through "Node Connection Rules"
3. Full `raw_text` for each object **only on request** (the full set can be large) —
   by default, list the objects present (class + name) and offer to expand any of
   them

### For `search` results

Present as a ranked table (file, occurrence count, description). The ranking is by
occurrence count, not by fit: when several files look plausible, compare their
descriptions (Step 2b) before suggesting `get`/`trace` on one, and remember that the
descriptions are often `null` for the large files that rank first (see Mode: search).

---

## Step 4 — Offer follow-up actions

After `search`: "Use `get`/`trace` with one of these files to pull the actual object(s)."

After `get`: "To validate these field names/order against the installed schema
(they can drift between EnergyPlus versions), cross-check with `/energyplus-schema
<ClassName>`. To use this in your IDF, invoke `/energyplus-idf`."

After `trace`: "This is one real, working example — review the node chain before
reusing it, the same way you would check any reference material. To write it into
your own model, invoke `/energyplus-idf`."

---

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Examples directory not found` | Wrong `examples_dir` in config.json | Update `config.json` with the correct `ExampleFiles/` path |
| `File not found` (get/trace with `--file`) | Wrong basename, or file not in `examples_dir` | Re-run `search` to get the exact basename |
| `No object of class '...' found` (trace) | Class/name doesn't exist in that specific file | Confirm via `get` (whole-directory search) which file(s) actually contain it |
| `match_count: 0` (get) | Misspelled class name, or genuinely absent from all shipped examples | Cross-check spelling via `/energyplus-schema search <pattern>` |

---

## Notes

- **No third-party packages required** — `examples_query.py` uses only Python
  standard library (`json`, `argparse`, `os`, `re`, `sys`, `glob`).
- **Schema/example version**: EnergyPlus v23.1, `ExampleFiles/` (720 `.idf` files,
  ~179 MB) — the same installation `/energyplus-schema` reads its schema from.
- **`trace` is a heuristic, not a verified reference graph.** It links objects by
  exact (case-insensitive) shared field-VALUE string matching — because in IDF, node
  connections are just repeated string literals, not their own objects, so there is
  no schema-level "reference graph" to consult directly. This can occasionally
  over-match a very common value or under-match an indirect reference. The
  `--max-fanout` cutoff and a built-in filter for `Schedule:Compact`'s "For:"/
  "Until:"/"Through:" boilerplate syntax (found and fixed via live testing against
  `HeatPumpAuto.idf` during this skill's own creation — those tokens recur verbatim
  across unrelated schedules in the same file and produced nonsense edges before the
  filter was added) both reduce false positives, but neither guarantees a complete or
  fully correct wiring diagram. Treat `trace` output as a real, working example to
  review and adapt — the same review discipline `/energyplus-idf-examples`' own
  `get` mode output deserves — not as ground truth to copy blindly.
- **`trace` reliably reconstructs the supply-side chain of a system, but not
  necessarily the zone/demand-side half.** Tracing from an air-loop-side anchor (e.g.
  `AirLoopHVAC:Unitary:Furnace:HeatCool`) reliably reaches its coils, fan, curves,
  and air-loop/branch objects, but never reached the zone-side demand objects
  (`ZoneControl:Thermostat`, `Sizing:Zone`, `ZoneHVAC:EquipmentConnections`/
  `EquipmentList`, the air terminal, the ADU, the zone splitter/mixer) at any
  `--max-fanout` setting — they connect to the rest of the system only through the
  zone's own name, a value shared by far too many objects in a typical file to
  survive any fan-out cap that isn't also drowning in noise. Raising the cap high
  enough to reach them defeats the cap's purpose elsewhere in the same trace. If a
  `trace` result seems to stop at the supply side, this is very likely why — read
  the source file directly (`get`, or just search for the zone's name) for the
  zone-side half rather than assuming a higher `--max-fanout` will find it.
- **`--max-fanout` has a floor below which it returns zero edges, not just fewer.**
  If every object in a file shares its node names in simple A-outlet/B-inlet pairs
  (fan-out of exactly 2 per value — the common case), `--max-fanout 1` filters out
  every real connection and returns the anchor object alone. Don't assume `1` is a
  safe "just the anchor's closest neighbors" setting; check the actual fan-out
  distribution in the file (or just try `2` first) rather than assuming a lower
  number is always safer.
- **Relationship to `/energyplus-idf`**: this skill supplies concrete values and real
  wiring topology; `/energyplus-idf` is still the only skill that should actually
  write or edit an IDF file (per the project's "IDF modifications go through
  `/energyplus-idf`" working rule) — this skill only looks things up.
