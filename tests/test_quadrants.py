"""四象限：数据、同步（验收 1–3），视图与拖放（验收 4–8，见下方 UI 用例）。"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_sync_engine as _eng_fixture  # noqa: E402
from test_sync_transport import FakeWebDAV  # noqa: E402

from memo_app import db  # noqa: E402
from memo_app.sync import store  # noqa: E402


def _use(dev) -> None:
    os.environ["MEMO_APP_DATA_DIR"] = dev.dir.name


class QuadrantDataTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["MEMO_APP_DATA_DIR"] = self.dir.name

    def tearDown(self):
        os.environ.pop("MEMO_APP_DATA_DIR", None)
        self.dir.cleanup()

    def test_legacy_rows_migrate_to_q4(self) -> None:
        db.data_dir().mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db.db_path())
        conn.executescript(
            "CREATE TABLE memos (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL,"
            " is_pinned INTEGER NOT NULL DEFAULT 0, is_done INTEGER NOT NULL DEFAULT 0,"
            " created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted_at TEXT);"
            "INSERT INTO memos(content, created_at, updated_at) VALUES ('旧记录', '', '');"
        )
        conn.close()
        db.init_db()
        self.assertEqual([m.quadrant for m in db.list_memos()], [4])

    def test_new_memo_defaults_to_q4_and_validates(self) -> None:
        db.init_db()
        mid = db.add_memo("新记录")
        self.assertEqual(db.get_memo(mid).quadrant, 4)
        db.set_quadrant(mid, 1)
        self.assertEqual(db.get_memo(mid).quadrant, 1)
        for bad in (0, 5, True, "1"):
            with self.assertRaises(ValueError):
                db.set_quadrant(mid, bad)
        self.assertEqual(db.get_memo(mid).quadrant, 1)


class QuadrantSyncTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FakeWebDAV.store = {}
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeWebDAV)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        FakeWebDAV.store = {}
        os.environ.pop("MEMO_APP_DATA_DIR", None)

    def tearDown(self):
        os.environ.pop("MEMO_APP_DATA_DIR", None)

    def _dev(self, name: str):
        return _eng_fixture._Device(self.port, name)

    def _by_uuid(self, uuid: str):
        return next(m for m in db.list_memos() if m.uuid == uuid)

    def _raw_upsert(self, mid: int, **extra) -> None:
        """模拟其他客户端写出的修订：payload 只含 extra 指定的象限字段。"""
        with db.db() as conn:
            row = conn.execute("SELECT * FROM memos WHERE id = ?", (mid,)).fetchone()
            store.enqueue(conn, entity="memo", entity_uuid=row["uuid"], op="upsert", payload={
                "content": row["content"] + "·改", "is_pinned": False, "is_done": False,
                "created_at": row["created_at"], "updated_at": row["updated_at"],
                "deleted_at": None, "due_ts": None, "priority": 0, "recur": None,
                "remind_advance": 0, "category_uuids": [], **extra,
            })

    def test_quadrant_round_trip(self) -> None:
        a, b = self._dev("A"), self._dev("B")
        _use(a)
        mid = db.add_memo("要紧事")
        uuid = db.get_memo(mid).uuid
        db.set_quadrant(mid, 1)
        a.sync()
        b.sync()
        _use(b)
        self.assertEqual(self._by_uuid(uuid).quadrant, 1)

    def test_old_client_keeps_quadrant_and_invalid_is_bad_op(self) -> None:
        a, b = self._dev("A"), self._dev("B")
        _use(a)
        mid = db.add_memo("计划")
        uuid = db.get_memo(mid).uuid
        db.set_quadrant(mid, 2)
        a.sync()
        b.sync()
        # 旧版本客户端：修订不带 quadrant
        _use(a)
        self._raw_upsert(mid)
        a.sync()
        b.sync()
        _use(b)
        self.assertEqual(self._by_uuid(uuid).quadrant, 2)
        self.assertTrue(self._by_uuid(uuid).content.endswith("·改"))
        # 非法象限值：整条 op 判坏，接收端不变
        _use(a)
        for bad in (True, 0, "1"):
            self._raw_upsert(mid, quadrant=bad)
        a.sync()
        stats = b.sync()
        self.assertEqual(stats["bad_ops"], 3)
        _use(b)
        self.assertEqual(self._by_uuid(uuid).quadrant, 2)


if __name__ == "__main__":
    unittest.main()
