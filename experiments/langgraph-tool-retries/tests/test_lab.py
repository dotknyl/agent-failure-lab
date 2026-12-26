"""Checks on the harness itself, then on the observations the Lab's claims depend on."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from retrylab import observe, report
from retrylab.cli import EVIDENCE
from retrylab.guard import offline
from retrylab.scenarios import SCENARIOS, count, run_once

ROOT = Path(__file__).resolve().parents[1]
CORE = [s for s in SCENARIOS if not s.startswith("T1")]


@pytest.fixture(autouse=True)
def _offline():
    with offline():
        yield


@pytest.fixture(scope="module")
def results():
    with offline():
        return {scenario_id: run_once(scenario) for scenario_id, scenario in SCENARIOS.items()}


def position(events, event_type, **match):
    return next(i for i, e in enumerate(events)
                if e["event_type"] == event_type and all(e.get(k) == v for k, v in match.items()))


# The harness

def test_network_is_blocked():
    with pytest.raises(RuntimeError, match="network"):
        socket.create_connection(("127.0.0.1", 9))


@pytest.mark.parametrize("scenario_id", CORE)
def test_tool_a_is_finished_before_tool_b_fails(results, scenario_id):
    events = results[scenario_id][1]
    failed = position(events, "tool_failed", tool_name="reserve_stock")
    assert position(events, "write_committed", tool_name="charge_card") < failed
    assert position(events, "tool_completed", tool_name="charge_card") < failed
    if SCENARIOS[scenario_id].topology == "sibling nodes":
        assert position(events, "checkpoint_write_saved", node_name="charge_node") < failed


@pytest.mark.parametrize("scenario_id", ["T2-B", "T3-A"])
def test_a_missed_barrier_invalidates_the_run(monkeypatch, scenario_id):
    monkeypatch.setattr(observe, "WAIT_SECONDS", 0.2)
    monkeypatch.setattr(observe.EventLog, "tool_a_finished", property(
        lambda self: type("Never", (), {"wait": lambda s, t: False, "set": lambda s: None})(),
        lambda self, value: None), raising=False)
    with pytest.raises(RuntimeError, match="is invalid"):
        run_once(SCENARIOS[scenario_id])


@pytest.mark.parametrize("scenario_id", CORE)
def test_event_counts_agree_with_the_ledger_and_the_framework(results, scenario_id):
    observed, _ = results[scenario_id]
    assert observed["writes_committed"] == observed["ledger_rows"]
    assert observed["tool_starts"] == observed["tool_dispatches"]
    # The callback-based node count must agree with LangGraph's own attempt counter during an in-run retry.
    if SCENARIOS[scenario_id].retry:
        assert max(observed["tool_start_node_attempts"]["reserve_stock"]) == max(observed["node_executions"].values())


def test_runs_do_not_share_state():
    assert run_once(SCENARIOS["T2-B"])[0] == run_once(SCENARIOS["T2-B"])[0]


# The observations

@pytest.mark.parametrize("scenario_id", [s for s in SCENARIOS if s.startswith("T1")])
def test_t1_only_an_escaped_error_is_retried(results, scenario_id):
    scenario, (observed, _) = SCENARIOS[scenario_id], results[scenario_id]
    escaped = observed["outcome"] != "completed"
    assert observed["node_executions"] == {"tools": 2 if escaped and scenario.retry else 1}
    assert [m["status"] for m in observed["tool_messages"]] == ([] if escaped else ["error"])
    if scenario.fault == "invalid arguments":
        assert observed["tool_starts"] == {}


@pytest.mark.parametrize("scenario_id, a_starts, charges", [
    ("T2-A", 1, 1), ("T2-B", 2, 2), ("T2-C", 1, 1),
    ("T3-A", 1, 1), ("T3-B", 2, 2), ("T3-C", 1, 1), ("T3-D", 2, 2),
    ("T4-A", 2, 2), ("T4-B", 2, 1),
])
def test_tool_a_executions_and_effects(results, scenario_id, a_starts, charges):
    observed, _ = results[scenario_id]
    assert observed["tool_starts"]["charge_card"] == a_starts
    assert observed["writes_attempted"]["charge:order-1"] == a_starts
    assert observed["ledger_rows"]["charge:order-1"] == charges


def test_only_sibling_nodes_leave_a_saved_output_after_the_failure(results):
    assert results["T3-A"][0]["after_first_failure"] == {
        "next_nodes": ["stock_node"], "pending_writes": ["charge_node:charge_messages", "stock_node:__error__"]}
    assert results["T3-B"][0]["after_first_failure"] == {
        "next_nodes": ["tools"], "pending_writes": ["tools:__error__"]}


# The committed evidence and documents

def test_committed_traces_match_the_committed_summary():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    for scenario_id, entry in summary["scenarios"].items():
        lines = (EVIDENCE / "traces" / report.trace_file(scenario_id)).read_text(encoding="utf-8").splitlines()
        counts = count([e for e in map(json.loads, lines) if e["scenario"] == scenario_id])
        assert any(all(o[k] == v for k, v in counts.items()) for o in entry["observations"]), scenario_id


def test_readme_tables_are_the_generated_tables():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert report.main_table(summary) in readme
    assert report.t1_table(summary) in readme


def test_minimal_example():
    done = subprocess.run([sys.executable, str(ROOT / "examples" / "minimal.py")], capture_output=True, text=True,
                          timeout=60, check=True, env={**os.environ, "LANGSMITH_TRACING": "false"})
    assert "['charged', 'reserved']" in done.stdout
    assert "charges made:  2" in done.stdout
