---
name: energyplus-schema
description: Query the EnergyPlus epJSON schema (Energy+.schema.epJSON) to look up available classes and their field definitions. Use when you need to know valid field names, data types, default values, min/max constraints, enum choices, or required status for any EnergyPlus input object — e.g. "Material", "Zone", "Coil:Cooling:DX:SingleSpeed", "WaterHeater:Mixed". Also use to search for class names when the exact name is uncertain. Trigger for any IDF field schema question, when writing or editing EnergyPlus objects, or when the bem-schema MCP is unavailable. This skill is fully self-contained — no MCP server required.
argument-hint: list | <ClassName> | search <pattern>
allowed-tools: [Bash, Read]
---

# EnergyPlus Schema Query

Look up EnergyPlus class definitions directly from `Energy+.schema.epJSON`.
No MCP server required — a bundled Python script reads the schema file directly.

**Schema source:** EnergyPlus v23.1 installation (`Energy+.schema.epJSON`), 840 classes.

## Usage

```
/energyplus-schema list
/energyplus-schema Material
/energyplus-schema Coil:Cooling:DX:SingleSpeed
/energyplus-schema search coil:cooling
/energyplus-schema WaterHeater:Mixed
```

Arguments (from `$ARGUMENTS`):
- `list` — list all 840 class names
- `<ClassName>` — get full field details for that class
- `search <pattern>` — search class names by substring (case-insensitive)

---

## Step 0 — Read configuration

Read `config.json` in this skill's own folder (next to this `SKILL.md`) to extract:
- `python` — Python executable
- `script` — path to `schema_query.py` (relative paths are relative to the skill folder)
- `schema_path` — path to `Energy+.schema.epJSON` of the EnergyPlus installation (edit it once after installing the skill)

---

## Step 1 — Determine mode

Parse `$ARGUMENTS`:

| Input pattern | Mode | Action |
|---|---|---|
| empty or `"list"` | **list** | Run `list` subcommand |
| starts with `"search "` | **search** | Run `search` subcommand with the rest as pattern |
| anything else | **get** | Run `get` subcommand with full argument as class name |

---

## Step 2 — Run the query

### Mode: list

```bash
"<python>" "<script>" list --schema "<schema_path>"
```

Output JSON has `total_classes` (int) and `classes` (sorted array of strings).
**Do not print all 840 names** — instead report the count and offer to filter:
> "The schema contains 840 classes. Use `/energyplus-schema search <pattern>` to find a specific one, or ask me to look up a class by name."

### Mode: search

```bash
"<python>" "<script>" search --schema "<schema_path>" --pattern "<search_term>"
```

Output JSON has `match_count` and `matches` (array). Present all matches as a list.

### Mode: get

```bash
"<python>" "<script>" get --schema "<schema_path>" --class "<ClassName>"
```

Output JSON has `class_name`, `total_fields`, `required` (array), and `fields` (array of objects).
For a field whose `type` is `"array"` (e.g. `BuildingSurface:Detailed`'s `vertices`,
`Foundation:Kiva`'s `blocks`), that field object also carries `item_fields` (the nested object's
own field list, same shape as top-level fields) and `item_required` (which of those nested fields
are required) — **do not report an array field as just "type: array" and stop**; that hides the
entire inner structure a modeler needs to actually populate it. (About 114 of the schema's 840 classes have at least one array-typed field with inner fields.)

If `{"error": "..."}` is returned:
- If error mentions "not found", run **search** mode with the class name as the pattern to suggest alternatives
- Otherwise report the error to the user

---

## Step 3 — Format and present results

### For `get` results — render as a Markdown table

```markdown
## Class: <class_name>
**Total fields:** N  |  **Required fields:** field1, field2, ...

| Field | Type | Req | Default | Constraints | Description |
|-------|------|-----|---------|-------------|-------------|
| roughness | string | ✅ | — | Enum: [VeryRough, Rough, ...] | Surface roughness |
| thickness | number | ✅ | — | > 0 | Thickness {m} |
| conductivity | number | ✅ | — | > 0 | Thermal conductivity {W/m-K} |
```

**Column rendering rules:**
- `Req`: ✅ if `required == true`, ❌ otherwise
- `Default`: show value or `—` if null
- `Constraints`: combine `minimum`/`maximum`/`exclusiveMinimum`/`exclusiveMaximum` and `enum` values
- `Description`: `note` field, truncated to ~80 chars if long
- Render `enum` choices on separate lines if there are more than 5 values

**Array-typed fields (`item_fields` present):** immediately after that field's row, render a small
indented sub-table for its `item_fields` — same 6 columns, with `item_required` in place of
`required` — so the reader sees what belongs *inside* each array entry, not just that the field is
an array:

```markdown
| vertices | array | ❌ | — | — | (see item fields below) |

  *Each entry in `vertices`:*
  | Field | Type | Req | Default | Constraints | Description |
  |-------|------|-----|---------|-------------|-------------|
  | vertex_x_coordinate | number | ✅ | — | — | {m} |
  | vertex_y_coordinate | number | ✅ | — | — | {m} |
  | vertex_z_coordinate | number | ✅ | — | — | {m} |
```

### For `search` results

Present as a numbered list of matching class names. If `match_count == 0`, say so and suggest checking the spelling.

---

## Step 4 — Offer follow-up actions

After a `get` response, suggest:
- "To use this class in your IDF, invoke `/energyplus-idf` with the field details above."
- "For behavioral documentation (what each field *does*), invoke `/energyplus-rag <class_name> field behavior`."

After a `list` or `search` response, offer:
- "To get field details for any listed class, invoke `/energyplus-schema <ClassName>`."

---

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Schema file not found` | Wrong `schema_path` in config.json | Update `config.json` with the correct path to `Energy+.schema.epJSON` |
| `Class '...' not found` | Misspelled or wrong version | Run search mode; class names are case-sensitive colons included |
| `Failed to parse schema file` | Corrupt or truncated JSON | Re-install EnergyPlus or copy schema from the installation media |
| Script not found | Wrong `script` path in config.json | Update `config.json` |

---

## Notes

- **No third-party packages required** — `schema_query.py` uses only Python standard library (`json`, `argparse`, `os`, `sys`)
- **Schema version**: EnergyPlus v23.1 (`Energy+.schema.epJSON`, 840 classes)
- **Case-insensitive lookup**: `get` mode tries exact match first, then case-insensitive fallback
- **Relationship to `/energyplus-idf`**: this skill provides schema (field names + constraints); `/energyplus-idf` uses that schema to write syntactically correct IDF
- **Relationship to `/energyplus-rag`**: this skill answers "what fields exist and what are their constraints"; `/energyplus-rag` answers "what does a field do and how does the algorithm work"
