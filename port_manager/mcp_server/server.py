"""MCP server: 向智能体暴露本机端口查询能力 (只读)。

通过 stdio 传输，独立于 GUI 进程运行。复用 core.scanner 的扫描逻辑。
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from ..core.scanner import PortScanner

mcp = FastMCP("port-manager")

_scanner = PortScanner()


@mcp.tool()
def list_listening_ports(protocol: str = "all") -> str:
    """列出所有处于监听 (LISTEN) 状态的端口。

    Args:
        protocol: 过滤协议，可选 "tcp" / "udp" / "all"，默认 "all"

    Returns:
        监听端口列表 (JSON 文本)，每条含 proto/ip/port/pid/process_name/process_path/cmdline
    """
    import json

    snap = _scanner.scan()
    proto = protocol.lower()
    rows = []
    for e in snap.entries:
        if proto != "all" and e.proto != proto:
            continue
        is_listen = e.status == "LISTEN" or (e.proto == "udp" and e.remote_ip == "*")
        if not is_listen:
            continue
        rows.append(
            {
                "proto": e.proto,
                "ip": e.local_ip,
                "port": e.local_port,
                "pid": e.pid,
                "process_name": e.process_name,
                "process_path": e.process_path,
                "cmdline": e.cmdline,
            }
        )
    rows.sort(key=lambda r: (r["proto"], r["port"]))
    return json.dumps(rows, ensure_ascii=False)


@mcp.tool()
def list_connections(
    status: str = "all", protocol: str = "all", pid: int = 0
) -> str:
    """列出本机网络连接，支持按状态/协议/PID 过滤。

    Args:
        status: 连接状态过滤，如 "ESTABLISHED" / "LISTEN" / "TIME_WAIT" / "all"，默认 "all"
        protocol: 协议过滤 "tcp" / "udp" / "all"，默认 "all"
        pid: 仅显示该 PID 的连接，0 表示不过滤

    Returns:
        连接列表 (JSON 文本)，每条含 proto/local/local_port/remote/remote_port/status/pid/process_name
    """
    import json

    snap = _scanner.scan()
    st = status.upper()
    pr = protocol.lower()
    rows = []
    for e in snap.entries:
        if st != "ALL" and e.status.upper() != st:
            continue
        if pr != "all" and e.proto != pr:
            continue
        if pid and e.pid != pid:
            continue
        rows.append(
            {
                "proto": e.proto,
                "local": e.local_ip,
                "local_port": e.local_port,
                "remote": e.remote_ip,
                "remote_port": e.remote_port,
                "status": e.status,
                "pid": e.pid,
                "process_name": e.process_name,
                "process_path": e.process_path,
            }
        )
    return json.dumps(rows, ensure_ascii=False)


@mcp.tool()
def get_port_detail(port: int, protocol: str = "tcp") -> str:
    """查询指定端口的全部占用信息 (可能有多条，如 IPv4/IPv6 或多进程)。

    Args:
        port: 端口号 (1-65535)
        protocol: 协议 "tcp" / "udp"，默认 "tcp"

    Returns:
        该端口所有占用记录 (JSON 文本)，含地址/状态/PID/进程名/路径/命令行/用户
    """
    import json

    if not (1 <= port <= 65535):
        return json.dumps({"error": "port 必须在 1-65535 范围内"})
    snap = _scanner.scan()
    pr = protocol.lower()
    rows = []
    for e in snap.entries:
        if e.local_port != port:
            continue
        if pr != "all" and e.proto != pr:
            continue
        rows.append(
            {
                "proto": e.proto,
                "ip": e.local_ip,
                "port": e.local_port,
                "remote": f"{e.remote_ip}:{e.remote_port}",
                "status": e.status,
                "pid": e.pid,
                "process_name": e.process_name,
                "process_path": e.process_path,
                "cmdline": e.cmdline,
                "username": e.username,
                "create_time": e.create_time,
            }
        )
    return json.dumps(rows, ensure_ascii=False)


@mcp.tool()
def check_port_available(port: int, protocol: str = "tcp") -> str:
    """检查指定端口是否空闲可用。

    适合智能体在构建服务/选端口前调用，判断端口是否被占用。

    Args:
        port: 端口号 (1-65535)
        protocol: 协议 "tcp" / "udp"，默认 "tcp"

    Returns:
        JSON 文本，{"available": bool, "occupant": {...} | null}
    """
    import json

    if not (1 <= port <= 65535):
        return json.dumps({"error": "port 必须在 1-65535 范围内"})
    snap = _scanner.scan()
    pr = protocol.lower()
    occupant = None
    for e in snap.entries:
        if e.local_port != port:
            continue
        if pr != "all" and e.proto != pr:
            continue
        occupant = {
            "proto": e.proto,
            "ip": e.local_ip,
            "status": e.status,
            "pid": e.pid,
            "process_name": e.process_name,
            "process_path": e.process_path,
        }
        break
    return json.dumps(
        {"available": occupant is None, "occupant": occupant}, ensure_ascii=False
    )


@mcp.tool()
def get_process_ports(pid: int) -> str:
    """查询指定进程 (PID) 打开的所有端口与连接。

    Args:
        pid: 进程 ID

    Returns:
        该 PID 的全部端口/连接列表 (JSON 文本)
    """
    import json

    if pid <= 0:
        return json.dumps({"error": "pid 必须为正整数"})
    snap = _scanner.scan()
    rows = []
    for e in snap.entries:
        if e.pid != pid:
            continue
        rows.append(
            {
                "proto": e.proto,
                "local": f"{e.local_ip}:{e.local_port}",
                "remote": f"{e.remote_ip}:{e.remote_port}",
                "status": e.status,
                "process_name": e.process_name,
                "process_path": e.process_path,
            }
        )
    return json.dumps(rows, ensure_ascii=False)


@mcp.tool()
def get_summary() -> str:
    """获取本机端口使用概要。

    适合智能体快速判断整体端口占用情况。

    Returns:
        JSON 文本，含 total/listen/established/time_wait/udp 及按进程的端口数 Top 10
    """
    import json

    snap = _scanner.scan()
    counts = {
        "total": len(snap.entries),
        "listen": 0,
        "established": 0,
        "time_wait": 0,
        "udp": 0,
    }
    proc_count: dict[str, int] = {}
    for e in snap.entries:
        st = e.status.upper()
        if st == "LISTEN":
            counts["listen"] += 1
        elif st == "ESTABLISHED":
            counts["established"] += 1
        elif st == "TIME_WAIT":
            counts["time_wait"] += 1
        if e.proto == "udp":
            counts["udp"] += 1
        label = f"{e.process_name}({e.pid})"
        proc_count[label] = proc_count.get(label, 0) + 1
    top = sorted(proc_count.items(), key=lambda x: x[1], reverse=True)[:10]
    return json.dumps(
        {
            "counts": counts,
            "elevated": snap.elevated,
            "top_processes_by_port_count": [
                {"process": k, "port_count": v} for k, v in top
            ],
        },
        ensure_ascii=False,
    )
