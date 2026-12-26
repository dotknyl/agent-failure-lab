"""Aggregate repetitions, and render the generated tables."""

from __future__ import annotations

import json
import os
import platform
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from importlib.metadata import version
from itertools import repeat
from pathlib import Path

from .guard import offline
from .scenarios import SCENARIOS, run_once

PACKAGES = ("langgraph", "langgraph-prebuilt", "langgraph-checkpoint", "langgraph-checkpoint-sqlite",
            "langchain-core", "pytest")


def _repeat(scenario_id: str, runs: int) -> tuple[dict, list[dict]]:
    """Run one scenario ``runs`` times. Returns (summary entry, first-run trace)."""
    scenario = SCENARIOS[scenario_id]
    distinct: Counter[str] = Counter()
    trace: list[dict] = []
    with offline():
        for repetition in range(1, runs + 1):
            observed, events = run_once(scenario, repetition)
            distinct[json.dumps(observed, sort_keys=True)] += 1
            trace = trace or events
    config = asdict(scenario)
    config.pop("id")
    return {"config": config, "consistent": len(distinct) == 1,
            "observations": [{"runs": n, **json.loads(key)} for key, n in distinct.items()]}, trace


def run_all(runs: int) -> tuple[dict, dict[str, list[dict]]]:
    """Run every scenario ``runs`` times. Returns (summary, first-run trace per scenario).

    Scenarios are spread over a few processes to save time. Runs share nothing: each has its own temporary storage.
    """
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        results = dict(zip(SCENARIOS, pool.map(_repeat, SCENARIOS, repeat(runs)), strict=True))
    summary = {"packages": {name: version(name) for name in PACKAGES}, "runs_per_scenario": runs,
               "scenarios": {scenario_id: entry for scenario_id, (entry, _) in results.items()}}
    return summary, {scenario_id: trace for scenario_id, (_, trace) in results.items()}


def environment() -> dict:
    return {"python": platform.python_version(), "os": platform.system(), "sqlite": sqlite3.sqlite_version}


def trace_file(scenario_id: str) -> str:
    return "T1.jsonl" if scenario_id.startswith("T1") else f"{scenario_id}.jsonl"


def write(out: Path, summary: dict, traces: dict[str, list[dict]]) -> None:
    (out / "traces").mkdir(parents=True, exist_ok=True)
    _write(out / "summary.json", json.dumps(summary, indent=2) + "\n")
    _write(out / "environment.json", json.dumps(environment(), indent=2) + "\n")
    _write(out / "RESULTS.md", results_markdown(summary))
    files: dict[str, str] = {}
    for scenario_id, events in traces.items():
        name = trace_file(scenario_id)
        files[name] = files.get(name, "") + "".join(json.dumps(event) + "\n" for event in events)
    for name, text in files.items():
        _write(out / "traces" / name, text)


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def t1_table(summary: dict) -> str:
    rows = ["| `handle_tool_errors` | Failure | Retry policy | Node executions | Dispatches | Tool body entered | Result |",
            "|---|---|---|---:|---:|---:|---|"]
    for scenario_id, config, o in _each(summary, "T1"):
        result = (f"`{o['outcome'].removeprefix('raised ')}` escapes" if o["outcome"] != "completed"
                  else f"completes with a `ToolMessage`, status `{o['tool_messages'][0]['status']}`")
        rows.append(f"| {_handler(config)} | {config['fault']} | {'2 attempts' if config['retry'] else 'none'} "
                    f"| {_n(o['node_executions'])} | {_n(o['tool_dispatches'])} | {_n(o['tool_starts'])} | {result} |")
    return "\n".join(rows)


def main_table(summary: dict) -> str:
    rows = ["| ID | Topology | Tool errors | Recovery | Node executions | A starts | B starts | Charge writes attempted "
            "| Charges committed | Outcome |", "|---|---|---|---|---|---:|---:|---:|---:|---|"]
    for scenario_id, config, o in _each(summary, "T2", "T3", "T4"):
        recovery = "`RetryPolicy`" if config["retry"] else {
            "stop": "none", "invoke(None)": "`invoke(None)`"}.get(config["after_failure"], config["after_failure"])
        nodes = ", ".join(f"`{name}` {n}" for name, n in o["node_executions"].items())
        outcome = "completed" if o["outcome"] == "completed" else f"`{o['outcome'].removeprefix('raised ')}` escapes"
        if "reserve:order-1" not in o["ledger_rows"] and o["outcome"] == "completed":
            outcome += ", stock never reserved"
        rows.append(f"| {scenario_id} | {config['topology']}{', unique key' if config['unique_key'] else ''} "
                    f"| {'converted' if config['handle_tool_errors'] is True else 'propagate'} | {recovery} | {nodes} "
                    f"| {o['tool_starts']['charge_card']} | {o['tool_starts']['reserve_stock']} "
                    f"| {o['writes_attempted']['charge:order-1']} | {o['ledger_rows']['charge:order-1']} | {outcome} |")
    return "\n".join(rows)


def results_markdown(summary: dict) -> str:
    consistent = sum(s["consistent"] for s in summary["scenarios"].values())
    return (f"# Generated results\n\nGenerated by `retrylab run` from `summary.json`. Do not edit.\n\n"
            f"{summary['runs_per_scenario']} runs per scenario; {consistent} of {len(summary['scenarios'])} scenarios "
            f"gave the same observations in every run.\n\n"
            f"## T1: tool error conversion\n\n{t1_table(summary)}\n\n"
            f"## T2 to T4: what ran again\n\nTool A is `charge_card`, Tool B is `reserve_stock`.\n\n"
            f"{main_table(summary)}\n")


def _each(summary: dict, *prefixes: str):
    for scenario_id, entry in summary["scenarios"].items():
        if scenario_id.startswith(prefixes):
            if not entry["consistent"]:
                raise ValueError(f"{scenario_id} varied between runs; report it by hand from summary.json")
            yield scenario_id, entry["config"], entry["observations"][0]


def _n(counts: dict) -> int:
    return sum(counts.values())


def _handler(config: dict) -> str:
    value = config["handle_tool_errors"]
    return value if value == "default" else f"`{value}`"
