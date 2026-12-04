# Security

## Secrets
- **SEC-1** Secrets come from the environment or a vault, never from the code, tests or history.
- **SEC-2** A new variable goes into `.env.example`, without the real value.

## Input data
- **SEC-3** All external data is validated on entry: type, size, format and accepted values.
- **SEC-4** SQL and NoSQL queries are parameterized.
- **SEC-5** System commands receive an argument list, without `shell=True`.
- **SEC-6** Paths coming from outside are resolved and checked against the allowed folder.
- **SEC-7** Untrusted data does not go through `eval`, `exec`, `pickle` or `yaml.load`.
- **SEC-8** A user-supplied URL is checked against an allowlist before the request.

## Access
- **SEC-9** Every protected route checks authentication **and** whether the user can access that record.
- **SEC-10** Passwords are stored with a password-specific hash (argon2 or bcrypt).
- **SEC-11** Random tokens use `secrets`.

## Dependencies
- **SEC-12** A new dependency has a justification in the PR and is actively maintained.
- **SEC-13** Versions are pinned in a lock file or a pinned `requirements.txt`.
