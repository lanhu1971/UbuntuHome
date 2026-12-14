# Markdown file index

[日本語](markdown-files.md) · English

| File | Current purpose |
| --- | --- |
| [README.en.md](../README.en.md) | Overview, setup and usage |
| [AGENTS.en.md](../AGENTS.en.md) | Development instructions for Codex |
| [CLAUDE.en.md](../CLAUDE.en.md) | Development instructions for Claude Code |
| [SKILL.en.md](../SKILL.en.md) | SCM investigation, implementation and verification |
| [ROADMAP.en.md](../ROADMAP.en.md) | Development stages and progress |
| [CHANGELOG.en.md](../CHANGELOG.en.md) | Changes by release |
| [docs/design.en.md](design.en.md) | Design, mathematical models and test specifications |
| [docs/development-log.en.md](development-log.en.md) | Development and verification history |
| [docs/facility-location-guide.en.md](facility-location-guide.en.md) | Running facility location models |
| [data/google-maps-sample/README.en.md](../data/google-maps-sample/README.en.md) | Google Maps sample guide |
| [docs/markdown-files.en.md](markdown-files.en.md) | This index and the proposed reorganization |

## Proposed reorganization of AI instructions

**Proposal only.** The current instructions and approval requirements remain in effect.

AGENTS.md, CLAUDE.md and SKILL.md repeat rules for database access, API charges, credentials, Git, development stages and bilingual documentation. CLAUDE.md and SKILL.md have identical sections on staged development.

The approval rules differ. AGENTS.md preauthorizes routine commits and pushes to `develop`. CLAUDE.md and SKILL.md require prior approval. Before consolidating the rules, decide whether the same authorization should apply to Claude Code.

| Proposed location | Responsibility |
| --- | --- |
| `docs/development-rules.md` (new) | Shared Git and approval rules, database and API safeguards, credentials, development stages, testing, bilingual updates and releases |
| AGENTS.md and CLAUDE.md | Link to the shared rules and SKILL.md. Keep tool-specific instructions in each file. |
| SKILL.md | PostgreSQL and PostGIS checks, Google Routes matrices, units, OR-Tools models for CVRP, VRPTW and facility location, and verification procedures |
