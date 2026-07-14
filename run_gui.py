"""GUI 启动入口。

启动时检测管理员权限，非管理员时提示是否提权重启。
"""

import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from port_manager.gui.elevation import is_admin, run_as_admin
from port_manager.gui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("本机端口管理器")

    if not is_admin():
        reply = QMessageBox.question(
            None,
            "管理员权限",
            "当前未以管理员身份运行。\n\n"
            "• 管理员权限可读取全部进程的完整路径/命令行，\n"
            "  并能结束任意进程释放端口。\n"
            "• 非管理员下部分系统进程信息会显示为 N/A。\n\n"
            "是否以管理员身份重启？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            if run_as_admin():
                return 0
            QMessageBox.warning(None, "提权失败", "无法发起提权，将以普通权限运行。")

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
