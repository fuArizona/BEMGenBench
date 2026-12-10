# Agent Skills for EnergyPlus

Five general-purpose Agent Skills for building energy modeling with EnergyPlus. They contain no BEMGenBench case, reference IDF or scoring rule, so they can be used for any EnergyPlus work and can also be given to a user-side AI that is evaluated on the benchmark (`tools/run_claude_code.py`).

| Skill | Purpose |
|---|---|
| `energyplus-idf` | create and edit IDF files (schedule and HVAC example indexes, a text-format checker `scripts/validate_idf.py`) |
| `energyplus-sim` | run one EnergyPlus simulation and parse `eplusout.err` (`scripts/run_sim.py`) |
| `energyplus-schema` | look up classes and fields in `Energy+.schema.epJSON` |
| `energyplus-rag` | search an index of the EnergyPlus documentation (the database is not included) |
| `energyplus-idf-examples` | read real objects and wiring from the installation's own `ExampleFiles/*.idf` (search, get, trace) |

## Install

Copy the five folders to `~/.claude/skills/` (or a project's `.claude/skills/`). Then set `schema_path` in `energyplus-schema/config.json`, `examples_dir` in `energyplus-idf-examples/config.json` and `db_path` in `energyplus-rag/config.json`. Python 3 is needed; `energyplus-rag` also needs `chromadb` and a database built from the EnergyPlus documentation.

The folders follow the Agent Skills format (one folder per skill with a `SKILL.md`), which GitHub Copilot also reads (`.github/skills/` or `.claude/skills/` of a project, `~/.copilot/skills/`). They were written for and tested with Claude Code only; the Claude Code fields in `SKILL.md` (`allowed-tools`, `argument-hint`, `/skill-name` calls, `$ARGUMENTS`) may be ignored by another platform.

`energyplus-idf` uses `energyplus-idf-examples` for real example objects and `energyplus-schema` for field definitions; `energyplus-sim` runs the model that `energyplus-idf` wrote.
