import asyncio
import os
from pathlib import Path

import pytest

from app.mcp.client import MenuMcpClient
from app.mcp.manager import PersistentMenuMcpManager


def _mcp_child_pids(parent_pid: int) -> set[int]:
    matches: set[int] = set()
    for proc_dir in Path("/proc").glob("[0-9]*"):
        try:
            status = (proc_dir / "status").read_text(encoding="utf-8")
            command = (proc_dir / "cmdline").read_bytes().replace(b"\0", b" ")
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        parent = next(
            (line for line in status.splitlines() if line.startswith("PPid:")), ""
        )
        if parent and int(parent.split()[1]) == parent_pid and b"mcp_server" in command:
            matches.add(int(proc_dir.name))
    return matches


async def _wait_for_exit(pids: set[int]) -> None:
    for _ in range(50):
        if all(not Path(f"/proc/{pid}").exists() for pid in pids):
            return
        await asyncio.sleep(0.02)
    assert all(not Path(f"/proc/{pid}").exists() for pid in pids)


@pytest.mark.integration
async def test_real_stdio_process_is_reused_and_closed_without_database_reads() -> None:
    database_url = "postgresql+asyncpg://synthetic:synthetic@invalid/test"
    manager = PersistentMenuMcpManager(lambda: MenuMcpClient(database_url))
    await manager.start()
    child_pids = _mcp_child_pids(os.getpid())
    assert len(child_pids) == 1

    async with manager() as first:
        first_tools = await first.list_tool_names()
    async with manager() as second:
        second_tools = await second.list_tool_names()

    assert first is second
    assert first_tools == second_tools
    assert _mcp_child_pids(os.getpid()) == child_pids
    await manager.close()
    await _wait_for_exit(child_pids)
