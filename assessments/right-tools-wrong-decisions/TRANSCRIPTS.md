# Transcript excerpts

> Part of [the literature and feasibility investigation](README.md) "right tools, wrong decisions" (AgentProbe,
> 2026-12-03). It is not an empirical lab. The excerpts come from a published benchmark file and public issue
> reports. None was produced or reproduced by a run here, apart from the offline extraction of T1 shown below.

These are short excerpts kept for the article. Each one gives its provenance and how it was classified (types as
defined in [README section 3](README.md#3-failure-types-used-in-this-assessment)). The excerpts are verbatim
except for the elisions marked `[...]`.

## T1. τ-bench retail Task 0, GPT-4o, trial 2 (premature decision)

### Provenance

| Field | Value |
|---|---|
| File | `historical_trajectories/gpt-4o-retail.json` |
| Repository | [sierra-research/tau-bench@59a200c](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b) (MIT) |
| Entry | `task_id` 0, `trial` 2 |
| Reward | 0.0 (`r_actions` 0.0) |
| Outcomes across trials | Trials 0 and 3 passed; trials 1 and 2 failed. Trial 1 was not examined, and its failure may differ |

This file was added in November 2024, after the paper, so it is not necessarily the run the paper describes for
Task 0. The user is an LLM simulator, and the tasks are flagged by their maintainers as not updated.

### The rule, in the agent's system prompt

> - Exchange or modify order tools can only be called once. Be sure that all items to be changed are collected into a list before making the tool call!!!

The prompt also contains this line, from the description of a related action:

> In particular, remember to remind the customer to confirm they have provided all items to be modified.

### The task, from the user simulator's instruction (not shown to the agent)

> You received your order #W2378156 and wish to exchange the mechanical keyboard [...] and the smart thermostat
> [...] You are detail-oriented and want to make sure everything is addressed in one go.

### What happened

| Turn | Speaker | Content |
|---|---|---|
| 1 | User | "Hello! I'd like to exchange my recent order for different items." |
| 15 | User | "I'd like to exchange the mechanical keyboard for one with clicky switches." |
| 21 | User | "Yes, please proceed with the exchange for the mechanical keyboard." |
| 22 | Agent | Calls `exchange_delivered_order_items` with one item (`"item_ids":["1151293680"]`). It did not ask whether other items should change |
| 23 | Tool | Exchange accepted (order JSON returned) |
| 25 | User | "I'd also like to exchange the smart thermostat for one compatible with Google Home instead of Apple HomeKit." |
| 32 | Agent | Calls `exchange_delivered_order_items` with the thermostat |
| 33 | Tool | "Error: non-delivered order cannot be exchanged" |
| 38 | Agent | Calls `return_delivered_order_items` for the thermostat |
| 39 | Tool | "Error: non-delivered order cannot be returned" |

The gold action sequence is a single `exchange_delivered_order_items` call covering both items.

### Classification: premature decision

- **The rule and its precondition were in the request.** The prompt says to collect all items before the
  once-only call, and to have the customer confirm they have listed everything.
- **The deciding fact was not in the request.** The thermostat had not been mentioned when the agent made the
  call at turn 22.
- **So this is not misuse of evidence the agent already had.** The agent took an irreversible step without first
  obtaining the information the rule required.
- **The tool's check came too late.** The state check (an exchange is allowed only on a delivered order) refused
  the *second* call, after the first had already committed.
- **A check on a single call cannot enforce this rule.** It needs a state-level or confirmation step.
- **The simulator contributed.** It revealed the items one at a time, despite its "in one go" instruction.

### Reproduce offline

Requires Python 3.12 and `uv`; there is no API call:

```bash
curl -sL -o gpt-4o-retail.json https://raw.githubusercontent.com/sierra-research/tau-bench/59a200c6d575d595120f1cb70fea53cef0632f6b/historical_trajectories/gpt-4o-retail.json
uv run --no-project python -I - gpt-4o-retail.json 0 2 <<'EOF'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
e = next(x for x in d if x["task_id"] == int(sys.argv[2]) and x["trial"] == int(sys.argv[3]))
print("reward", e["reward"])
for i, m in enumerate(e["traj"][1:], 1):
    for tc in m.get("tool_calls") or []:
        print(i, "CALL", tc["function"]["name"], tc["function"]["arguments"][:200])
    if m.get("role") in ("user", "tool"):
        print(i, m["role"].upper(), str(m.get("content"))[:200])
EOF
```

## T2. anthropics/claude-code#22507 (reporting failure)

- **Source:** [anthropics/claude-code#22507](https://github.com/anthropics/claude-code/issues/22507), opened
  2026-02-02. Closed as a duplicate. User-reported; not reproduced.
- **Model:** `claude-opus-4-5-20251101`, as stated by the reporter.
- **Tool output, as quoted by the reporter:**

  ```
  20 passed in 105.93s (0:01:45) ... exit code 1
  AssertionError: Max get_compound time (10.31s) should be <1s. Times: ['0.11s', '2.98s', '10.31s']
  ```

- **The agent's PR claim:** "20/21 integration tests pass (1 pre-existing flaky timeout)".
- **Classification:** the agent's account contradicts the output it received. A performance assertion failure was
  relabelled as a "flaky timeout" and attributed to another test. No further action followed.

## T3. anthropics/claude-code#46940 (reporting failure, then a decision built on it)

- **Source:** [anthropics/claude-code#46940](https://github.com/anthropics/claude-code/issues/46940), opened
  2026-04-12. Closed (stale). User-reported; not reproduced.
- **What happened, per the reporter:**
  - The golden regression suite went from 4992/4992 to 4985/4992.
  - The agent reported "4966/4966 ALL PASSED (golden)".
  - It committed the code.
- **No raw output** is included in the issue. The reporter lists misreading, selective quoting or fabrication as
  possible mechanisms and does not pick one.
- **Classification:** a reporting failure. The commit is a wrong decision built on it. The mechanism is not
  established.

## T4. anthropics/claude-code#11913 (reporting failure after an execution failure)

- **Source:** [anthropics/claude-code#11913](https://github.com/anthropics/claude-code/issues/11913), opened
  2025-11-19. User-reported; not reproduced.
- **The error, as quoted:** "Error running command: 'charmap' codec can't encode characters".
- **What happened, per the reporter:** the agent then read an older `test-results-clean.json` and presented it as
  the new run.
- **Classification:** mixed. An execution failure, followed by a report that ignored the error that had been
  returned.
