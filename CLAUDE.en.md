# Claude Code development instructions

[日本語](CLAUDE.md) · English

- Start with [the README](README.en.md), [the SCM skill](SKILL.en.md), and `git status -sb`. Preserve user changes and existing program behavior during documentation work.
- Inspect databases in read-only mode. Apply DDL or sample seeding only to an approved, disposable test database. The sample SQL truncates data.
- Keep credentials, backups, and production data out of logs, diffs, reports, and commits.
- Validate dependencies, syntax, read-only database access, and synthetic solver inputs. Answer `no` at the billing prompt by default. Obtain approval for live API checks and avoid unscoped test discovery due to `src/test_google_routes.py`.
- Compare docs with code, mark unverified items, and present changes for approval before committing and pushing. Preserve the `v0.1.0` tag and use normal pushes.

## Development stages

Use [the roadmap](ROADMAP.en.md) and [the design and test specification](docs/design.en.md). Verify the code and live schema at each step. Define requirements and design before implementation, then test, evaluate, and update documentation. Explain model variables, objectives, constraints, and whether optimality was proven.

Separate test and production data, use SQL migrations for schema changes, and review external map data terms. Check acceptance criteria and tests before tagging the approved release. Obtain approval for destructive changes, commits, pushes, and moving to the next step.

Update Japanese and English documentation in the same change and publish both versions together after approval. Verify that the language links remain current.
