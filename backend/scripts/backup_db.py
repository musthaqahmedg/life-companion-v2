"""Back up / restore the Life Companion MongoDB database as one gzipped JSON file.

Used by .github/workflows/backup.yml (which encrypts the file before uploading it).
How to restore: docs/backups.md

  python -m scripts.backup_db dump    OUT.json.gz              # needs MONGO_URL
  python -m scripts.backup_db restore IN.json.gz [--into DB] [--overwrite]

Restoring goes into a separate database (life_companion_restore) unless you pass
--into life_companion --overwrite, so a restore can never silently replace live data.
"""
import argparse
import gzip
import os
import sys
from datetime import datetime, timezone

from bson import json_util

DB_NAME = "life_companion"
FORMAT_VERSION = 1


def dump(db) -> dict:
    data = {"_meta": {"format": FORMAT_VERSION, "database": db.name,
                      "created_at": datetime.now(timezone.utc).isoformat()},
            "collections": {}}
    for name in sorted(db.list_collection_names()):
        if name.startswith("system."):
            continue
        data["collections"][name] = list(db[name].find())
    return data


def restore(db, data: dict, overwrite: bool = False) -> dict:
    if data.get("_meta", {}).get("format") != FORMAT_VERSION:
        raise ValueError("Unknown backup format")
    existing = set(db.list_collection_names())
    clash = existing & set(data["collections"])
    if clash and not overwrite:
        raise RuntimeError(f"Target already has {sorted(clash)}; pass --overwrite to replace them")
    counts = {}
    for name, docs in data["collections"].items():
        db[name].drop()
        if docs:
            db[name].insert_many(docs)
        counts[name] = len(docs)
    return counts


def write_file(path: str, data: dict) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json_util.dumps(data, json_options=json_util.CANONICAL_JSON_OPTIONS))


def read_file(path: str) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json_util.loads(f.read())


def main(argv=None) -> int:
    from pymongo import MongoClient

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump")
    d.add_argument("out")
    r = sub.add_parser("restore")
    r.add_argument("file")
    r.add_argument("--into", default=f"{DB_NAME}_restore")
    r.add_argument("--overwrite", action="store_true")
    args = p.parse_args(argv)

    url = os.environ.get("MONGO_URL")
    if not url:
        print("Set MONGO_URL first", file=sys.stderr)
        return 2
    client = MongoClient(url, serverSelectionTimeoutMS=15000)

    if args.cmd == "dump":
        data = dump(client[DB_NAME])
        write_file(args.out, data)
        counts = {k: len(v) for k, v in data["collections"].items()}
        print(f"Backed up {sum(counts.values())} records: {counts}")
        if not counts.get("users"):
            print("No users found: refusing to save an empty backup", file=sys.stderr)
            return 1
    else:
        counts = restore(client[args.into], read_file(args.file), overwrite=args.overwrite)
        print(f"Restored into {args.into}: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
