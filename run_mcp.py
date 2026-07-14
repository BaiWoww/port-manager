"""MCP server 启动入口。

用法:
    python run_mcp.py            # stdio 传输 (默认，供 opencode/agent 连接)
"""

from port_manager.mcp_server.server import mcp


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
