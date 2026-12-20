# Database migration and integration testing

Alembic in `backend/alembic/` is the only migration history. Do not run Day 2 migrations against a development, production, or Supabase database as part of tests.

## Dedicated local PostgreSQL tests

The opt-in suite accepts only `LECORTAR_TEST_DATABASE_URL` pointing at `localhost`, `127.0.0.1`, or `::1`, with database name exactly `lecortar_test`. It rejects hosted URLs and other database names. The suite applies `alembic upgrade head` and adds uniquely named test workloads; it does not drop schemas or databases. Test estimates remain as historical rows after their workload is removed.

Create the dedicated database and role using your local PostgreSQL administrator only after verifying that `lecortar_test` does not already exist. Set the test URL only in the current PowerShell process, then run:

```powershell
$env:LECORTAR_TEST_DATABASE_URL = "postgresql+psycopg://<test-role>:<test-password>@localhost:5432/lecortar_test"
python -m pytest -m postgres
Remove-Item Env:LECORTAR_TEST_DATABASE_URL
```

Do not reuse `.env`, `DATABASE_URL`, Supabase credentials, or application database credentials for this suite. Without this test-only URL, PostgreSQL integration tests skip. The local PostgreSQL 18 service was detected during Day 2 finalization, but the available local connection did not authenticate and no test URL was configured; no database was created or modified in that run.

## Test coverage

`python -m pytest` runs deterministic unit and API tests, using SQLite with foreign-key enforcement for API lifecycle coverage. This is not a substitute for the `postgres`-marked migration and integration suite.
