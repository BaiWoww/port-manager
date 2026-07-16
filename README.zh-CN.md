# 本机端口管理器 (Port Manager)

> A GUI local port manager for Windows with a read-only MCP server for AI agents.

带 GUI 的本机端口管理器，实时查看当前设备所有出入端口的占用情况，
并可作为 MCP 服务器向智能体 (如 opencode / Claude Code) 提供只读端口查询能力，
辅助智能体进行端口测试与端口构建。

[English](./README.md) · **简体中文**

---

## 功能

### GUI (PyQt6)
- 实时表格展示所有 TCP/UDP 端口与连接：协议、本地/远端地址端口、状态、PID、进程名、进程路径、命令行、用户、连接时长。
- **事件驱动增量刷新**：后台线程定时扫描并 diff，只更新变化的行，不闪烁。
- 协议过滤 (TCP/UDP)、状态过滤 (LISTEN/ESTABLISHED/TIME_WAIT/UDP)、关键词搜索。
- 刷新间隔可调 (1/2/5 秒或暂停) + 立即刷新。
- 右键菜单：结束进程释放端口 (二次确认)、复制地址/路径/整行。
- 启动时检测管理员权限，非管理员提示 UAC 提权重启，以读取全部进程信息和结束任意进程。

### MCP Server (只读查询)
独立 stdio 进程，暴露 6 个工具供智能体调用：

| 工具 | 说明 |
|---|---|
| `list_listening_ports(protocol)` | 列出所有 LISTEN 状态端口 |
| `list_connections(status, protocol, pid)` | 列出连接，支持按状态/协议/PID 过滤 |
| `get_port_detail(port, protocol)` | 查询某端口的全部占用信息 |
| `check_port_available(port, protocol)` | 检查端口是否空闲 (返回 bool + 占用者) |
| `get_process_ports(pid)` | 查询某 PID 打开的所有端口/连接 |
| `get_summary()` | 端口使用概要 (总数/各状态计数/Top 进程) |

## 技术栈

- Python 3.11 + PyQt6 (GUI)
- psutil (端口/进程扫描)
- mcp 官方 Python SDK (FastMCP, stdio)
- 平台：Windows

## 安装

```powershell
git clone https://github.com/BaiWoww/port-manager.git
cd port-manager
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

也可通过 pip 以可编辑模式安装 (会注册 `port-manager-gui` / `port-manager-mcp` 命令)：

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
```

## 使用

### 启动 GUI

```powershell
.\.venv\Scripts\python.exe run_gui.py
```

启动时会询问是否以管理员身份重启 (推荐同意，可读取全部进程信息并能结束任意进程)。

### 启动 MCP Server (供智能体连接)

```powershell
.\.venv\Scripts\python.exe run_mcp.py
```

此命令通过 stdio 与智能体通信，单独运行会等待 stdin 输入，属正常现象。

## 接入 opencode

将 `opencode.jsonc.example` 的内容合并到你的 opencode 配置文件：

- 全局：`~/.config/opencode/opencode.jsonc`
- 项目级：`<项目>/.opencode/opencode.json`

确保 `command` 指向本项目 venv 的 `python.exe`。接入后即可让智能体调用上述 6 个查询工具。

## 调试 MCP Server

可用 MCP 官方 inspector 直观查看工具：

```powershell
.\.venv\Scripts\python.exe -m mcp.cli dev run_mcp.py
```

## 项目结构

```
port-manager/
├─ requirements.txt
├─ pyproject.toml           # 打包元数据 + console scripts
├─ LICENSE                  # MIT
├─ run_gui.py               # GUI 入口
├─ run_mcp.py               # MCP server 入口
├─ opencode.jsonc.example   # opencode 接入示例
├─ README.md
└─ port_manager/
   ├─ core/                 # 共享核心层
   │  ├─ models.py          # 数据模型 (PortEntry/Snapshot/Diff)
   │  ├─ scanner.py         # psutil 扫描 + 进程信息 + kill_pid
   │  └─ differ.py          # 增量 diff
   ├─ gui/                  # GUI 层
   │  ├─ main_window.py     # 主窗口
   │  ├─ table_model.py     # 增量表格模型
   │  └─ elevation.py       # UAC 提权
   └─ mcp_server/
      └─ server.py          # FastMCP + 6 个工具
```

## 安全说明

- MCP server 全程**只读**，不杀进程、不写文件、不开端口。
- 结束进程能力仅在 GUI 本地交互式提供，需手动二次确认。
- MCP server 不会自动修改你的 opencode 全局配置，接入需手动操作。

## License

[MIT](LICENSE) © BaiWoww
