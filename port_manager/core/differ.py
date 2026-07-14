"""快照增量 diff 计算。

以 PortEntry.key 为唯一标识，对比新旧两次快照，产出 added/removed/changed。
changed 判定为非 key 字段发生变化 (如 status/远端/process 信息)。
"""

from __future__ import annotations

from .models import Diff, PortEntry, Snapshot

# 参与 changed 判定的字段 (除 key 之外)
_COMPARE_FIELDS = (
    "status",
    "remote_ip",
    "remote_port",
    "process_name",
    "process_path",
    "cmdline",
    "username",
    "create_time",
)


def _entry_changed(old: PortEntry, new: PortEntry) -> bool:
    for f in _COMPARE_FIELDS:
        if getattr(old, f) != getattr(new, f):
            return True
    return False


def diff(old: Snapshot | None, new: Snapshot) -> Diff:
    """对比两次快照。old 为 None 时全部视为新增。"""
    if old is None:
        return Diff(added=list(new.entries), removed=[], changed=[])

    old_map = old.by_key()
    new_map = new.by_key()

    added = [e for k, e in new_map.items() if k not in old_map]
    removed = [e for k, e in old_map.items() if k not in new_map]
    changed = [
        new_map[k]
        for k in new_map
        if k in old_map and _entry_changed(old_map[k], new_map[k])
    ]

    return Diff(added=added, removed=removed, changed=changed)
