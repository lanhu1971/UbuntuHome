# SCM optimization workflow

[日本語](SKILL.md) · English

[SKILL.md](SKILL.md) is the executable skill entrypoint.

1. Read the entrypoints, SQL, and [README database schema](README.en.md#live-database-schema). Inspect `information_schema.columns`, `pg_constraint`, `pg_indexes`, and `geography_columns` in read-only mode, keeping credentials and customer records out of output.
2. Compare the SQL to the live schema. VRPTW needs `customers.tw_start`, `tw_end`, and the check constraint omitted by the initial SQL. Use a fresh disposable database for setup and sample seeding. The sample script uses `TRUNCATE ... CASCADE`.
3. Check node indexing, customer ID order, and matrix units. Google matrices use meters and seconds. VRPTW rounds each edge up to minutes and applies windows in minutes after midnight. Keep driving, service, and waiting time distinct.
4. Check dependencies, syntax, read-only database access, synthetic solver inputs, and mocked HTTP responses. Verify the allowed coordinates and request size before approved live API calls. Use the dedicated test suite for routine checks. Run `src.integrations.test_google_routes` only for approved live checks.
5. Review the diff and tracked paths. Keep secrets, backups, and production records out of Git. Mark unverified items and obtain approval after presenting the diff.

## Development stages

Follow [the roadmap](ROADMAP.en.md) and [the design and test specification](docs/design.en.md). Verify existing code and schema before each step. Define requirements and design, implement, test, evaluate, and update documentation. Describe decision variables, objectives, constraints, and the distinction between feasibility and proven optimality.

Separate synthetic and production data. Manage database changes with SQL migrations and verify external data terms. Check acceptance criteria and test results before tagging an approved release. Obtain approval for destructive changes, commits, pushes, and starting the next step.

Maintain Japanese and English documents together, check navigation links, and publish both in the same approved GitHub change.
