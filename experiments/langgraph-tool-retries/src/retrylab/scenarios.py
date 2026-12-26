"""The experiment matrix and the code that runs one scenario once."""

from __future__ import annotations

import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langgraph.graph import START, StateGraph, add_messages
from langgraph.prebuilt import ToolNode
from langgraph.prebuilt.tool_node import ToolInvocationError
from langgraph.types import RetryPolicy

from .observe import EventLog, ObservedSaver, Observer
from .tools import Ledger, TransientToolError, make_tools


@dataclass(frozen=True)
class Scenario:
    id: str
    handle_tool_errors: Literal["default", True, False] = False
    retry: bool = False
    topology: Literal["one ToolNode", "sibling nodes"] = "one ToolNode"
    after_failure: Literal["stop", "invoke(None)", "same input again"] = "stop"
    unique_key: bool = False
    fault: Literal["B fails once", "invalid arguments", "execution exception"] = "B fails once"

    @property
    def is_t1(self) -> bool:
        return self.id.startswith("T1")


def _t1() -> list[Scenario]:
    return [Scenario(f"T1-{str(handler).lower()}-{short}-{'retry' if retry else 'noretry'}",
                     handle_tool_errors=handler, retry=retry, fault=fault)
            for handler in ("default", True, False)
            for short, fault in (("args", "invalid arguments"), ("exec", "execution exception"))
            for retry in (False, True)]


SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
    *_t1(),
    Scenario("T2-A"),
    Scenario("T2-B", retry=True),
    Scenario("T2-C", retry=True, handle_tool_errors=True),
    Scenario("T3-A", topology="sibling nodes", after_failure="invoke(None)"),
    Scenario("T3-B", after_failure="invoke(None)"),
    Scenario("T3-C", topology="sibling nodes", retry=True),
    Scenario("T3-D", topology="sibling nodes", after_failure="same input again"),
    Scenario("T4-A", retry=True),
    Scenario("T4-B", retry=True, unique_key=True),
]}


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    # Sibling ToolNodes need separate channels: each ToolNode runs every call in the last AI message it reads.
    charge_messages: Annotated[list[AnyMessage], add_messages]
    stock_messages: Annotated[list[AnyMessage], add_messages]


def _request(*calls: tuple[str, dict]) -> AIMessage:
    """A fixed AI message. No model is involved, so nothing can decide to issue further calls."""
    return AIMessage(content="", id="request-" + "-".join(name for name, _ in calls),
                     tool_calls=[{"name": name, "args": args, "id": f"call-{name}"} for name, args in calls])


def _build(scenario: Scenario, tools):
    """Return (uncompiled graph, input, node names)."""
    charge, reserve, always_fails = tools
    options = {} if scenario.handle_tool_errors == "default" else {"handle_tool_errors": scenario.handle_tool_errors}
    policy = RetryPolicy(max_attempts=2, initial_interval=0, jitter=False,
                         retry_on=(TransientToolError, ToolInvocationError)) if scenario.retry else None
    order = {"order_id": "order-1"}
    if scenario.is_t1:
        args = {"quantity": "many" if scenario.fault == "invalid arguments" else 1}
        nodes = {"tools": ("messages", [always_fails], [("always_fails", args)])}
    elif scenario.topology == "one ToolNode":
        nodes = {"tools": ("messages", [charge, reserve], [("charge_card", order), ("reserve_stock", order)])}
    else:
        nodes = {"charge_node": ("charge_messages", [charge], [("charge_card", order)]),
                 "stock_node": ("stock_messages", [reserve], [("reserve_stock", order)])}
    graph = StateGraph(State)
    for name, (channel, node_tools, _) in nodes.items():
        graph.add_node(name, ToolNode(node_tools, messages_key=channel, **options), retry_policy=policy)
        graph.add_edge(START, name)
    return graph, {channel: [_request(*calls)] for channel, _, calls in nodes.values()}, set(nodes)


def run_once(scenario: Scenario, repetition: int = 1) -> tuple[dict, list[dict]]:
    """Run one scenario in fresh storage. Returns (observations, events)."""
    log = EventLog(scenario.id, f"{scenario.id}-r{repetition:02d}")
    with tempfile.TemporaryDirectory(prefix="retrylab-") as tmp:
        ledger = Ledger(Path(tmp) / "ledger.sqlite", unique=scenario.unique_key)
        tools = make_tools(log, ledger)
        graph, graph_input, nodes = _build(scenario, tools)
        siblings = scenario.topology == "sibling nodes"
        observer = Observer(log, nodes, release_on_tool=None if siblings else "charge_card")
        thread = {"configurable": {"thread_id": log.run_id}}

        def invoke(value, event: str) -> tuple[dict | None, Exception | None, dict]:
            # Each invoke opens the checkpoint file and compiles the graph again, so a continuation can only
            # use what was saved to disk.
            with closing(sqlite3.connect(Path(tmp) / "checkpoints.sqlite", check_same_thread=False)) as conn:
                saver = ObservedSaver(conn, log, nodes, release_on_node="charge_node" if siblings else None)
                app = graph.compile(checkpointer=saver)
                log.add(event)
                try:
                    state = app.invoke(value, {**thread, "callbacks": [observer]}, durability="sync")
                except Exception as error:  # recorded below, and checked against the injected faults
                    log.add("invocation_failed", outcome=type(error).__name__)
                    saved = _inspect(app, saver, thread)
                    log.add("checkpoint_inspected", **saved)
                    return None, error, saved
                log.add("invocation_completed")
                return state, None, {}

        state, first_error, saved = invoke(graph_input, "invocation_started")
        final_error = first_error
        if first_error and scenario.after_failure == "invoke(None)":
            state, final_error, _ = invoke(None, "continuation_started")
        elif first_error and scenario.after_failure == "same input again":
            state, final_error, _ = invoke(graph_input, "fresh_input_started")
        rows = ledger.rows()

    if log.invalid:
        raise RuntimeError(f"{log.run_id} is invalid: {log.invalid}")
    for error in (first_error, final_error):
        if error is not None and not isinstance(error, (TransientToolError, ToolInvocationError)):
            raise error
    observed = {
        **count(log.events),
        "ledger_rows": dict(sorted(Counter(rows).items())),
        "after_first_failure": saved or None,
        "first_error": type(first_error).__name__ if first_error else None,
        "outcome": f"raised {type(final_error).__name__}" if final_error else "completed",
        "tool_messages": _tool_messages(state) if state else [],
    }
    return observed, log.events


def _inspect(app, saver, thread) -> dict:
    """What the latest checkpoint holds after a failure, through public APIs only."""
    snapshot = app.get_state(thread)
    names = {task.id: task.name for task in snapshot.tasks}
    pending = saver.get_tuple(thread).pending_writes or []
    return {"next_nodes": sorted(snapshot.next),
            "pending_writes": sorted(f"{names.get(task_id, '?')}:{channel}" for task_id, channel, _ in pending)}


def _tool_messages(state: dict) -> list[dict]:
    return [{"tool": m.name, "status": m.status, "content": m.content}
            for channel in State.__annotations__ for m in state.get(channel, []) if isinstance(m, ToolMessage)]


def count(events: list[dict]) -> dict:
    """Counts taken only from the event log, never inferred from graph output or ledger rows."""
    def by(field: str, event_type: str) -> dict:
        return dict(sorted(Counter(e[field] for e in events if e["event_type"] == event_type).items()))

    attempts: dict[str, list[int]] = {}
    for event in events:
        if event["event_type"] == "tool_started":
            attempts.setdefault(event["tool_name"], []).append(event["node_attempt"])
    return {
        "node_executions": by("node_name", "node_started"),
        "node_failures": by("node_name", "node_failed"),
        "tool_dispatches": by("tool_name", "tool_dispatched"),
        "tool_starts": by("tool_name", "tool_started"),
        "tool_start_node_attempts": dict(sorted(attempts.items())),
        "tool_completions": by("tool_name", "tool_completed"),
        "tool_failures": by("tool_name", "tool_failed"),
        "writes_attempted": by("operation_id", "write_attempted"),
        "writes_committed": by("operation_id", "write_committed"),
        "writes_deduplicated": by("operation_id", "write_deduplicated"),
    }
