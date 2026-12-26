"""The simulated business: a SQLite ledger and the fake tools that write to it."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import closing
from pathlib import Path

from langchain_core.tools import tool
from langgraph.prebuilt import ToolRuntime

from .observe import EventLog


class TransientToolError(Exception):
    """The injected fault. Derives directly from Exception."""


class Ledger:
    """Business effects, in their own database file, separate from LangGraph checkpoints."""

    def __init__(self, path: Path, unique: bool):
        self.path = path
        with closing(self._connect()) as conn, conn:
            conn.execute("CREATE TABLE effects (id INTEGER PRIMARY KEY, operation_id TEXT NOT NULL)")
            if unique:
                conn.execute("CREATE UNIQUE INDEX one_effect_per_operation ON effects (operation_id)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def write(self, operation_id: str) -> bool:
        """Insert and commit. Returns False if the unique index rejected a repeated operation."""
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute("INSERT INTO effects (operation_id) VALUES (?) ON CONFLICT DO NOTHING",
                                  (operation_id,))
            return cursor.rowcount == 1

    def rows(self) -> list[str]:
        with closing(self._connect()) as conn:
            return [row[0] for row in conn.execute("SELECT operation_id FROM effects ORDER BY id")]


def make_tools(log: EventLog, ledger: Ledger):
    """Return (charge_card, reserve_stock, always_fails), bound to one run's log and ledger."""
    lock = threading.Lock()
    reserve_calls = 0

    def started(runtime: ToolRuntime, name: str, operation_id: str | None = None) -> None:
        # node_attempt is LangGraph's own counter. It restarts at 1 on every invoke.
        log.add("tool_started", tool_name=name, tool_call_id=runtime.tool_call_id, operation_id=operation_id,
                node_attempt=runtime.execution_info.node_attempt)

    def write(runtime: ToolRuntime, name: str, operation_id: str) -> None:
        fields = {"tool_name": name, "tool_call_id": runtime.tool_call_id, "operation_id": operation_id}
        log.add("write_attempted", **fields)
        log.add("write_committed" if ledger.write(operation_id) else "write_deduplicated", **fields)

    @tool
    def charge_card(order_id: str, runtime: ToolRuntime) -> str:
        """Tool A: charge the card for an order."""
        operation_id = f"charge:{order_id}"  # from business input, so identical on every attempt
        started(runtime, "charge_card", operation_id)
        write(runtime, "charge_card", operation_id)
        return f"charged {order_id}"

    @tool
    def reserve_stock(order_id: str, runtime: ToolRuntime) -> str:
        """Tool B: reserve stock for an order. Fails the first time it runs."""
        nonlocal reserve_calls
        operation_id = f"reserve:{order_id}"
        with lock:
            reserve_calls += 1
            first = reserve_calls == 1
        started(runtime, "reserve_stock", operation_id)
        if first:
            log.wait_for_tool_a()
            raise TransientToolError("stock service unavailable")
        write(runtime, "reserve_stock", operation_id)
        return f"reserved {order_id}"

    @tool
    def always_fails(quantity: int, runtime: ToolRuntime) -> str:
        """T1 only: fails on every valid call."""
        started(runtime, "always_fails")
        raise TransientToolError("stock service unavailable")

    return charge_card, reserve_stock, always_fails
