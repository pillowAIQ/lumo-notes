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


_UI_SCRIPT = r'''
import os, sys
import memo_app  # noqa: F401
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from memo_app import db, theme
from memo_app.app import CategoryRow, MainWindow, QUADRANT_ROW

app = QApplication(sys.argv)
theme.apply("", style_key="mica")
db.init_db()

def ok(cond, msg):
    if not cond:
        print("FAIL:", msg, flush=True)
        os._exit(1)

ids = {name: db.add_memo(name) for name in ("甲", "乙", "丙", "丁", "已完成")}
db.set_quadrant(ids["甲"], 1)
db.set_quadrant(ids["乙"], 2)
db.set_quadrant(ids["丙"], 3)
db.toggle_done(ids["已完成"])

win = MainWindow(); win.resize(1280, 800); win.show(); QTest.qWait(100)
view = win.quadrant_view

# 4. 启动默认四象限；侧栏第一行是「四象限」且选中
rows = [win.side_rows.itemAt(i).widget() for i in range(win.side_rows.count())]
rows = [w for w in rows if isinstance(w, CategoryRow)]
ok(win.view_mode == "quadrant" and win.stack.currentWidget() is view, "启动进入四象限")
ok(rows[0].cat_id == QUADRANT_ROW and rows[0].property("selected"), "侧栏首行四象限且选中")
ok(rows[1].cat_id == 0 and not rows[1].property("selected"), "所有笔记未选中")

# 5. 四格合计 = 未完成未删除；已完成不出现；象限归属正确
counts = {q: int(p.count.text()) for q, p in view.panels.items()}
ok(counts == {1: 1, 2: 1, 3: 1, 4: 1}, f"四格条数 {counts}")
ok(view.card(ids["已完成"]) is None, "已完成不显示")

# 单击卡片 -> 详情栏打开该条；勾选完成 -> 从四象限消失
QTest.mouseClick(view.card(ids["乙"]), Qt.MouseButton.LeftButton)
QTest.qWait(30)
ok(win.detail.memo is not None and win.detail.memo.id == ids["乙"], "单击打开详情")
ok(view.card(ids["乙"]).property("selected"), "卡片高亮")
QTest.mouseClick(view.card(ids["丁"]).done_btn, Qt.MouseButton.LeftButton)
QTest.qWait(80)
ok(view.card(ids["丁"]) is None and view.panels[4].count.text() == "0", "完成后移出四象限")

# 四象限页不显示输入框；在所有笔记新建 -> 默认 Q4
ok(not win.composer.isVisibleTo(win), "四象限页隐藏输入框")
ok(all(sp.sizeHint().height() == 0 for sp in win._quad_gaps), "四象限页收起输入框间距")
win.show_notes(); QTest.qWait(30)
ok(win.composer.isVisibleTo(win), "所有笔记显示输入框")
ok(all(sp.sizeHint().height() > 0 for sp in win._quad_gaps), "所有笔记恢复间距")
win.input_edit.setText("新想法")
QTest.keyClick(win.input_edit, Qt.Key.Key_Return)
QTest.qWait(50)
win.show_quadrants(); QTest.qWait(30)
new_id = next(m.id for m in db.list_memos() if m.content == "新想法")
ok(view.card(new_id) is not None and view.panels[4].count.text() == "1", "新建默认进 Q4")

# 8. 四象限页输入搜索词 -> 切到所有笔记显示结果
win.search_edit.setText("甲")
QTest.qWait(50)
ok(win.view_mode == "notes" and win.stack.currentWidget() is win.list, "搜索切到列表")
ok([mid for _, mid in win.memo_items()] == [ids["甲"]], "搜索结果")
win.search_edit.clear()
win.show_quadrants(); QTest.qWait(30)
ok(win.stack.currentWidget() is view and not win.filter_group.isVisibleTo(win), "切回四象限隐藏筛选条")
# 6. 拖放：Q1 的「甲」拖到 Q3 面板
from PySide6.QtCore import QMimeData, QPointF
from PySide6.QtGui import QDropEvent, QDragEnterEvent
from memo_app.quadrant_view import MEMO_MIME
md = QMimeData(); md.setData(MEMO_MIME, str(ids["甲"]).encode())
target = view.panels[3]
target.dragEnterEvent(QDragEnterEvent(QPointF(20, 20).toPoint(), Qt.DropAction.MoveAction, md,
                                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
ok(target.property("dropTarget"), "拖入时高亮目标象限")
target.dropEvent(QDropEvent(QPointF(20, 20), Qt.DropAction.MoveAction, md,
                            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
QTest.qWait(80)
ok(db.get_memo(ids["甲"]).quadrant == 3, "拖放写库")
ok(view.card(ids["甲"]) is not None and view.card(ids["甲"]) in view.panels[3].findChildren(type(view.card(ids["甲"]))),
   "卡片出现在 Q3")
ok(view.panels[1].count.text() == "0" and not view.panels[3].property("dropTarget"), "Q1 清空且高亮复位")
bad = QMimeData(); bad.setData(MEMO_MIME, b"not-a-number")
view.panels[2].dropEvent(QDropEvent(QPointF(5, 5), Qt.DropAction.MoveAction, bad,
                                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
QTest.qWait(30)
ok(db.get_memo(ids["甲"]).quadrant == 3, "畸形拖放数据被忽略")

# 7a. 详情栏「象限」下拉
QTest.mouseClick(view.card(ids["乙"]), Qt.MouseButton.LeftButton); QTest.qWait(30)
combo = win.detail.quadrant
ok(combo.currentData() == 2, "详情栏回显象限")
combo.setCurrentIndex(combo.findData(1)); combo.activated.emit(combo.currentIndex())
QTest.qWait(50)
ok(db.get_memo(ids["乙"]).quadrant == 1 and view.card(ids["乙"]) in view.panels[1].findChildren(type(view.card(ids["乙"]))),
   "详情栏改象限并刷新四象限")

# 7b. 列表右键「移到象限 → Q4 …」
from PySide6.QtCore import QTimer
from memo_app.quadrant_view import quadrant_label
win.show_notes(); QTest.qWait(50)
card = win._card(ids["丙"])
def pick():
    menu = QApplication.activePopupWidget()
    sub = next(a.menu() for a in menu.actions() if a.text() == "移到象限")
    next(a for a in sub.actions() if a.text() == quadrant_label(4)).trigger()
    menu.close()
QTimer.singleShot(100, pick)
card._show_menu(card.rect().center())  # 真实菜单（模态），由定时器选中菜单项
QTest.qWait(80)
ok(db.get_memo(ids["丙"]).quadrant == 4, "列表右键移到 Q4")
print("ALL OK", flush=True)
os._exit(0)
'''


class QuadrantViewTest(unittest.TestCase):
    def test_view(self) -> None:
        import subprocess
        data_dir = tempfile.mkdtemp(prefix="memo-quad-")
        try:
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent / "src") + os.pathsep + env.get("PYTHONPATH", "")
            env["MEMO_APP_DATA_DIR"] = data_dir
            env["QT_QPA_PLATFORM"] = "offscreen"
            proc = subprocess.run([sys.executable, "-c", _UI_SCRIPT], env=env, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=120)
            self.assertIn("ALL OK", proc.stdout, proc.stdout + proc.stderr)
        finally:
            import shutil
            shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
