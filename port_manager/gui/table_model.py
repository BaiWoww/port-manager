"""端口表格数据模型。

基于 QAbstractTableModel，支持增量 diff 更新 (beginInsert/Remove/dataChanged)，
避免整表 reset 闪烁。行内过滤通过 QSortFilterProxyModel 在 main_window 中处理。
"""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import QColor

from ..core.models import Diff, PortEntry

COLUMNS = [
    "协议",
    "本地地址",
    "本地端口",
    "远端地址",
    "远端端口",
    "状态",
    "PID",
    "进程名",
    "进程路径",
    "命令行",
    "用户",
    "连接时长",
]


def _format_duration(create_time: float) -> str:
    import time

    if not create_time:
        return "N/A"
    dur = time.time() - create_time
    if dur < 0:
        return "N/A"
    if dur < 60:
        return f"{int(dur)}秒"
    if dur < 3600:
        return f"{int(dur // 60)}分{int(dur % 60)}秒"
    if dur < 86400:
        return f"{int(dur // 3600)}时{int((dur % 3600) // 60)}分"
    return f"{int(dur // 86400)}天{int((dur % 86400) // 3600)}时"


class PortTableModel(QAbstractTableModel):
    """端口表格模型，按 key 维护行顺序，支持增量更新。"""

    rows_changed = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._rows: list[PortEntry] = []
        self._index: dict[tuple, int] = {}  # key -> row
        self._flash: dict[tuple, QColor] = {}  # key -> 临时高亮色
        self._flash_timer = QTimer()
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(COLUMNS)

    def headerData(self, section: int, orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(COLUMNS):
            return COLUMNS[section]
        if orientation == Qt.Orientation.Vertical:
            return section + 1
        return None

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = index.row()
        if not (0 <= row < len(self._rows)):
            return None
        e = self._rows[row]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return e.proto.upper()
            if col == 1:
                return e.local_ip
            if col == 2:
                return str(e.local_port)
            if col == 3:
                return e.remote_ip
            if col == 4:
                return str(e.remote_port) if e.remote_port else ""
            if col == 5:
                return e.status
            if col == 6:
                return str(e.pid) if e.pid else ""
            if col == 7:
                return e.process_name
            if col == 8:
                return e.process_path
            if col == 9:
                return e.cmdline
            if col == 10:
                return e.username
            if col == 11:
                return _format_duration(e.create_time)
            return None

        if role == Qt.ItemDataRole.BackgroundRole:
            color = self._flash.get(e.key)
            if color is not None:
                return color
            return None

        if role == Qt.ItemDataRole.UserRole:
            return e.pid

        return None

    def entry_at(self, row: int) -> Optional[PortEntry]:
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    def reset_all(self, entries: list[PortEntry]) -> None:
        self.beginResetModel()
        self._rows = list(entries)
        self._rebuild_index()
        self.endResetModel()
        self.rows_changed.emit()

    def apply_diff(self, diff: Diff) -> None:
        """应用增量 diff。"""
        changed = False

        # 删除
        if diff.removed:
            for e in diff.removed:
                row = self._index.get(e.key)
                if row is None:
                    continue
                self.beginRemoveRows(QModelIndex(), row, row)
                self._rows.pop(row)
                self._rebuild_index()
                self.endRemoveRows()
                changed = True

        # 更新 (替换已有行)
        if diff.changed:
            for e in diff.changed:
                row = self._index.get(e.key)
                if row is None:
                    continue
                self._rows[row] = e
                left = self.index(row, 0)
                right = self.index(row, self.columnCount() - 1)
                self.dataChanged.emit(left, right, [Qt.ItemDataRole.DisplayRole])
                self._flash[e.key] = QColor(255, 235, 130)  # 黄色
                changed = True

        # 新增
        if diff.added:
            start = len(self._rows)
            self.beginInsertRows(QModelIndex(), start, start + len(diff.added) - 1)
            self._rows.extend(diff.added)
            self._rebuild_index()
            self.endInsertRows()
            for e in diff.added:
                self._flash[e.key] = QColor(200, 255, 200)  # 淡绿
            changed = True

        if changed:
            self.rows_changed.emit()
            if self._flash and not self._flash_timer.isActive():
                self._flash_timer.start(800)

    def _rebuild_index(self) -> None:
        self._index = {e.key: i for i, e in enumerate(self._rows)}

    def _clear_flash(self) -> None:
        if not self._flash:
            return
        self._flash.clear()
        top = self.index(0, 0)
        bottom = self.index(max(0, len(self._rows) - 1), self.columnCount() - 1)
        self.dataChanged.emit(top, bottom, [Qt.ItemDataRole.BackgroundRole])
