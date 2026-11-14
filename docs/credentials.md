# Secrets and certificates

An environment can hold **credentials**: secrets (API keys, connection strings, client secrets) and
certificates, each with an optional expiry date. They live on the environment
(`project_environment_credentials`) and are part of the `Project` aggregate.

## What is stored, and how

| Part | Stored as | Why |
| --- | --- | --- |
| Value (secret text, certificate PEM) | Sealed with the vault key (`enc:v1:`) | Never readable while the vault is locked |
| Name, kind, notes, expiry, reminder settings | Plain | The expiry sweep must run while the vault is locked |
| Certificate subject, issuer, SHA-256 fingerprint | Plain | Read from the public certificate, never from a private key |

List and detail responses never carry a value: only `hasValue`. Values come out of exactly two
endpoints, both behind step-up access (below).

## Step-up access

Opening the vault is not enough to read or change a secret. The caller must have re-proved who they
are within the last 5 minutes.

1. `GET /credential-access` says how the owner is asked (`password` | `windows` | `unavailable`) and whether
   their grant is still good.
2. `POST /credential-access` verifies and returns a grant token (`expiresAt` = 5 minutes).
3. The client sends the token as `X-Credential-Grant` on the protected calls.
4. `DELETE /credential-access` ends the grant (the UI does this when the credentials view is left).

The check is behind `IIdentityVerifier`, chosen in `get_identity_verifier()`:

- **Server**: the admin account's password.
- **Desktop**: the vault's master password when one is set, otherwise the Windows prompt (Hello / PIN).
  With neither available the answer is `unavailable` and nothing can be revealed.

Grants are held in memory only (a digest of the token, not the token), expire after 5 minutes, and all die
when the vault locks. Failed attempts go through the same throttle as unlocking. A failed check is a
**403**, not a 401, so the UI re-prompts instead of signing the user out.

Protected: add, update/rotate, delete, reveal, export `.env`. Not protected: the metadata list and the
cross-project expiring list (no values).

## Reminders

Each credential has `notifyDaysBefore` (optional early reminder, default `[7]`, empty = none; the notice on the expiry day is always sent). A reminder
fires when the days left first drop to a threshold, and once more when it expires. `lastNotifiedDays`
records the last one sent, so each fires once. Rotating the value or moving the expiry starts over.

An hourly system job (`credential-expiry`) sends one digest through the channels already configured under
Notifications (OS, email, chat). A threshold is recorded only after a channel accepted the message, so a
failed delivery is retried and a delivered one is never repeated. Running hourly means a desktop app that
was closed at the "usual" time still reports as soon as it is open. Messages carry names and dates, never values.

Pasting a PEM certificate fills in its own expiry, subject, issuer and fingerprint (the date inside the
certificate wins over any typed date). A certificate can also be tracked by date alone.

## `.env` export

`POST .../credentials/export-env` returns a `<environment>.env` file of the environment's **secrets**
(certificates are not variables). Secret names must be valid variable names (`A-Z`, `0-9`, `_`).

Quoting: plain values stay bare; anything else is single-quoted (read literally by dotenv, Docker
Compose and python-dotenv); a value containing `'` or a line break uses double quotes with `\\`, `\"`, `\n`,
`\r` escapes. `docker run --env-file` does not parse quotes at all and is not supported for such values.

## Not covered yet

- Credentials are not part of the data export/import file (`data-export-format.md`); a full backup includes them.
