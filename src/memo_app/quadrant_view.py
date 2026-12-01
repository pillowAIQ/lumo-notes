"""四象限视图：按「重要 × 紧急」把未完成的备忘录分入 2×2 网格。

象限是备忘录的独立字段（db.QUADRANTS，默认 Q4），与分类并存；
本模块只负责展示与交互，写库由 MainWindow 完成。
"""
from __future__ import annotations

from PySide6.QtCore import QMimeData, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QDrag, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import nlp_time, theme
from .db import Memo

MEMO_MIME = "application/x-lumo-memo"

# 象限编号 -> (标题, 建议动作, 强调色 token)
QUADRANT_INFO = {
    1: ("重要且紧急", "立即处理", "overdue"),
    2: ("重要不紧急", "计划安排", "accent"),
    3: ("紧急不重要", "委托他人", "warn"),
    4: ("不重要不紧急", "择机处理或删除", "muted"),
}


def quadrant_label(q: int) -> str:
    return f"Q{q} {QUADRANT_INFO[q][0]}"


def sort_memos(memos: list[Memo]) -> list[Memo]:
    """置顶 > 截止时间（越近越前，无截止在后）> 更新时间（越新越前）。"""
    newest_first = sorted(memos, key=lambda m: m.updated_at, reverse=True)
    return sorted(newest_first, key=lambda m: (not m.is_pinned, m.due_ts is None, m.due_ts or 0))


class QuadCard(QWidget):
    """象限里的一张紧凑卡片：完成圆圈 + 正文两行 + 截止/置顶。"""

    clicked = Signal(int)
    done_clicked = Signal(int)

    def __init__(self, memo: Memo) -> None:
        super().__init__()
        self.memo_id = memo.id
        self.setObjectName("quadCard")
        self.setProperty("selected", False)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(memo.content)
        self.setToolTip(memo.content + "\n拖到其他象限可更改")
        self._press_pos: QPoint | None = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 7, 8, 7)
        lay.setSpacing(8)

        self.done_btn = QPushButton()
        self.done_btn.setObjectName("doneBtn")
        self.done_btn.setFixedSize(18, 18)
        self.done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.done_btn.setToolTip("标记完成")
        self.done_btn.setAccessibleName("标记完成")
        self.done_btn.clicked.connect(lambda: self.done_clicked.emit(self.memo_id))
        lay.addWidget(self.done_btn, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        self.text = QLabel(memo.content)
        self.text.setObjectName("quadText")
        self.text.setTextFormat(Qt.TextFormat.PlainText)
        self.text.setWordWrap(True)
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.text.setMaximumHeight(self.text.fontMetrics().lineSpacing() * 2 + 4)
        self.text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        col.addWidget(self.text)
        meta = []
        if memo.is_pinned:
            meta.append("置顶")
        if memo.due_ts:
            meta.append(nlp_time.format_due(memo.due_ts))
        if meta:
            m = QLabel(" · ".join(meta))
            m.setObjectName("quadMeta")
            m.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            col.addWidget(m)
        lay.addLayout(col, 1)

    def set_selected(self, on: bool) -> None:
        if self.property("selected") == on:
            return
        self.setProperty("selected", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self._press_pos = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):  # noqa: N802
        if (
            self._press_pos is not None and e.buttons() & Qt.MouseButton.LeftButton
            and (e.position().toPoint() - self._press_pos).manhattanLength()
            >= QApplication.startDragDistance()
        ):
            self._press_pos = None
            mime = QMimeData()
            mime.setData(MEMO_MIME, str(self.memo_id).encode())
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.setPixmap(self.grab())
            drag.setHotSpot(QPoint(self.width() // 2, self.height() // 2))
            drag.exec(Qt.DropAction.MoveAction)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):  # noqa: N802
        pressed, self._press_pos = self._press_pos, None
        if (
            e.button() == Qt.MouseButton.LeftButton and pressed is not None
            and self.rect().contains(e.position().toPoint())
        ):
            self.clicked.emit(self.memo_id)
            return
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):  # noqa: N802
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.memo_id)
            return
        super().keyPressEvent(e)


def _dragged_memo_id(e) -> int | None:
    """拖放边界：只接受本应用卡片的 MIME，解析失败即忽略。"""
    md = e.mimeData()
    if not md.hasFormat(MEMO_MIME):
        return None
    try:
        return int(bytes(md.data(MEMO_MIME)).decode())
    except ValueError:
        return None


class QuadrantPanel(QFrame):
    """一个象限：标题 + 建议动作 + 条数 + 可滚动卡片列表；接受卡片拖入。"""

    dropped = Signal(int, int)  # memo_id, 目标象限

    def __init__(self, q: int) -> None:
        super().__init__()
        self.q = q
        self.setObjectName("quadPanel")
        self.setProperty("dropTarget", False)
        self.setAcceptDrops(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        title, action, _token = QUADRANT_INFO[q]
        self.setAccessibleName(f"Q{q} {title}，{action}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 8, 8)
        lay.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.tag = QLabel(f"Q{q}")
        self.tag.setObjectName("quadTag")
        head.addWidget(self.tag)
        name = QLabel(title)
        name.setObjectName("quadTitle")
        head.addWidget(name)
        hint = QLabel(action)
        hint.setObjectName("quadAction")
        head.addWidget(hint)
        head.addStretch(1)
        self.count = QLabel("0")
        self.count.setObjectName("quadCount")
        head.addWidget(self.count)
        lay.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("quadScroll")
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        host.setObjectName("quadHost")
        self.cards = QVBoxLayout(host)
        self.cards.setContentsMargins(0, 0, 4, 0)
        self.cards.setSpacing(4)
        self.cards.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(host)
        lay.addWidget(self.scroll, 1)
        self.empty = QLabel("拖动备忘录到这里")
        self.empty.setObjectName("quadEmpty")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cards.addWidget(self.empty)

    def accent(self):
        return theme.qc(QUADRANT_INFO[self.q][2])

    def _set_drop_target(self, on: bool) -> None:
        if self.property("dropTarget") == on:
            return
        self.setProperty("dropTarget", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):  # noqa: N802
        if _dragged_memo_id(e) is None:
            e.ignore()
            return
        self._set_drop_target(True)
        e.acceptProposedAction()

    def dragMoveEvent(self, e):  # noqa: N802
        if _dragged_memo_id(e) is None:
            e.ignore()
            return
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):  # noqa: N802
        self._set_drop_target(False)
        super().dragLeaveEvent(e)

    def dropEvent(self, e):  # noqa: N802
        self._set_drop_target(False)
        mid = _dragged_memo_id(e)
        if mid is None:
            e.ignore()
            return
        e.acceptProposedAction()
        # 写库会重建卡片（含正在拖动的那张），推迟到拖放事件返回之后
        QTimer.singleShot(0, lambda: self.dropped.emit(mid, self.q))

    def paintEvent(self, e):  # noqa: N802
        super().paintEvent(e)
        # 顶部一道象限强调色，让四格一眼可辨
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = 0 if theme.is_paper() else 10
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.setClipPath(path)
        p.fillRect(QRectF(0, 0, self.width(), 3), self.accent())
        p.end()

    def set_memos(self, memos: list[Memo]) -> list[QuadCard]:
        while self.cards.count():
            w = self.cards.takeAt(0).widget()
            if w is not None and w is not self.empty:
                w.hide()
                w.deleteLater()
        self.cards.addWidget(self.empty)
        self.empty.setVisible(not memos)
        out = []
        for m in sort_memos(memos):
            card = QuadCard(m)
            self.cards.addWidget(card)
            out.append(card)
        self.count.setText(str(len(memos)))
        self.tag.setStyleSheet(f"color: {self.accent().name()};")
        return out


class QuadrantView(QWidget):
    """2×2 网格。MainWindow 调 set_memos 刷新，监听 memo_clicked / done_clicked。"""

    memo_clicked = Signal(int)
    done_clicked = Signal(int)
    moved = Signal(int, int)  # memo_id, 目标象限

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("quadrantView")
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        self.panels = {q: QuadrantPanel(q) for q in QUADRANT_INFO}
        for q, panel in self.panels.items():
            grid.addWidget(panel, (q - 1) // 2, (q - 1) % 2)
            panel.dropped.connect(self.moved)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._cards: dict[int, QuadCard] = {}

    def set_memos(self, memos: list[Memo], selected_id: int | None) -> None:
        self._cards.clear()
        for q, panel in self.panels.items():
            for card in panel.set_memos([m for m in memos if m.quadrant == q]):
                card.clicked.connect(self.memo_clicked)
                card.done_clicked.connect(self.done_clicked)
                self._cards[card.memo_id] = card
        self.set_selected(selected_id)

    def set_selected(self, memo_id: int | None) -> None:
        for mid, card in self._cards.items():
            card.set_selected(mid == memo_id)

    def card(self, memo_id: int) -> QuadCard | None:
        return self._cards.get(memo_id)

    def retheme(self) -> None:
        for panel in self.panels.values():
            panel.tag.setStyleSheet(f"color: {panel.accent().name()};")
            panel.update()

