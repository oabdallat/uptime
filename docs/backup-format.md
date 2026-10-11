# Full backup file format (`.uptimebackup`)

A full backup is one file holding the whole SQLite database: projects, endpoints,
cron jobs, check history, settings, email credentials and the vault record. Encryption with a
password is optional. It is different from the partial, portable export in `data-export-format.md`
(which imports selectively); a backup always replaces everything on restore.

## Layout

```
encrypted:    "UPTIMEBK" (8 bytes) | header_len (uint32 BE) | header JSON | nonce (12 bytes) | ciphertext
unencrypted:  "UPTIMEBK" (8 bytes) | header_len (uint32 BE) | header JSON | plaintext
```

- **Header** (plain JSON; authenticated when encrypted): `format`, `version`, `createdAt`,
  `appVersion`, `cipher` (`aes-256-gcm`, or `none` for an unencrypted file) and, only when
  encrypted, the Argon2id parameters and salt (`kdf`). The header is readable without a password, so
  the app can tell whether to ask for one.
- **Key**: Argon2id (64 MiB, 3 passes, 4 lanes, fresh 16-byte salt per file) over the NFKC-normalised
  password. Minimum password length is 8.
- **Encryption**: AES-256-GCM, fresh random nonce. The associated data is everything before the
  nonce (magic, length and header), so editing the header, the ciphertext or truncating the file
  fails authentication. A wrong password and a damaged file are indistinguishable by design.
- **Plaintext**: `manifest_len (uint32 BE) | manifest JSON | zlib(SQLite database bytes)`.
- **Manifest**: creation time, app version, a schema signature, database size and SHA-256, row
  counts, whether the vault is password-protected and, for an unprotected vault in an *encrypted*
  backup only, the data key.
- **Unencrypted files** have no authentication: the SHA-256 in the manifest catches accidental
  damage, not tampering. They also never contain the vault's data key (see below).

## Why the data key is inside the backup

An unprotected vault's data key is wrapped with Windows DPAPI, which only the same Windows account
can open. Without the key a backup restored on another PC would lose every encrypted field
(token requests, cached tokens, SMTP password). The key therefore travels inside the encrypted
payload, and on restore it is re-wrapped for the current account. A password-protected vault does
not need this: its own password still unlocks it after the restore.

An unencrypted backup must not hold that key in the clear, so it leaves it out. The database it
holds still has the key wrapped for the original Windows account, so restoring on the same account
works; restoring on a different PC or account leaves the encrypted fields (token requests, cached
tokens, SMTP password) unreadable and the vault locked. The create dialog warns about this.

## Creating a backup

1. Snapshot the live database with SQLite's online backup API into memory (consistent while the
   app and scheduler keep writing; no plaintext temporary file touches the disk).
2. Run `integrity_check` and `foreign_key_check` on the snapshot.
3. Compress, encrypt, write to `<name>.tmp`, `fsync`, then rename into place. An existing file is
   never overwritten; a numeric suffix is added instead.

## Restoring a backup

1. Read the header. An encrypted file with no password is answered with `requiresPassword` and
   nothing more; the UI then asks for the password and repeats the request. Otherwise authenticate
   and decrypt (encrypted) or just parse (unencrypted), enforce size limits, verify the SHA-256 and
   the database's integrity checks.
2. Upgrade the backup to the current schema, in memory, with the app's migrations (see
   `database-migrations.md`). A backup from a newer version, with an unrecognised layout, or one
   whose migration fails, is refused; nothing live has been touched at this point. The result must
   match the running database's layout.
3. Write an undo copy of the current data to `Data/backups/pre-restore-*.uptimebackup` (encrypted
   with the same password, or unencrypted when the restored file was; the last three are kept).
4. Release pooled connections and replace the database contents in one SQLite transaction, so a
   failure leaves the old data in place.
5. Re-derive runtime state: lock then bootstrap the vault, re-register scheduled jobs. The UI
   reloads; a password-protected vault asks for its password.

## Compatibility

- **Older backup, newer app**: restored. The backup is migrated in memory first, so a backup made
  before an update keeps working after it. The review dialog says when an upgrade will happen.
- **Newer backup, older app**: refused ("update the app"). Its migration revision is unknown here.
- **Before migrations existed**: a backup with no recorded revision is accepted if its tables match
  the baseline layout.
- The manifest carries a `schemaRevision` (optional, for older files) and a `schemaSignature`
  (hash of table/column/type layout, order-independent) used for that last check.

## Limits

The database is processed in memory (AES-GCM one-shot), capped at 1 GiB. Backups are not scheduled
automatically; they run when the user asks.

A snapshot of a WAL-mode database is stored with the WAL flag cleared (file-format bytes 18 and 19
set to 1). An in-memory database cannot be opened as WAL, and the live file keeps its own journal
mode when a snapshot is restored into it.
