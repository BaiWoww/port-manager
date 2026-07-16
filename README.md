# Port Manager

> A GUI local port manager for Windows with a read-only MCP server for AI agents.

A GUI local port manager that shows the occupancy of all inbound/outbound ports on the current device in real time, and can also run as an MCP server providing read-only port-query capabilities to agents (such as opencode / Claude Code) to help them test and select ports.

**English** · [简体中文](./README.zh-CN.md)

---

## Features

### GUI (PyQt6)
- A live table of all TCP/UDP ports and connections: protocol, local/remote address & port, state, PID, process name, process path, command line, user, connection duration.
- **Event-driven incremental refresh**: a background thread scans on a timer and diffs, updating only changed rows - no flicker.
- Protocol filter (TCP/UDP), state filter (LISTEN/ESTABLISHED/TIME_WAIT/UDP), keyword search.
- Adjustable refresh interval (1/2/5 s or pause) + refresh now.
- Right-click menu: kill a process to release its port (with confirmation), copy address / path / whole row.
- Checks for admin privileges on startup; non-admin is prompted to restart elevated via UAC, in order to read all process info and kill any process.

### MCP Server (read-only queries)
A standalone stdio process exposing 6 tools for agents to call:

| Tool | Description |
|---|---|
| `list_listening_ports(protocol)` | List all LISTEN ports |
| `list_connections(status, protocol, pid)` | List connections, filterable by status / protocol / PID |
| `get_port_detail(port, protocol)` | Full occupancy info for a given port |
| `check_port_available(port, protocol)` | Check whether a port is free (returns bool + occupant) |
| `get_process_ports(pid)` | All ports/connections opened by a given PID |
| `get_summary()` | Port-usage summary (totals / per-state counts / top processes) |

## Tech Stack

- Python 3.11 + PyQt6 (GUI)
- psutil (port / process scanning)
- Official MCP Python SDK (FastMCP, stdio)
- Platform: Windows

## Install

```powershell
git clone https://github.com/BaiWoww/port-manager.git
cd port-manager
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

You can also install in editable mode via pip (this registers the `port-manager-gui` / `port-manager-mcp` commands):

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
```

## Usage

### Launch the GUI

```powershell
.\.venv\Scripts\python.exe run_gui.py
```

On startup it asks whether to restart as administrator (recommended - lets it read all process info and kill any process).

### Launch the MCP Server (for agents to connect)

```powershell
.\.venv\Scripts\python.exe run_mcp.py
```

This communicates with the agent over stdio; running it standalone will wait on stdin input, which is normal.

## Connect to opencode

Merge the contents of `opencode.jsonc.example` into your opencode config file:

- Global: `~/.config/opencode/opencode.jsonc`
- Project-level: `<project>/.opencode/opencode.json`

Make sure `command` points to this project's venv `python.exe`. Once connected, the agent can call the 6 query tools above.

## Debugging the MCP Server

Use the official MCP inspector to inspect the tools visually:

```powershell
.\.venv\Scripts\python.exe -m mcp.cli dev run_mcp.py
```

## Project Structure

```
port-manager/
├─ requirements.txt
├─ pyproject.toml           # packaging metadata + console scripts
├─ LICENSE                  # MIT
├─ run_gui.py               # GUI entry
├─ run_mcp.py               # MCP server entry
├─ opencode.jsonc.example   # opencode integration example
├─ README.md
└─ port_manager/
   ├─ core/                 # shared core layer
   │  ├─ models.py          # data models (PortEntry/Snapshot/Diff)
   │  ├─ scanner.py         # psutil scanning + process info + kill_pid
   │  └─ differ.py          # incremental diff
   ├─ gui/                  # GUI layer
   │  ├─ main_window.py     # main window
   │  ├─ table_model.py     # incremental table model
   │  └─ elevation.py       # UAC elevation
   └─ mcp_server/
      └─ server.py          # FastMCP + 6 tools
```

## Security Notes

- The MCP server is strictly **read-only** - it does not kill processes, write files, or open ports.
- The kill-process capability is only available interactively in the GUI and requires manual confirmation.
- The MCP server never auto-edits your opencode global config; integration is a manual step.

## License

[MIT](LICENSE) © BaiWoww
