# Errors and logs

## Exceptions
- **ERR-1** Catch the specific exception, at the point where something can be done about it.
- **ERR-2** When re-raising, preserve the cause: `raise PaymentError(...) from error`.
- **ERR-3** A failure is never silent: handle it, log it or propagate it.
- **ERR-4** Business errors have exceptions of their own.
- **ERR-5** Validate with `if` and an exception; `assert` stays in tests.
- **ERR-6** The response to the user does not expose stack traces, SQL or internal paths.

## Logs
- **LOG-1** Use `logging` with one logger per module.
- **LOG-2** Levels: `info` for business events, `warning` for what recovers, `error` for what failed.
- **LOG-3** Include identifiers for tracing (order id, request id).
- **LOG-4** Logs do not contain passwords, tokens, documents or personal data.
- **LOG-5** Each error is logged once, with `logger.exception` inside the `except`.
