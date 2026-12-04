# Data and integrations

## Database
- **DB-1** Operations that must happen together go in the same transaction.
- **DB-2** A schema change is made by a versioned migration, with a way back.
- **DB-3** A migration works with the previous version of the code still running.
- **DB-4** No query inside a loop (N+1); fetch in batches.
- **DB-5** Listings have pagination or a limit.
- **DB-6** Columns used in frequent filters have an index.

## HTTP and external services
- **INT-1** Every network call has a timeout.
- **INT-2** Retries have a limit and increasing wait, only on operations that are safe to repeat.
- **INT-3** External responses are validated before use, including the status.
- **INT-4** Operations that can arrive twice (webhook, queue, cron) are idempotent.
- **INT-5** The external service sits behind a module of its own, which tests replace.

## Own API
- **API-1** An incompatible change requires a new version or a notice in the PR.
- **API-2** Status codes and error format are consistent across routes.

## Async and concurrency
- **ASY-1** `async` code does not call blocking functions.
- **ASY-2** Every created task is awaited or kept, with the error handled.
- **ASY-3** Shared state is protected or avoided.

## Configuration and resources
- **CFG-1** Configuration is read in one place and validated at startup.
- **CFG-2** Files, connections and sessions are opened with `with`.
- **CFG-3** Dates have a time zone; store in UTC.
- **CFG-4** Money uses `Decimal` or integers in cents.
