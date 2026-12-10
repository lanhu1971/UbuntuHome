# Codex development instructions

[日本語](AGENTS.md) · English

- Read [the README](README.en.md) and [the SCM skill](SKILL.en.md) and check `git status -sb` before working. Preserve existing user changes and edit only within scope. Maintain program behavior during documentation changes.
- Use read-only transactions to inspect existing databases. Compare the initial SQL with the live time-window schema. Keep schema changes and sample seeding away from existing data.
- Load credentials locally. Keep `.env` values, API keys, database passwords, backups, and production records out of logs, diffs, reports, and commits.
- Validate syntax, dependencies, read-only database access, and synthetic matrices. Answer `no` at billing prompts and obtain approval for live requests. Running `src.integrations.test_google_routes` sends a live request without prompting. Use the dedicated test suite for routine checks.
- Cross-check code against documentation and mark unverified items. Follow the development branch workflow below for routine changes. Preserve `v0.1.0` and other existing tags, and use normal pushes.

## Development branch

Use `develop` for routine development. Review the diff and run relevant tests, then commit at meaningful checkpoints and push normally to `origin/develop`. This workflow has standing approval for in-scope changes and applies on `develop` even where another document describes per-commit approval. Obtain separate approval before merging or pushing to `main`, publishing release tags, or making destructive changes.

## Development stages

Follow [the roadmap](ROADMAP.en.md) and [the design and test specification](docs/design.en.md). Check existing code and the live schema before each step. Work through requirements, design, implementation, testing, evaluation, and documentation. Document decision variables, objectives, and constraints and distinguish feasible results from proven optima.

Keep synthetic and production data separate, manage database changes through SQL migrations, and check external map data terms before use or storage. Tag only an approved release after checking completion criteria and test results. Obtain approval for destructive actions and starting the next step.

Maintain both Japanese and English versions of project documentation, including setup, user-facing changes, roadmap changes, and release notes. Update both in the same change, verify the language links, and publish both versions in the same commit.
