"""本机端口/连接扫描器。

基于 psutil.net_connections('inet') 获取全部 TCP/UDP 连接，再为每个 pid
补充进程信息 (name/exe/cmdline/username/create_time)，遇 AccessDenied 降级。
"""

from __future__ import annotations

import socket
import time
from typing import Optional

import psutil

from .models import PortEntry, Snapshot


def _safe(getter, default="N/A"):
    try:
        return getter()
    except (psutil.AccessDenied, psutil.NoSuchProcess, PermissionError):
        return default
    except Exception:
        return default


class PortScanner:
    """扫描本机所有 TCP/UDP 端口与连接。"""

    def __init__(self) -> None:
        self._proc_cache: dict[int, psutil.Process] = {}

    def _get_proc(self, pid: int) -> Optional[psutil.Process]:  # type: ignore[name-defined]
        if pid <= 0:
            return None
        if pid in self._proc_cache:
            return self._proc_cache[pid]
        try:
            proc = psutil.Process(pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return None
        self._proc_cache[pid] = proc
        return proc

    def _is_admin(self) -> bool:
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def _addr_to_ip_port(self, addr) -> tuple[str, int]:
        if not addr:
            return ("*", 0)
        return (addr.ip, addr.port)

    def scan(self) -> Snapshot:
        """执行一次完整扫描，返回 Snapshot。"""
        elevated = self._is_admin()
        entries: list[PortEntry] = []
        self._proc_cache.clear()

        try:
            conns = psutil.net_connections(kind="inet")
        except psutil.AccessDenied:
            conns = []
            elevated = False
        except Exception:
            conns = []

        for c in conns:
            proto = "udp" if c.type == socket.SOCK_DGRAM else "tcp"
            local_ip, local_port = self._addr_to_ip_port(c.laddr)
            remote_ip, remote_port = self._addr_to_ip_port(c.raddr)
            status = c.status if proto == "tcp" else "UDP"
            pid = c.pid or 0

            proc_name = proc_path = cmdline = username = "N/A"
            create_time = 0.0
            if pid:
                proc = self._get_proc(pid)
                if proc:
                    proc_name = _safe(proc.name)
                    proc_path = _safe(proc.exe)
                    cmd = _safe(proc.cmdline, [])
                    if isinstance(cmd, list):
                        cmdline = " ".join(cmd) if cmd else "N/A"
                    else:
                        cmdline = str(cmd) if cmd else "N/A"
                    username = _safe(proc.username)
                    create_time = _safe(proc.create_time, 0.0)
                    if not isinstance(create_time, (int, float)):
                        create_time = 0.0

            entries.append(
                PortEntry(
                    proto=proto,
                    local_ip=local_ip,
                    local_port=local_port,
                    remote_ip=remote_ip,
                    remote_port=remote_port,
                    status=status,
                    pid=pid,
                    process_name=proc_name,
                    process_path=proc_path,
                    cmdline=cmdline,
                    username=username,
                    create_time=float(create_time),
                )
            )

        return Snapshot(timestamp=time.time(), entries=entries, elevated=elevated)

    def kill_pid(self, pid: int) -> tuple[bool, str]:
        """结束指定进程。返回 (success, message)。"""
        try:
            proc = psutil.Process(pid)
            name = proc.name()
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except psutil.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
            return (True, f"已结束进程 {name} (pid={pid})")
        except psutil.NoSuchProcess:
            return (True, f"进程 pid={pid} 已不存在")
        except psutil.AccessDenied:
            return (False, f"权限不足，无法结束 pid={pid} (需管理员权限)")
        except Exception as e:
            return (False, f"结束 pid={pid} 失败: {e}")
