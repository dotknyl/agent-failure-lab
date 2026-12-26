# Evidence summary for the article

For whoever revises the article on LangGraph tool retries. Every number here comes from the generated evidence at commit
[`fa0bc6b`](https://github.com/dotknyl/agent-failure-lab/tree/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries).

## Sources to import

One URL per line, pinned to the commit. Each file is under 20,000 characters, so an importer that keeps 20,000 per
source reads it whole. `evidence/summary.json` is longer than that (33,063) and would be cut before the T3 and T4
results, so it is left out on purpose.

```text
https://github.com/dotknyl/agent-failure-lab/blob/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries/README.md
https://github.com/dotknyl/agent-failure-lab/blob/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries/evidence/RESULTS.md
https://github.com/dotknyl/agent-failure-lab/blob/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries/evidence/traces/T2-B.jsonl
https://github.com/dotknyl/agent-failure-lab/blob/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries/evidence/traces/T3-A.jsonl
https://github.com/dotknyl/agent-failure-lab/blob/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries/evidence/traces/T3-B.jsonl
https://github.com/dotknyl/agent-failure-lab/blob/fa0bc6b4e85c3498bccb1be162863e92b9d8079f/experiments/langgraph-tool-retries/evidence/traces/T4-B.jsonl
```

## Conditions that apply to every finding

- `langgraph` 1.3.6, `langgraph-prebuilt` 1.2.0, `langgraph-checkpoint` 4.4.2, `langgraph-checkpoint-sqlite` 3.2.0,
  `langchain-core` 1.9.6, Python 3.12.16.
- Sync execution, one process, fake tools, no model.
- 20 runs per scenario with identical observations. This shows determinism, not a production failure rate.
- Tool A (`charge_card`) succeeds and is finished before Tool B (`reserve_stock`) fails. B fails only the first time.
- `RetryPolicy`: two total attempts, no delay, no jitter, explicit `retry_on` covering the injected errors.

## Findings

### 1. A `ToolNode` retry runs the successful tool again (T2-B)

- **Configuration:** one `ToolNode`, two calls, `handle_tool_errors=False`, `RetryPolicy`.
- **Observed:** 2 node executions; A started 2 times, B 2 times; 2 charges committed; graph completed.
- **Supported claim:** "In our test, retrying a `ToolNode` ran both of its tool calls again, including the one that had
  already succeeded, and charged the card twice."
- **Limits:** a commenter on [LangGraph issue #9622](https://github.com/langchain-ai/langgraph/issues/9622) measured
  the same behaviour earlier on 1.2.20. Do not present it as a first discovery.
- **Evidence:** `evidence/traces/T2-B.jsonl`, sequence 8 and 19 (the two charges); `evidence/RESULTS.md`.

### 2. Checkpoint continuation does not protect a finished call inside one `ToolNode` (T3-B)

- **Configuration:** one `ToolNode`, no retry policy, `SqliteSaver`, `durability="sync"`, then `invoke(None)`.
- **Observed:** A started 2 times; 2 charges committed. After the failure the only pending write was the error.
- **Supported claim:** "Adding a checkpointer did not help here. The checkpoint held no result for the successful
  call, so continuing ran it again."
- **Limits:** sync only; the process was not restarted. An independent [verification package](https://github.com/DQNeoLab/langchain/blob/ca81bb2daa0cffa97530039901bc5bae81014e16/neo-lab-evidence/langgraph-9622/README.md)
  reported the same for batched calls resumed in a new process on 1.2.22.
- **Evidence:** `evidence/traces/T3-B.jsonl`, event `checkpoint_inspected`.

### 3. One node per tool keeps the finished call from running again (T3-A, T3-C)

- **Configuration:** sibling nodes, one tool each; continuation with `invoke(None)` (T3-A) or `RetryPolicy` (T3-C).
- **Observed:** in both, A started once, B twice, 1 charge committed. In T3-A, A's output was among the pending writes.
- **Supported claim:** "When the charge node's output was saved before the other tool failed, the node boundary, not
  the recovery mechanism, decided whether the charge ran again."
- **Limits:** a failure while A is still running was not tested. Separate nodes do not protect a tool that commits and
  then fails itself. Isolating each call with `Send` had already been measured in issue #9622 (1.2.20) and in the
  [verification package](https://github.com/DQNeoLab/langchain/blob/ca81bb2daa0cffa97530039901bc5bae81014e16/neo-lab-evidence/langgraph-9622/README.md) (1.2.22). This Lab used separately named sibling nodes, not `Send`.
- **Evidence:** `evidence/traces/T3-A.jsonl`, sequence 12, 17 and 19; `evidence/RESULTS.md`, rows T3-A and T3-C.

### 4. A converted error is not retried (T1, T2-C)

- **Configuration:** `handle_tool_errors=True` with `RetryPolicy`; also the default handler with invalid arguments.
- **Observed:** 1 node execution. The error came back as a `ToolMessage` with status `error`. In T2-C the graph
  completed with 1 charge and no stock reservation.
- **Supported claim:** "Once `ToolNode` turns an error into a message, the node has succeeded and its retry policy
  never runs."
- **Limits:** no model was present. In an agent loop a model could react to the message with a new call.
- **Evidence:** `evidence/RESULTS.md`, T1 table and row T2-C.

### 5. Invalid arguments never reach the tool body (T1)

- **Configuration:** a string passed for an integer argument, under all three handler settings.
- **Observed:** 0 entries into the tool body in all six cells, although LangChain reported a tool start each time. With
  `handle_tool_errors=False` and an eligible policy there were 2 dispatches and still 0 entries.
- **Supported claim:** "A tool start in a trace does not prove that the tool's code ran."
- **Limits:** measured with LangChain callbacks, not with any tracing product.
- **Evidence:** `evidence/RESULTS.md`, T1 table.

### 6. A unique key prevents the second effect, not the second execution (T4-A, T4-B)

- **Configuration:** T2-B with a plain insert (T4-A) or a unique index on `charge:{order_id}` (T4-B).
- **Observed:** A started 2 times and attempted 2 writes in both. Charges committed: 2 without the key, 1 with it.
- **Supported claim:** "Idempotency did not stop the tool from running twice. It stopped the second charge."
- **Limits:** one local SQLite database. This does not show exactly-once behaviour in a distributed system. The
  [verification package](https://github.com/DQNeoLab/langchain/blob/ca81bb2daa0cffa97530039901bc5bae81014e16/neo-lab-evidence/langgraph-9622/README.md) on 1.2.22 had already shown business-side deduplication.
- **Evidence:** `evidence/traces/T4-B.jsonl`, event `write_deduplicated`; `evidence/RESULTS.md`, rows T4-A and T4-B.

### 7. Sending the input again is not a continuation (T3-D)

- **Configuration:** the T3-A failure, then the same input on the same thread instead of `None`.
- **Observed:** both nodes ran again; 2 charges committed; the final state held one charge message.
- **Supported claim:** "Resubmitting the input re-ran the completed node, and the final messages showed only one of the
  two charges."
- **Limits:** one input shape, with a fixed message ID. Which of the two runs produced the remaining message was not
  recorded.
- **Evidence:** `evidence/RESULTS.md`, row T3-D, for the counts; `evidence/summary.json`, `T3-D`, `tool_messages`, for the
  single message (not in the import list); `README.md`, "Single ToolNode versus separate graph nodes".

## Do not claim

- Anything about async execution, timeouts, process crashes or other LangGraph versions.
- That LangGraph's documentation describes the `ToolNode` behaviour above. It says a node is
  ["a checkpoint and retry boundary"](https://docs.langchain.com/oss/python/langgraph/graph-api) and that a retry re-runs
  the whole node. What that means for several calls in one `ToolNode` is our measurement and reading of the source.
- That the T2 to T4 results used default error handling. They used `handle_tool_errors=False` unless stated. The default
  also lets execution errors escape (T1).
- That separate nodes or a unique key give exactly-once execution.
