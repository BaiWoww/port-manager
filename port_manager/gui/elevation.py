"""Windows UAC 提权辅助。"""

from __future__ import annotations

import sys


def is_admin() -> bool:
    """当前进程是否以管理员权限运行。"""
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_as_admin() -> bool:
    """以管理员身份重启当前进程。

    通过 ShellExecuteW "runas" 动词触发 UAC 提示框。
    成功发起提权返回 True (调用方应随后退出当前实例)。
    """
    try:
        import ctypes
        from ctypes import wintypes

        params = " ".join(f'"{a}"' for a in sys.argv)
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, None, 1
        )
        return ret > 32  # ShellExecute 返回值 >32 表示成功
    except Exception:
        return False
