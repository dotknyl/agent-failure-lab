# Agent Failure Lab

[AgentProbe](https://agentprobe.dev/) investigates how AI agents use evidence and make decisions.
This repository contains the experiments and research notes behind the **When AI Agents Fail** series.

## Experiments

### [Context Retention Under Automatic Compaction](https://agentprobe.dev/lab/context-retention-under-automatic-compaction/)

Did compaction remove critical evidence, or did the agent receive it and use it incorrectly?
The pilot covers one focused sanity run and three natural investigations on a single model and
a single synthetic incident. These runs illustrate how to diagnose a failure. They cannot establish a failure rate.

Read the [published Lab reports](https://agentprobe.dev/lab/) or explore the [context-retention experiment](experiments/context-retention/).
You can replay the recordings offline. Running inference again incurs model charges and may produce different results.

- Results and limitations: [`PILOT_SUMMARY.md`](experiments/context-retention/PILOT_SUMMARY.md)
- Diagnosing your own agent: [`DIAGNOSTIC_GUIDE.md`](experiments/context-retention/DIAGNOSTIC_GUIDE.md)
- Methodology: [`README.md`](experiments/context-retention/README.md)
- Recordings: [`runs/`](experiments/context-retention/runs/) (see [`runs/README.md`](experiments/context-retention/runs/README.md))
- Offline replay and tests: [Quick start](experiments/context-retention/README.md#quick-start-offline)

## Research notes

### [Why AI Agents Fail Even When Tool Calls Succeed](https://agentprobe.dev/blog/ai-agent-decision-failures/)

The [feasibility assessment](assessments/right-tools-wrong-decisions/) examines cases where an agent
called the right tools but made a poor decision. The article draws on existing research and recorded examples.
We ran no new experiment for this topic.

## Experiment principles

- Synthetic, coherent fixtures. No production data, internal code, identifiers or metrics.
- Gold answers and rubrics stay outside what the agent can read.
- Offline tests and replay never call a model; live runs need the reader's own key and an explicit budget.
- Mock responses test plumbing only and never appear in results. Negative and inconclusive results are reported.
