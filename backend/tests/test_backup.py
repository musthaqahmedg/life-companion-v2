"""The backup script: a dump restores to exactly the same data, and restores never clobber by accident."""
import mongomock
import pytest

from scripts import backup_db


def test_round_trip(tmp_path):
    src = mongomock.MongoClient()["life_companion"]
    src.users.insert_one({"email": "a@example.com", "password": "hash"})
    src.entries.insert_many([{"user_email": "a@example.com", "date": "2026-12-15", "mood_score": 7,
                              "sleep_hours": 7.5, "notes": "Walk ✓"}])
    path = tmp_path / "b.json.gz"
    backup_db.write_file(str(path), backup_db.dump(src))

    dst = mongomock.MongoClient()["life_companion_restore"]
    counts = backup_db.restore(dst, backup_db.read_file(str(path)))
    assert counts == {"entries": 1, "users": 1}
    assert list(dst.entries.find()) == list(src.entries.find())   # same _ids, floats, unicode
    assert list(dst.users.find()) == list(src.users.find())


def test_restore_refuses_to_overwrite_without_flag(tmp_path):
    src = mongomock.MongoClient()["life_companion"]
    src.users.insert_one({"email": "a@example.com"})
    data = backup_db.dump(src)
    dst = mongomock.MongoClient()["live"]
    dst.users.insert_one({"email": "someone-new@example.com"})
    with pytest.raises(RuntimeError):
        backup_db.restore(dst, data)
    assert dst.users.count_documents({}) == 1
    backup_db.restore(dst, data, overwrite=True)
    assert [u["email"] for u in dst.users.find()] == ["a@example.com"]


def test_unknown_format_is_rejected():
    with pytest.raises(ValueError):
        backup_db.restore(mongomock.MongoClient()["x"], {"_meta": {"format": 99}, "collections": {}})
