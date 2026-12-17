# Database backups

A GitHub Actions job (`.github/workflows/backup.yml`) backs up the MongoDB database every night at
**3:00 AM India time**. Each backup is **encrypted with a passphrase before it's uploaded** (the repo is
public), kept as a workflow artifact for **14 days**, then deleted automatically.

## One-time setup (phone is fine)

In GitHub: **repo → Settings → Secrets and variables → Actions → New repository secret**. Add two:

| Name | Value |
|---|---|
| `MONGO_URL` | a database address for a **read-only** Atlas user (we use a user called `backup` with the role "Only read any database"): `mongodb+srv://backup:PASSWORD@cluster0.jyog6xr.mongodb.net/?appName=Cluster0` |
| `BACKUP_PASSPHRASE` | a long passphrase (20+ characters). **Save it in your password manager: without it, backups can't be opened.** |

Then **Actions → Nightly database backup → Run workflow** to make the first backup and check it works.

## See the backups

**Actions → Nightly database backup →** open a run → **Artifacts** → `life-companion-YYYY-MM-DD`.

## Restore (needs a computer)

1. Download the artifact and unzip it: you get `life-companion-YYYY-MM-DD.json.gz.gpg`.
2. Decrypt it (asks for the passphrase):
   ```bash
   gpg -o backup.json.gz -d life-companion-YYYY-MM-DD.json.gz.gpg
   ```
3. Restore into a **separate** database first, to check it. Restoring writes data, so use the app's own database address here (the one in Vercel), not the read-only `backup` one:
   ```bash
   cd backend
   pip install pymongo
   MONGO_URL='mongodb+srv://…' python -m scripts.backup_db restore ../backup.json.gz
   ```
   This writes to `life_companion_restore` and never touches live data.
4. Only if you really need to replace live data:
   ```bash
   MONGO_URL='mongodb+srv://…' python -m scripts.backup_db restore ../backup.json.gz --into life_companion --overwrite
   ```

## Notes

- If a backup fails (wrong secret, empty database, network), the run turns red and GitHub emails you.
- A backup with no users is refused, so an empty database never overwrites good backups.
- Deleted accounts disappear from backups once the backups older than the deletion expire (14 days).
