"""retrylab run | verify | show"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import report
from .guard import offline
from .scenarios import SCENARIOS, count, run_once

EVIDENCE = Path(__file__).resolve().parents[2] / "evidence"


def format_event(event: dict) -> str:
    where = " ".join(str(event[k]) for k in ("node_name", "tool_name") if k in event)
    detail = " ".join(f"{k}={event[k]}" for k in ("node_execution", "node_attempt", "operation_id", "outcome",
                                                  "channels", "next_nodes", "pending_writes") if k in event)
    return f"{event['sequence']:>3}  {event['event_type']:<23} {where:<26} {detail}".rstrip()


def verify(evidence: Path, runs: int) -> list[str]:
    """Rerun everything and compare with the committed evidence. Returns the problems found."""
    committed = json.loads((evidence / "summary.json").read_text(encoding="utf-8"))
    fresh, _ = report.run_all(runs)
    problems = []
    if fresh["packages"] != committed["packages"]:
        problems.append(f"packages differ: {fresh['packages']}")
    if fresh["scenarios"].keys() != committed["scenarios"].keys():
        problems.append("scenario list differs")

    def shape(entry):  # everything except how many runs were made
        return entry["config"], sorted(json.dumps({k: v for k, v in o.items() if k != "runs"}, sort_keys=True)
                                       for o in entry["observations"])

    for scenario_id, entry in committed["scenarios"].items():
        if scenario_id in fresh["scenarios"] and shape(fresh["scenarios"][scenario_id]) != shape(entry):
            problems.append(f"{scenario_id}: observations differ")
        lines = (evidence / "traces" / report.trace_file(scenario_id)).read_text(encoding="utf-8").splitlines()
        events = [e for e in map(json.loads, lines) if e["scenario"] == scenario_id]
        counts = count(events)
        if not any(all(o[k] == v for k, v in counts.items()) for o in entry["observations"]):
            problems.append(f"{scenario_id}: committed trace does not match the committed summary")
    if (evidence / "RESULTS.md").read_text(encoding="utf-8") != report.results_markdown(committed):
        problems.append("RESULTS.md was not generated from summary.json")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(prog="retrylab", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run every scenario and write the evidence")
    run.add_argument("--runs", type=int, default=20)
    run.add_argument("--out", type=Path, default=EVIDENCE)
    check = commands.add_parser("verify", help="rerun every scenario and compare with the committed evidence")
    check.add_argument("--runs", type=int, default=20)
    show = commands.add_parser("show", help="run one scenario once and print its trace")
    show.add_argument("scenario", choices=list(SCENARIOS))
    args = parser.parse_args()

    if args.command == "run":
        summary, traces = report.run_all(args.runs)
        report.write(args.out, summary, traces)
        varied = [k for k, v in summary["scenarios"].items() if not v["consistent"]]
        print(f"{len(SCENARIOS)} scenarios x {args.runs} runs; varied between runs: {varied or 'none'}")
    elif args.command == "verify":
        if problems := verify(EVIDENCE, args.runs):
            sys.exit("\n".join(problems))
        print(f"evidence reproduced: {len(SCENARIOS)} scenarios x {args.runs} runs")
    else:
        with offline():
            observed, events = run_once(SCENARIOS[args.scenario])
        print("\n".join(map(format_event, events)))
        print(json.dumps(observed, indent=2))
