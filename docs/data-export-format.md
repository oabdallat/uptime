# Data export / import

Settings → Data lets you export your data to a single `.uptime` file and import it again (backup, or
moving to another computer). The file can optionally be encrypted with a password.

## What is exported

Selectable categories (`DataCategory`):

| Category            | Contents                                                                    |
| ------------------- | --------------------------------------------------------------------------- |
| `projects`          | Projects, their environments (incl. their auth method) and endpoints   |
| `cron_jobs`         | Schedules and their scope (all / one project / specific endpoints)          |
| `settings`          | Notification channels, recipients and pause, retention days, default timeout |
| `email_credentials` | SMTP server settings incl. password + sender address — **only ever exported in an encrypted file** |

The secrets of an environment's or endpoint's auth method (passwords, tokens, API keys, client
secrets) are exported **only in an encrypted file**; a plain file keeps the rest of the settings, and
importing it leaves a stored secret untouched (or skips the auth with a warning if there is none).
A login request is the exception: its free-form headers/body are exported as written.

Never exported: cached access/refresh tokens, runtime state (last check result, last run, last
notified), check-run history (derived data, pruned by the retention job), and the vault itself
(master password / data-encryption key). An export is independent of the vault so it can be opened
on another install with nothing but its own password.

## File format (version 1)

One JSON document. Two shapes:

```jsonc
// plain
{ "format": "uptime-export", "version": 1, "encrypted": false,
  "exportedAt": "…", "appVersion": "…",
  "checksum": "sha256:…",          // SHA-256 of the canonical payload — detects corruption, NOT tampering
  "payload": { "projects": [ … ], "cronJobs": [ … ], "settings": { … } } }

// encrypted
{ "format": "uptime-export", "version": 1, "encrypted": true,
  "exportedAt": "…", "appVersion": "…",
  "kdf":    { "name": "argon2id", "timeCost": 3, "memoryCostKib": 65536, "parallelism": 4, "salt": "<b64, 16 B>" },
  "cipher": { "name": "aes-256-gcm", "nonce": "<b64, 12 B>" },
  "ciphertext": "<b64>" }           // the canonical-JSON payload, sealed
```

A category that is absent from `payload` was not part of the export.

## Cryptography

- **Key derivation:** Argon2id (RFC 9106) — 64 MiB, 3 passes, 4 lanes, 16-byte random salt per file,
  32-byte output. Password is NFKC-normalised, then UTF-8 encoded.
- **Encryption:** AES-256-GCM, 96-bit random nonce. A fresh salt per file means a fresh key per file,
  so a random nonce can never repeat under one key.
- **Authenticated header:** the canonical JSON of `format`, `version`, `exportedAt`, `appVersion`
  and the `kdf` block is passed as GCM associated data. Editing any of it makes decryption fail.
- **Password:** at least 8 characters, enforced on export (the same bar as the vault and the full
  backup). The file can be attacked offline with no rate limit, so prefer a long passphrase; Argon2id
  makes each guess expensive.
- **Wrong password vs. tampered file:** indistinguishable by design (both fail the GCM tag) — the
  error says "wrong password, or the file has been modified or damaged".
- Argon2 runs in a worker thread so the API stays responsive.

## Treating the file as hostile input

- KDF parameters come from the file, so they are range-checked *before* any work
  (`memoryCostKib` 8 MiB – 512 MiB, `timeCost` 1–10, `parallelism` 1–16, fixed algorithm names,
  exact nonce length). A crafted file cannot request gigabytes of memory.
- Request size is capped (64 MiB of text); JSON nesting depth failures are caught.
- The decrypted payload is validated with strict Pydantic models (`extra="forbid"`, bounded
  strings/lists, http(s)-only base URLs, the same limits as the regular create endpoints).
- Ids in the file are only cross-references inside the file. Records always get freshly generated
  primary keys on import.
- Password and file content travel in POST bodies only (never URLs), are held in memory only while
  an import is in progress, and are never logged.
- Email credentials are refused by the backend unless a password is supplied, regardless of UI.
- On the desktop the destination of an export is chosen in the native "Save as" dialog; the page
  supplies only a suggested name and the text, never a path.

## Import semantics

1. **Inspect** (`POST /data-transfer/import/inspect`) — read-only. Reports what the file contains
   and how much of it already exists; for an encrypted file with no password it just answers
   `requiresPassword`.
2. **Import** (`POST /data-transfer/import`) — the file (and password) is sent again; nothing is kept
   server-side between the two calls.

Rules:

- **Never deletes.** Import only adds, or (if asked) updates.
- **Natural keys.** Matched by project name; environment name within a project; (environment, name)
  for endpoints; name for cron jobs.
- **Conflict strategy** for records that already exist: `skip` (keep, but still add whatever is
  missing under them) or `overwrite` (replace with the file's version). Settings and email
  credentials, when selected, are always replaced.
- A soft-deleted project that owns a name in the file is restored.
- **Atomic.** Projects, endpoints and cron jobs are written in one transaction; a uniqueness
  conflict rolls everything back. Settings live in a separate store and are applied only after that
  transaction succeeded. Cron jobs are then re-registered with the scheduler.
- Items that cannot be imported (e.g. a cron job whose project isn't in the file or here) are
  skipped and reported as warnings, not errors.

## Code map

| Concern                        | Location                                                             |
| ------------------------------ | -------------------------------------------------------------------- |
| Payload schema (untrusted)     | `application/dto/data_transfer/payload.py`                           |
| Envelope + codec               | `application/common/data_transfer/envelope.py`                       |
| Domain → payload               | `application/common/data_transfer/export_mapping.py`                 |
| Merge engine                   | `application/common/data_transfer/importer.py`                       |
| Crypto (Argon2id + AES-GCM)    | `infrastructure/services/security/export_crypto_service.py`          |
| Unit of work                   | `infrastructure/repositories/data_transfer_repository.py`            |
| Handlers                       | `application/queries/data_transfer/`, `application/commands/data_transfer/` |
| API                            | `api/routers/data_transfer.py`                                       |
| UI                             | `frontend/src/app/pages/settings/data/`                              |
