---
name: energyplus-rag
description: Query the local EnergyPlus documentation RAG knowledge base to answer questions about EnergyPlus algorithms, input objects, HVAC models, heat balance, output variables, IDF syntax, schedules, simulation behavior, error messages, and engineering concepts. Trigger for any EnergyPlus technical question that benefits from documentation-backed answers — including "how does X work", "what does this warning mean", "what are the valid values for field Y", or "explain algorithm Z". The knowledge base contains 484 EnergyPlus documentation files (Engineering Reference, Input-Output Reference, Getting Started, EMS Guide, Plant Application Guide, Output Details, and more).
argument-hint: <your EnergyPlus question or topic>
allowed-tools: [Bash, Read]
---

# EnergyPlus RAG Knowledge Query

Answer EnergyPlus technical questions by querying a local ChromaDB vector database.
This skill is fully self-contained — it uses a bundled Python script and requires no MCP server.

**Knowledge base:** 484 EnergyPlus documentation files (Engineering Reference,
Input-Output Reference, Getting Started Guide, Module Developer Guide, Interface Developer
Guide, Output Details, Plant Application Guide, EMS Application Guide, and more).

## Usage

```
/energyplus-rag what does the CTF heat balance algorithm do?
/energyplus-rag why does ZoneInfiltration:DesignFlowRate show a severe warning?
/energyplus-rag explain the difference between SummerDesignDay and WinterDesignDay
/energyplus-rag what output variables are available for HVAC system energy?
```

Arguments (from `$ARGUMENTS`):
- The full question or topic to search.

---

## Step 0 — Read configuration

Read `config.json` in this skill's own folder (next to this `SKILL.md`) to get:
- `python` — Python executable
- `script` — path to `rag_query.py` (relative paths are relative to the skill folder)
- `db_path` — ChromaDB database directory (build it with the EnergyPlus documentation first; relative paths are relative to the skill folder)
- `collection` — ChromaDB collection name

All Bash commands below use these four values. Do not hardcode paths in the commands.

---

## Step 1 — Parse the query and identify an exact-phrase candidate

Extract the question from `$ARGUMENTS`.

1. **Exact-phrase candidate (for `keyword`, Step 2a):** a field name, class name, or pasted
   `** Warning **`/`** Severe **` text usually already contains a short, distinctive phrase that,
   if it appears in the docs at all, appears close to verbatim — e.g. the field name `"Sky
   Clearness"`, the class name `"ZoneInfiltration:DesignFlowRate"`, or a chunk of the warning text
   itself. Write this down before searching.
2. **Rephrased query (for `query`, Step 2b):** distill the question into a focused noun-phrase for
   vector search recall, same as before:
   - "why is my zone too hot in summer?" → `"zone overheating solar heat gain SHGC"`
   - "what does ** Warning ** No reporting found for zone" → paste the exact warning text verbatim

Not every question has a usable exact-phrase candidate (e.g. "how does the CTF algorithm work?"
doesn't) — skip Step 2a and go straight to Step 2b (`query`) for those.

---

## Step 2 — Run the search

**Three complementary modes.** A check found that `query`'s vector search can bury
a short, decisive sentence inside a large chunk dominated by unrelated content — ranked outside any
reasonable `--n`, even though the sentence is indexed verbatim. `keyword` sidesteps that failure
mode entirely by not ranking at all; it's exact-substring string matching over every indexed
chunk's raw text, so it finds a phrase regardless of chunk size or embedding similarity. `compound`
is for the specific case `keyword` alone still handles badly: a single term
generic enough to return dozens of matches, where a second, related term can narrow it down — see
Step 2c for what this does and does not fix. Use `keyword` first (cheap, precise when it hits),
`query` as the semantic complement (broader recall, handles paraphrase), and `compound` when
`keyword` alone returns too many matches to read through and a second term is available.

### Step 2a — `keyword` (exact-substring match; run first when Step 1 found a phrase candidate)

```bash
"<python>" "<script>" keyword \
  --db "<db_path>" \
  --collection "<collection>" \
  --pattern "<exact-phrase candidate>"
```

(`--max-matches` defaults to 40, because a common-but-not-extremely-
common term like a day-type name can legitimately hit 28–37 chunks, and the old default of 15
silently truncate the useful one away before it was ever seen. Pass `--max-matches` explicitly
only to override this, e.g. a lower value for a quick check or a higher one for a term already
known to be very common.)

Output:
```json
{
  "pattern": "Sky Clearness",
  "match_count": 12,
  "matches": [
    {"source": "group-location-climate-weather-file-access.tex", "chunk_index": 7,
     "occurrences_in_chunk": 1, "snippet": "...Traditionally, one uses 0.0 clearness for Winter Design Days..."}
  ],
  "truncated": false
}
```

Case-insensitive substring match, no ranking — every hit is a real occurrence of the phrase.
`snippet` is ~300 chars centered on the first occurrence; read enough of them to judge which
match(es) actually answer the question (a common field name can legitimately hit a couple dozen
unrelated files — `match_count` alone is not "found the answer", it's "found the phrase"). If
`match_count` is 0, the exact phrase you tried isn't indexed verbatim — try a shorter or
differently-worded substring once before concluding that, then fall through to `query`. If
`match_count` is very large (50+) even at the raised default, the term is too generic to be useful
as a first try (e.g. a common class name like `"Schedule:Compact"`) — don't just keep raising
`--max-matches` for these; try `compound` (Step 2c) with a second, related term first, or fall back
to `query` or a more specific phrase.

### Step 2b — `query` (semantic vector search; always run for broad/conceptual questions, or as a
fallback when `keyword` found nothing usable)

```bash
"<python>" "<script>" query \
  --db "<db_path>" \
  --collection "<collection>" \
  --query "<rephrased query>" \
  --n 8
```

**For broad conceptual questions** use `--n 8`.
**For narrow lookups** use `--n 20`.

*(`--n 20` alone does not reliably fix the underlying problem: the decisive chunk can still rank outside `n=20`, or not be found even at `n=100`. `keyword` (Step 2a) is the actual fix when an exact phrase is available; the larger `n` is kept as a small, zero-cost improvement for cases `keyword` does not apply to.)*

The script prints a JSON object:
```json
{
  "results_found": 5,
  "context_chunks": [
    {
      "content": "...",
      "source": "conduction-through-the-walls.tex",
      "source_full": ".../conduction-through-the-walls.tex",
      "relevance_score": 0.612
    }
  ]
}
```

### Step 2c — `compound` (proximity-ranked multi-term AND search; use when `keyword` alone returns
too many matches and a second, related term is available)

```bash
"<python>" "<script>" compound \
  --db "<db_path>" \
  --collection "<collection>" \
  --pattern "<first term>" \
  --pattern "<second term>" \
  --window 300
```

Requires every listed `--pattern` to appear in a chunk (same case-insensitive substring matching
as `keyword`), then ranks matching chunks by **proximity** — the character span between the
nearest occurrence of each pattern — tightest span first, not by simple co-occurrence-anywhere-in-
the-chunk. `--window` (default 300, roughly one to two sentences) caps how far apart the patterns
can be and still count as a match at all; lower it for a stricter "same sentence" search, raise it
for a looser "same paragraph" one. Pass 2 or more `--pattern` flags (repeat the flag, don't
comma-separate).

Output:
```json
{
  "patterns": ["Supplemental Heating Coil", "compressor"],
  "window": 300,
  "match_count": 22,
  "matches": [
    {"source": "air-system-compound-component-groups.tex", "chunk_index": 11, "span_chars": 84,
     "snippet": "...remaining heating load is passed to the supplemental heating coil. If the unitary system model determines that the outdoor air temperature is below the mini..."}
  ],
  "truncated": false
}
```

**What this fixes:** a single generic `keyword` term can return
dozens of matches with no way to tell which are on-topic (e.g. `"Supplemental Heating Coil"` alone
returns 103 matches — sizing, scheduling, scheduling-unrelated mentions all mixed together). Adding
a second, conceptually-related term (e.g. `"compressor"`) and ranking by proximity narrows this to
22 matches with the single most relevant passage at rank 1 and the next several ranks all genuinely
on-topic — because two terms actually discussed together in one sentence sit far closer together
than two terms that merely both appear somewhere in a multi-paragraph chunk. This is a real
precision gain over reading through the full `keyword` list unordered.

**What this does NOT fix:** two terms that EnergyPlus's documentation writes adjacently almost everywhere, such as the enum pair `SummerDesignDay` + `WinterDesignDay`. Proximity ranking cannot tell the relevant chunk from irrelevant enum-list mentions; the decisive chunk ranks in the middle of the pack. Such a case is solved only by a `keyword` phrase taken from the sentence you are looking for. Use `compound` for pairs of terms that are conceptually related but not a fixed enum/keyword
pair habitually written next to each other throughout the corpus; it will not help when the two
terms themselves are the thing that's overly common.

If either script prints `{"error": "..."}`, diagnose before proceeding (see Troubleshooting).

---

## Step 3 — Assess result quality

**`keyword` results:** every match is a real, exact occurrence — there's no relevance score to
triage. Read the snippets; if one or more clearly answers the question, use it directly (Step 4)
and skip straight past the `query` relevance table below. If none of the matches are actually
on-point (a generic field name hit a lot of unrelated files), try `compound` with a second term
before falling back to `query`.

**`compound` results:** ranked by `span_chars`, tightest first — start reading from rank 1. A
small span (well under `--window`) on a chunk that also reads as topically on-point is a strong
signal; a chunk present only because its two patterns happen to sit in an unrelated enum/list
context can still show a small span (see the exception described in Step 2c), so still read the
snippet rather than trusting rank alone. If every match's snippet is off-topic despite a tight
span, the two chosen terms are themselves habitually co-located in the corpus (like an enum pair)
— pick a different second term, or fall back to `query`.

**`query` results:** for each chunk in `context_chunks`, note its `relevance_score` (0–1, higher =
more similar):

| Score | Interpretation |
|-------|----------------|
| ≥ 0.6 | High relevance — use directly |
| 0.4–0.59 | Moderate — use with care |
| 0.3–0.39 | Low — mention uncertainty |
| < 0.3 | Likely off-topic — re-run with alternate phrasing |

If all scores are below 0.3, re-run Step 2b with a different phrasing (e.g., switch from an
error message to the object name, or vice versa).

**For a narrow lookup specifically:** a "moderate" (0.4–0.59) top score does not guarantee the
chunk that actually states the fact needed was retrieved — it can mean every returned chunk is
merely topically adjacent. If none of the chunks directly answers the specific field/value/
behavior asked about, don't stop at "moderate, use with care" — first check whether Step 2a
(`keyword`) was actually tried with a good phrase candidate (it's the more reliable fix for this
exact situation); only re-run `query` with a larger `--n` or different phrasing after that. Flag
the gap per Step 4 only once both have been tried.

---

## Step 4 — Synthesize and answer

Using the retrieved chunks as primary context:

1. **Answer the question directly** — lead with the answer, not the search metadata.
2. **Cite each key claim** with the source filename. For a `query` chunk include the relevance
   score: `(Source: conduction-through-the-walls.tex, relevance: 0.61)`. For a `keyword` match
   there's no score — cite it as `(Source: <filename>, exact match)` instead. For a `compound`
   match, cite as `(Source: <filename>, exact match, terms N chars apart)` using `span_chars`.
3. **Quote relevant passages** when exact wording matters.
4. **Flag gaps** — if chunks do not fully answer the question, say so explicitly.
   Do not fill gaps with guesses.

### Answer format

```
## [Concise answer headline]

[Direct answer in 1–3 sentences]

### Details

[Expanded explanation with inline citations]

### Relevant passage(s)

> [Quoted text]
> (Source: <filename>, relevance: <score>)

### Related topics
[Optional: 2–3 follow-up /energyplus-rag calls]
```

---

## Step 5 — Optional: list what is indexed

If the user asks what documentation is available, or results seem unexpectedly empty:

```bash
"<python>" "<script>" list \
  --db "<db_path>" \
  --collection "<collection>"
```

The script prints:
```json
{
  "total_documents": 484,
  "total_chunks": 5451,
  "documents": [
    {"file": "EngineeringReference.tex", "path": "...", "chunks": 120},
    ...
  ]
}
```

---

## Troubleshooting

| Error message | Cause | Fix |
|---|---|---|
| `chromadb is not installed` | Missing package | Run `pip install chromadb` in the project environment |
| `Database path not found` | Wrong `db_path` in config.json | Update `config.json` with the correct path |
| `Failed to open collection` | Collection name mismatch or corrupt DB | Check collection name in config.json; re-index if needed |
| Script not found | Wrong `script` path in config.json | Update `config.json` with the correct absolute path |

---

## Search tips (apply internally)

- **Object/field questions and error messages have an exact-phrase candidate — try `keyword` first
  (Step 2a):** a field name (`"Sky Clearness"`), a class name (`"WaterHeater:Mixed"`), or a
  substring pasted straight from a `** Warning **`/`** Severe **` message. Cheap, exact, and — per
  catches real cases `query` misses regardless of `--n`.
- **`keyword` returned too many matches to read through and there's a second, related term —
  try `compound` (Step 2c):** e.g. an object name that appears everywhere plus a specific behavior
  word (`"Supplemental Heating Coil"` + `"compressor"`). Does not help when the two terms are
  themselves a fixed pair the corpus habitually writes next to each other (see Step 2c's documented
  exception) — in that case a more specific single phrase (`keyword`) still works better.
- **Object questions**: include the full EnergyPlus class name, e.g. `"WaterHeater:Mixed tank volume field"`
- **Error messages**: paste the exact `** Warning **` or `** Severe **` text verbatim
- **Algorithm questions**: use EnergyPlus doc terms, e.g. `"Conduction Transfer Function CTF heat balance"` — these are open-ended/conceptual, so go straight to `query` (Step 2b); there's usually no single exact phrase worth trying `keyword` on
- **Output variables**: use the exact name, e.g. `"Zone Mean Air Temperature output variable"`
- **HVAC questions**: name the specific component, e.g. `"Coil:Cooling:DX:SingleSpeed rated COP"`

---

## Scope and limitations

- **Covers**: EnergyPlus v23.1 documentation indexed at project setup (484 files, 5,451 chunks)
- **`keyword`'s own limitation**: exact-substring only — no stemming, no synonyms, no fuzzy match.
  `"ZoneInfiltration:DesignFlowRate"` won't match a chunk that only ever writes the class name with
  different capitalization variants beyond simple case-folding, or a paraphrase. `match_count: 0`
  means "this exact string isn't indexed," not "this isn't documented" — always worth one retry
  with a shorter/differently-worded substring before falling through to `query`.
- **`compound`'s own limitation**: inherits `keyword`'s exact-substring matching for each pattern,
  plus proximity ranking is only as good as the terms chosen — it cannot distinguish "genuinely
  discussed together" from "habitually written next to each other for an unrelated reason" (a
  fixed enum/keyword pair). Tested on `SummerDesignDay` + `WinterDesignDay`: does not surface the decisive chunk above the noise,
  because that pair is itself an enum habitually listed adjacently throughout the corpus. Works
  well when the second term is a genuinely distinct concept (a behavior word, an error condition),
  not another name from the same enum/class-name family as the first.
- **Does not cover**: IDD schema field syntax (use `/energyplus-schema` for field-level lookups, or `/energyplus-idf` when writing/editing objects), live simulation output (use `/energyplus-analyze`), IDF editing (use `/energyplus-idf`)
- **Building the database**: the database (ChromaDB, collection `local_knowledge_base`) is built from the EnergyPlus documentation (Engineering Reference, Input Output Reference and others) with a chunking and indexing script that is not part of this folder; set `db_path` in `config.json` to the built database
- **Index freshness**: database reflects what was indexed at setup time
