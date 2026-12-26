"""Passive observation: an event log, a LangChain callback handler and a checkpointer subclass.

None of these run, wrap or retry a tool. The callback handler receives the start/end/error notifications LangChain
already emits, and the checkpointer calls the real ``SqliteSaver`` first and only then records what was saved.
"""

from __future__ import annotations

import threading
from collections import Counter

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.sqlite import SqliteSaver

WAIT_SECONDS = 10


class BarrierTimeout(Exception):
    """The intended ordering was not reached. The run is invalid; this is never the injected fault."""


class EventLog:
    def __init__(self, scenario: str, run_id: str):
        self.scenario = scenario
        self.run_id = run_id
        self.events: list[dict] = []
        self.invalid: str | None = None
        self.tool_a_finished = threading.Event()
        self._lock = threading.Lock()

    def add(self, event_type: str, **fields) -> None:
        with self._lock:
            self.events.append({"run_id": self.run_id, "scenario": self.scenario, "sequence": len(self.events) + 1,
                                "event_type": event_type, **{k: v for k, v in fields.items() if v is not None}})

    def wait_for_tool_a(self) -> None:
        if not self.tool_a_finished.wait(WAIT_SECONDS):
            self.invalid = f"tool A did not finish within {WAIT_SECONDS}s"
            raise BarrierTimeout(self.invalid)


class Observer(BaseCallbackHandler):
    """Records node executions and tool dispatches.

    ``on_tool_start`` fires before argument validation, so ``tool_dispatched`` does not mean the tool body ran.
    The body itself records ``tool_started``.
    """

    raise_error = True  # an observation failure must break the run, not be logged and ignored
    run_inline = True

    def __init__(self, log: EventLog, nodes: set[str], release_on_tool: str | None):
        self.log = log
        self.nodes = nodes
        self.release_on_tool = release_on_tool
        self._lock = threading.Lock()
        self._executions: Counter[str] = Counter()
        self._node_runs: dict = {}
        self._tool_runs: dict = {}

    def on_chain_start(self, serialized, inputs, *, run_id, name=None, **kwargs):
        if name not in self.nodes:
            return
        with self._lock:
            self._executions[name] += 1
            info = {"node_name": name, "node_execution": self._executions[name]}
            self._node_runs[run_id] = info
        self.log.add("node_started", **info)

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        if info := self._node_runs.get(run_id):
            self.log.add("node_completed", **info)

    def on_chain_error(self, error, *, run_id, **kwargs):
        if info := self._node_runs.get(run_id):
            self.log.add("node_failed", **info, outcome=type(error).__name__)

    def on_tool_start(self, serialized, input_str, *, run_id, parent_run_id=None, tool_call_id=None, **kwargs):
        info = {**self._node_runs[parent_run_id], "tool_name": serialized["name"], "tool_call_id": tool_call_id}
        with self._lock:
            self._tool_runs[run_id] = info
        self.log.add("tool_dispatched", **info)

    def on_tool_end(self, output, *, run_id, **kwargs):
        info = self._tool_runs[run_id]
        self.log.add("tool_completed", **info)
        if info["tool_name"] == self.release_on_tool:
            self.log.tool_a_finished.set()

    def on_tool_error(self, error, *, run_id, **kwargs):
        self.log.add("tool_failed", **self._tool_runs[run_id], outcome=type(error).__name__)


class ObservedSaver(SqliteSaver):
    """``SqliteSaver`` that reports each node write after the real save has returned."""

    def __init__(self, conn, log: EventLog, nodes: set[str], release_on_node: str | None):
        super().__init__(conn)
        self.log = log
        self.nodes = nodes
        self.release_on_node = release_on_node

    def put_writes(self, config, writes, task_id, task_path=""):
        super().put_writes(config, writes, task_id, task_path)
        # Match on the writing node, not the channel: the graph input also writes to the message channels.
        node = task_path.rsplit(", ", 1)[-1]
        if node not in self.nodes:
            return
        channels = [channel for channel, _ in writes]
        self.log.add("checkpoint_write_saved", node_name=node, channels=channels)
        if node == self.release_on_node and "__error__" not in channels:
            self.log.tool_a_finished.set()
