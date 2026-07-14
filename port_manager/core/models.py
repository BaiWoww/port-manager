"""本机端口管理器 - 核心数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class PortEntry:
    """单条端口/连接记录。

    key 由 (proto, local_ip, local_port, remote_ip, remote_port, pid) 唯一确定，
    用于增量 diff。UDP 无 status / remote，统一填充。
    """

    proto: str               # "tcp" / "udp"
    local_ip: str            # "::" / "0.0.0.0" / 具体 IP
    local_port: int
    remote_ip: str           # UDP 无远端 -> "*"
    remote_port: int         # UDP 无远端 -> 0
    status: str              # TCP: LISTEN/ESTABLISHED/... ; UDP: "UDP"
    pid: int                 # 0 表示未知
    process_name: str        # "N/A" 表示读取失败
    process_path: str
    cmdline: str
    username: str
    create_time: float = 0.0 # 连接/进程创建时间戳 (0 表示未知)

    @property
    def key(self) -> tuple:
        return (
            self.proto,
            self.local_ip,
            self.local_port,
            self.remote_ip,
            self.remote_port,
            self.pid,
        )

    def to_dict(self) -> dict:
        return {
            "proto": self.proto,
            "local_ip": self.local_ip,
            "local_port": self.local_port,
            "remote_ip": self.remote_ip,
            "remote_port": self.remote_port,
            "status": self.status,
            "pid": self.pid,
            "process_name": self.process_name,
            "process_path": self.process_path,
            "cmdline": self.cmdline,
            "username": self.username,
            "create_time": self.create_time,
        }


@dataclass
class Snapshot:
    """一次扫描的完整快照。"""

    timestamp: float
    entries: list[PortEntry] = field(default_factory=list)
    elevated: bool = False  # 是否以管理员权限运行 (影响是否读到全部进程信息)

    def by_key(self) -> dict[tuple, PortEntry]:
        return {e.key: e for e in self.entries}


@dataclass
class Diff:
    """两次快照的差异。"""

    added: list[PortEntry] = field(default_factory=list)
    removed: list[PortEntry] = field(default_factory=list)
    changed: list[PortEntry] = field(default_factory=list)  # new 版本
