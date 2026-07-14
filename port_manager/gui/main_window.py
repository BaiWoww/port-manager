"""GUI 主窗口。

包含: 工具栏(刷新间隔/协议过滤/状态过滤/搜索)、端口表格、右键菜单(结束进程/复制)、
状态栏(计数/管理员徽标)、后台 QThread 扫描线程(增量 diff)。
"""

from __future__ import annotations

import time

from PyQt6.QtCore import (
    QMutex,
    QSortFilterProxyModel,
    QThread,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QAction, QGuiApplication
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..core.differ import diff
from ..core.models import Snapshot
from ..core.scanner import PortScanner
from .elevation import is_admin
from .table_model import PortTableModel

REFRESH_OPTIONS = {
    "暂停": 0,
    "1 秒": 1,
    "2 秒": 2,
    "5 秒": 5,
}

STATUS_FILTERS = ["全部", "LISTEN", "ESTABLISHED", "TIME_WAIT", "UDP"]
PROTO_FILTERS = ["全部", "TCP", "UDP"]


class ScanWorker(QThread):
    """后台扫描线程，定时产出 diff。"""

    diff_ready = pyqtSignal(object)  # Diff

    def __init__(self, scanner: PortScanner) -> None:
        super().__init__()
        self._scanner = scanner
        self._mutex = QMutex()
        self._interval = 2  # 秒, 0=暂停
        self._running = True

    def set_interval(self, seconds: int) -> None:
        self._mutex.lock()
        try:
            self._interval = seconds
        finally:
            self._mutex.unlock()

    def run(self) -> None:
        old: Snapshot | None = None
        while self._running:
            self._mutex.lock()
            interval = self._interval
            self._mutex.unlock()

            if interval > 0:
                new = self._scanner.scan()
                d = diff(old, new)
                old = new
                if d.added or d.removed or d.changed:
                    self.diff_ready.emit(d)
                self.msleep(interval * 1000)
            else:
                self.msleep(500)

    def stop(self) -> None:
        self._running = False


class PortFilterProxyModel(QSortFilterProxyModel):
    """按协议/状态/搜索词过滤。"""

    def __init__(self) -> None:
        super().__init__()
        self.proto_filter = "全部"
        self.status_filter = "全部"
        self.keyword = ""

    def set_filters(self, proto: str, status: str, keyword: str) -> None:
        self.proto_filter = proto
        self.status_filter = status
        self.keyword = keyword.lower().strip()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent) -> bool:
        index = self.sourceModel().index(source_row, 0, source_parent)
        model = self.sourceModel()
        if not index.isValid():
            return True
        e = model.entry_at(source_row)
        if e is None:
            return True

        if self.proto_filter == "TCP" and e.proto != "tcp":
            return False
        if self.proto_filter == "UDP" and e.proto != "udp":
            return False

        if self.status_filter != "全部":
            if e.status.upper() != self.status_filter.upper():
                return False

        if self.keyword:
            hay = " ".join(
                [
                    e.proto,
                    e.local_ip,
                    str(e.local_port),
                    e.remote_ip,
                    str(e.remote_port),
                    e.status,
                    str(e.pid),
                    e.process_name,
                    e.process_path,
                    e.cmdline,
                    e.username,
                ]
            ).lower()
            if self.keyword not in hay:
                return False
        return True


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("本机端口管理器")
        self.resize(1280, 760)

        self._scanner = PortScanner()
        self._model = PortTableModel()
        self._proxy = PortFilterProxyModel()
        self._proxy.setSourceModel(self._model)

        self._worker = ScanWorker(self._scanner)
        self._worker.diff_ready.connect(self._on_diff)

        self._build_ui()

        # 首次全量加载
        snap = self._scanner.scan()
        self._model.reset_all(snap.entries)
        self._refresh_status()
        self._worker.start()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # 工具栏区
        bar = QHBoxLayout()
        bar.setSpacing(8)

        bar.addWidget(QLabel("刷新:"))
        self.refresh_combo = QComboBox()
        for k, v in REFRESH_OPTIONS.items():
            self.refresh_combo.addItem(k, v)
        self.refresh_combo.setCurrentText("2 秒")
        self.refresh_combo.currentIndexChanged.connect(self._on_refresh_changed)
        bar.addWidget(self.refresh_combo)

        bar.addSpacing(12)
        bar.addWidget(QLabel("协议:"))
        self.proto_combo = QComboBox()
        self.proto_combo.addItems(PROTO_FILTERS)
        self.proto_combo.currentTextChanged.connect(self._on_filter_changed)
        bar.addWidget(self.proto_combo)

        bar.addWidget(QLabel("状态:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(STATUS_FILTERS)
        self.status_combo.currentTextChanged.connect(self._on_filter_changed)
        bar.addWidget(self.status_combo)

        bar.addSpacing(12)
        bar.addWidget(QLabel("搜索:"))
        self.search_btn = QPushButton("筛选")
        self.search_btn.clicked.connect(self._on_filter_changed)
        bar.addWidget(self.search_btn)

        from PyQt6.QtWidgets import QLineEdit

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("端口 / IP / 进程名 / PID ...")
        self.search_edit.textChanged.connect(self._on_filter_changed)
        self.search_edit.setClearButtonEnabled(True)
        bar.addWidget(self.search_edit, 1)

        self.refresh_now_btn = QPushButton("立即刷新")
        self.refresh_now_btn.clicked.connect(self._refresh_now)
        bar.addWidget(self.refresh_now_btn)

        layout.addLayout(bar)

        # 表格
        self.table = QTableView()
        self.table.setModel(self._proxy)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self.table.verticalHeader().setDefaultSectionSize(24)
        # 列宽
        widths = [50, 140, 70, 140, 70, 90, 60, 120, 260, 320, 90, 90]
        for i, w in enumerate(widths):
            self.table.horizontalHeader().resizeSection(i, w)
        self.table.horizontalHeader().setSectionResizeMode(
            9, QHeaderView.ResizeMode.Stretch
        )
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.table, 1)

        # 状态栏
        self.status_label = QLabel()
        self.statusBar().addWidget(self.status_label)
        self._admin_label = QLabel()
        admin = is_admin()
        self._admin_label.setText("管理员模式" if admin else "非管理员 (信息不全, 部分进程无法读取)")
        self._admin_label.setStyleSheet(
            "color: green; font-weight: bold;" if admin else "color: #b00;"
        )
        self.statusBar().addPermanentWidget(self._admin_label)

        # 周期刷新状态栏计数
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._refresh_status)
        self._status_timer.start(2000)

    # ---------- 信号处理 ----------

    def _on_refresh_changed(self) -> None:
        idx = self.refresh_combo.currentIndex()
        v = self.refresh_combo.itemData(idx)
        self._worker.set_interval(v)

    def _on_filter_changed(self) -> None:
        proto = self.proto_combo.currentText()
        status = self.status_combo.currentText()
        kw = self.search_edit.text()
        self._proxy.set_filters(proto, status, kw)

    def _on_diff(self, d) -> None:
        self._model.apply_diff(d)

    def _refresh_now(self) -> None:
        snap = self._scanner.scan()
        self._model.reset_all(snap.entries)
        self._refresh_status()

    def _refresh_status(self) -> None:
        total = self._model.rowCount()
        listen = est = tw = 0
        for i in range(self._model.rowCount()):
            e = self._model.entry_at(i)
            if e is None:
                continue
            st = e.status.upper()
            if st == "LISTEN":
                listen += 1
            elif st == "ESTABLISHED":
                est += 1
            elif st == "TIME_WAIT":
                tw += 1
        now = time.strftime("%H:%M:%S")
        self.status_label.setText(
            f"显示 {total} 条 | LISTEN {listen} | ESTABLISHED {est} | TIME_WAIT {tw} | 更新 {now}"
        )

    def _on_context_menu(self, pos) -> None:
        from PyQt6.QtWidgets import QMenu

        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        source_index = self._proxy.mapToSource(index)
        row = source_index.row()
        e = self._model.entry_at(row)
        if e is None:
            return

        menu = QMenu(self)
        act_kill = menu.addAction(f"结束进程  {e.process_name} (PID {e.pid})")
        act_kill.setEnabled(e.pid > 0)
        menu.addSeparator()
        act_copy_addr = menu.addAction("复制 本地地址:端口")
        act_copy_remote = menu.addAction("复制 远端地址:端口")
        act_copy_path = menu.addAction("复制 进程路径")
        act_copy_row = menu.addAction("复制 整行信息")

        action = menu.exec(self.table.viewport().mapToGlobal(pos))
        if action == act_kill:
            self._kill_process(e.pid, e.process_name)
        elif action == act_copy_addr:
            QGuiApplication.clipboard().setText(f"{e.local_ip}:{e.local_port}")
        elif action == act_copy_remote:
            QGuiApplication.clipboard().setText(f"{e.remote_ip}:{e.remote_port}")
        elif action == act_copy_path:
            QGuiApplication.clipboard().setText(e.process_path)
        elif action == act_copy_row:
            QGuiApplication.clipboard().setText(
                f"{e.proto} {e.local_ip}:{e.local_port} -> "
                f"{e.remote_ip}:{e.remote_port} [{e.status}] "
                f"pid={e.pid} {e.process_name} {e.process_path} {e.cmdline}"
            )

    def _kill_process(self, pid: int, name: str) -> None:
        reply = QMessageBox.question(
            self,
            "确认结束进程",
            f"确定要结束进程 {name} (PID {pid}) 吗？\n这会释放其占用的端口，"
            "但可能影响正在运行的服务。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self._scanner.kill_pid(pid)
        QMessageBox.information(self, "结束进程", msg)
        if ok:
            self._refresh_now()

    def closeEvent(self, event) -> None:
        self._worker.stop()
        self._worker.wait(3000)
        super().closeEvent(event)
