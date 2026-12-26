# LangGraph Tool Retries: What Actually Runs Again When One Tool Fails?

## Research question

An agent asks for two tool calls. One charges a card and succeeds. The other reserves stock and fails. When
LangGraph recovers, is the card charged again?

This Lab counts what executes under each recovery mechanism: error conversion in `ToolNode`, a node `RetryPolicy`,
and continuation from a checkpoint. It uses the real LangGraph runtime, fake business tools and a SQLite ledger.
No model is involved.

## Key findings

Measured on `langgraph` 1.3.6 and `langgraph-prebuilt` 1.2.0, sync execution, 20 runs per scenario:

1. **Retrying a `ToolNode` ran every tool call in it again.** The successful charge ran twice and was committed
   twice (T2-B).
2. **Continuing from a checkpoint did the same.** After `invoke(None)`, a single `ToolNode` ran the charge again
   (T3-B). A checkpointer alone did not protect a completed tool call.
3. **Putting each tool in its own node prevented it under both mechanisms.** The charge ran once with a retry (T3-C)
   and once with a continuation (T3-A). In these runs the charge node's output was saved before the other tool failed.
   Under that condition the node boundary decided the result, not the recovery mechanism.
4. **A converted error is never retried.** With `handle_tool_errors=True` the policy did nothing: the graph completed
   although the stock was never reserved (T2-C).
5. **A unique operation key stopped the second charge, not the second execution.** The tool still ran twice and
   attempted two writes; the ledger kept one (T4-B).

## Results at a glance

Tool A is `charge_card`, which always succeeds. Tool B is `reserve_stock`, which fails the first time it runs.
"Starts" counts entries into the tool body. "Propagate" means `handle_tool_errors=False`. The default setting also
lets errors raised by the tool itself escape (see [T1](#tool-error-handling)), so those rows are relevant to it too.

| ID | Topology | Tool errors | Recovery | Node executions | A starts | B starts | Charge writes attempted | Charges committed | Outcome |
|---|---|---|---|---|---:|---:|---:|---:|---|
| T2-A | one ToolNode | propagate | none | `tools` 1 | 1 | 1 | 1 | 1 | `TransientToolError` escapes |
| T2-B | one ToolNode | propagate | `RetryPolicy` | `tools` 2 | 2 | 2 | 2 | 2 | completed |
| T2-C | one ToolNode | converted | `RetryPolicy` | `tools` 1 | 1 | 1 | 1 | 1 | completed, stock never reserved |
| T3-A | sibling nodes | propagate | `invoke(None)` | `charge_node` 1, `stock_node` 2 | 1 | 2 | 1 | 1 | completed |
| T3-B | one ToolNode | propagate | `invoke(None)` | `tools` 2 | 2 | 2 | 2 | 2 | completed |
| T3-C | sibling nodes | propagate | `RetryPolicy` | `charge_node` 1, `stock_node` 2 | 1 | 2 | 1 | 1 | completed |
| T3-D | sibling nodes | propagate | same input again | `charge_node` 2, `stock_node` 2 | 2 | 2 | 2 | 2 | completed |
| T4-A | one ToolNode | propagate | `RetryPolicy` | `tools` 2 | 2 | 2 | 2 | 2 | completed |
| T4-B | one ToolNode, unique key | propagate | `RetryPolicy` | `tools` 2 | 2 | 2 | 2 | 1 | completed |

T2-B, T3-B, T3-C and T3-A form a 2x2 with the same operations and the same first failure:

| Charge executions | Node `RetryPolicy` | `invoke(None)` after the failure |
|---|---:|---:|
| Both tools in one `ToolNode` | 2 (T2-B) | 2 (T3-B) |
| One node per tool | 1 (T3-C) | 1 (T3-A) |

Every scenario gave the same observations in all 20 runs. That shows the setup is deterministic. It says nothing
about failure rates in production.

## Experimental setup

- **Execution.** Tools run through `ToolNode` in a compiled `StateGraph`. The input is a fixed `AIMessage` with the
  tool calls, so no model can request more.
- **Ordering.** B cannot fail until A is finished. In a single `ToolNode` that means A's tool run has ended. With
  sibling nodes it means the checkpointer has saved A's node output. A wait that times out invalidates the run.
- **Retry.** `RetryPolicy(max_attempts=2, initial_interval=0, jitter=False)` with an explicit `retry_on` that includes
  every injected error.
- **Persistence.** `SqliteSaver` with `durability="sync"`. The checkpoint file is reopened and the graph recompiled
  before a continuation. The business ledger is a separate SQLite file.
- **Counting.** LangChain callbacks report node starts and tool dispatches. The tool body reports its own start and
  its writes. A `SqliteSaver` subclass reports a write after the real save returns. Nothing wraps or re-invokes a
  tool, and no count is inferred from the final state.

The design and predictions were [committed before the harness](HYPOTHESES.md), after reading the source and one
throwaway probe. All of the predictions held.

## Tool error handling

T1 uses one tool that fails on every call. `retry_on` covers both error types, so a missing retry cannot be blamed on
an ineligible exception.

| `handle_tool_errors` | Failure | Retry policy | Node executions | Dispatches | Tool body entered | Result |
|---|---|---|---:|---:|---:|---|
| default | invalid arguments | none | 1 | 1 | 0 | completes with a `ToolMessage`, status `error` |
| default | invalid arguments | 2 attempts | 1 | 1 | 0 | completes with a `ToolMessage`, status `error` |
| default | execution exception | none | 1 | 1 | 1 | `TransientToolError` escapes |
| default | execution exception | 2 attempts | 2 | 2 | 2 | `TransientToolError` escapes |
| `True` | invalid arguments | none | 1 | 1 | 0 | completes with a `ToolMessage`, status `error` |
| `True` | invalid arguments | 2 attempts | 1 | 1 | 0 | completes with a `ToolMessage`, status `error` |
| `True` | execution exception | none | 1 | 1 | 1 | completes with a `ToolMessage`, status `error` |
| `True` | execution exception | 2 attempts | 1 | 1 | 1 | completes with a `ToolMessage`, status `error` |
| `False` | invalid arguments | none | 1 | 1 | 0 | `ToolInvocationError` escapes |
| `False` | invalid arguments | 2 attempts | 2 | 2 | 0 | `ToolInvocationError` escapes |
| `False` | execution exception | none | 1 | 1 | 1 | `TransientToolError` escapes |
| `False` | execution exception | 2 attempts | 2 | 2 | 2 | `TransientToolError` escapes |

**Documented.** By default `ToolNode` turns invalid arguments into a message for the model and re-raises errors from
the tool itself ([source][default-handler]).

**Observed.** A retry happened only when an exception left the node. An error returned as a `ToolMessage` is a
successful node execution as far as the runtime is concerned, so the policy has nothing to act on.

Two details matter when you read your own traces:

- LangChain's `on_tool_start` fires before arguments are validated. For invalid arguments it reported a dispatch
  while the tool body was never entered. Counting tool starts from callbacks overstates executions.
- With `handle_tool_errors=False` and an eligible `retry_on`, invalid arguments are retried too. The second attempt
  sends the same arguments and fails the same way.

T2-C shows the cost of conversion when no model follows. The graph completes, the charge stands, and the only sign
that the reservation failed is `status="error"` on one message.

## Single ToolNode versus separate graph nodes

After B failed, the checkpoint held different things:

| | Next node to run | Pending writes |
|---|---|---|
| Sibling nodes (T3-A) | `stock_node` | `charge_node:charge_messages`, `stock_node:__error__` |
| One `ToolNode` (T3-B) | `tools` | `tools:__error__` |

**Documented.** LangGraph saves the writes of nodes that completed in a super-step where another node failed, and
does not run those nodes again on resume ([checkpointers][docs-checkpointers]). A retry re-runs the entire node
function ([fault tolerance][docs-fault]). The [graph API page][docs-graph] calls a node "a checkpoint and retry
boundary" and says a plain function inside a node re-runs whenever the node does. None of these pages mentions
`ToolNode`. This Lab measures what the rule means when one `ToolNode` holds several calls.

**Interpretation.** The saved unit is a node's output. `ToolNode` runs its calls with
[`executor.map`][toolnode-map] and returns one combined result. If one call raises, there is no node output, and the
result of the call that succeeded is lost with it. The [retry loop][retry-loop] invokes that whole node again; so
does a continuation, because [only finished tasks get their saved writes back][reapply].

The two recovery mechanisms still differ in other ways. A retry happens inside one `invoke`, and the caller never
sees the error. A continuation needs a checkpointer, a caller that catches the error, and a second `invoke`.
LangGraph's `node_attempt` counter reached 2 during a retry but was 1 again after a continuation, so it cannot tell
a tool that it has run before.

**Continue with `None`, not with the input.** T3-D sent the same input again on the failed thread instead of `None`.
Both nodes ran again and the card was charged twice. The final state contained one charge message, so the message
history showed only one of the two charges.

## Duplicate writes and idempotency

T4 repeats T2-B and changes only the ledger table.

| | A starts | Writes attempted | Charges committed | Deduplicated | Distinct charge operations |
|---|---:|---:|---:|---:|---:|
| T4-A, plain insert | 2 | 2 | 2 | 0 | 1 |
| T4-B, unique operation key | 2 | 2 | 1 | 1 | 1 |

The key is `charge:{order_id}`. It comes from business input, so it is the same on every attempt. A key generated
inside the tool would differ each time and deduplicate nothing.

This is one local database with the key and the effect in the same insert. It does not show exactly-once behaviour
for a payment provider or any other remote system. There, the provider has to honour the key.

## Execution traces

One `ToolNode` with a retry, shortened from [`T2-B.jsonl`](evidence/traces/T2-B.jsonl). The numbers are the
recorded sequence:

```text
  2  node_started       tools          execution 1
  4  tool_started       charge_card    node_attempt 1
  8  write_committed    charge_card    charge:order-1
 10  tool_failed        reserve_stock  TransientToolError
 11  node_failed        tools
 12  node_started       tools          execution 2
 14  tool_started       charge_card    node_attempt 2
 19  write_committed    charge_card    charge:order-1      <- second charge
 21  write_committed    reserve_stock  reserve:order-1
 25  invocation_completed
```

Sibling nodes with a continuation, shortened from [`T3-A.jsonl`](evidence/traces/T3-A.jsonl):

```text
  2  node_started            charge_node
  3  node_started            stock_node
  9  write_committed         charge_card    charge:order-1
 12  checkpoint_write_saved  charge_node    <- this output survives
 13  tool_failed             reserve_stock  TransientToolError
 16  invocation_failed
 18  continuation_started                   invoke(None)
 19  node_started            stock_node     <- charge_node does not start again
 23  write_committed         reserve_stock  reserve:order-1
 27  invocation_completed
```

The order of events that overlap can change between runs. The counts do not.

## Reproduction instructions

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the locked packages. After installation
nothing uses the network.

```bash
cd experiments/langgraph-tool-retries
uv sync --locked
uv run python examples/minimal.py   # the duplicate charge in one short file, without the harness
uv run retrylab show T3-A           # run one scenario and print its trace
uv run retrylab verify              # rerun all 21 scenarios 20 times and compare with evidence/
uv run pytest
uv run retrylab run                 # regenerate evidence/
```

| File | Content |
|---|---|
| [`evidence/summary.json`](evidence/summary.json) | Configuration and observations for every scenario, with package versions |
| [`evidence/RESULTS.md`](evidence/RESULTS.md) | The result tables, generated from the summary |
| [`evidence/traces/`](evidence/traces/) | The first run of each scenario, one event per line |
| [`EVIDENCE_SUMMARY.md`](EVIDENCE_SUMMARY.md) | Each finding with its configuration, limits and evidence, for citing |
| [`src/retrylab/scenarios.py`](src/retrylab/scenarios.py) | The matrix and the graphs |

Tested versions: `langgraph` 1.3.6, `langgraph-prebuilt` 1.2.0, `langgraph-checkpoint` 4.4.2,
`langgraph-checkpoint-sqlite` 3.2.0, `langchain-core` 1.9.6, `pytest` 9.2.0. The committed evidence was generated with
Python 3.12.16 on Windows. [`uv.lock`](uv.lock) pins the rest.

## Limitations

- **Sync only.** Async `ToolNode` uses [`asyncio.gather`][toolnode-gather], and a call that is still running when
  another fails may end differently. Not tested.
- **A always finishes first.** What happens when B fails while A is still running was not tested. A's charge could
  then be committed before its node output is saved.
- **No process crash.** Continuation reopened the checkpoint file in the same process.
- **No model.** In an agent loop, a model that reads an error message may call the tool again. That would be a new
  tool call, not a retry, and it is not measured here.
- **One version set**, `durability="sync"` and one kind of injected exception for execution errors.
- Separate nodes protect a completed sibling. They do not protect a tool that commits and then fails itself.

## Prior work

Repeated execution in a batched `ToolNode` had already been measured. In
[LangGraph issue #9622][issue], one [comment][issue-comment] counts a successful tool running twice under
`RetryPolicy` on 1.2.20 and once when each call gets its own task through `Send`. A later
[verification package][dqneo] on 1.2.22 adds async execution, resume in a new process and deduplication.

This Lab adds the error-conversion matrix, the difference between dispatch and execution, the saved checkpoint
writes next to the execution counts, and evidence on 1.3.6 that CI regenerates.

One article with a closely related title,
[One Tool Failed. What Happened to the Other Four?](https://pub.towardsai.net/one-tool-failed-what-happened-to-the-other-four-7e1d56e28af1),
could not be opened (HTTP 403), so its content is not reflected here.

## References

Source links point to the commits of the tested releases. The installed files were compared with them and match.

- [Fault tolerance][docs-fault], [checkpointers][docs-checkpointers], [graph API][docs-graph] and
  [`ToolNode` reference](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode), read 2026-12-26
- `ToolNode`: [default error handler][default-handler], [error conversion][conversion],
  [sync execution][toolnode-map], [async execution][toolnode-gather]
- Runtime: [retry loop][retry-loop], [saving task writes][commit], [restoring finished tasks][reapply]
- [Issue #9622][issue]
- Related article: [Parallel Tool Calls in AI Agents](https://agentprobe.dev/blog/parallel-tool-calls-in-ai-agents-bounded-concurrency-reliable-fan-in/)

[docs-fault]: https://docs.langchain.com/oss/python/langgraph/fault-tolerance
[docs-checkpointers]: https://docs.langchain.com/oss/python/langgraph/checkpointers
[docs-graph]: https://docs.langchain.com/oss/python/langgraph/graph-api
[default-handler]: https://github.com/langchain-ai/langgraph/blob/452cf7cd7941c826eac700af27374650198dca13/libs/prebuilt/langgraph/prebuilt/tool_node.py#L405-L413
[conversion]: https://github.com/langchain-ai/langgraph/blob/452cf7cd7941c826eac700af27374650198dca13/libs/prebuilt/langgraph/prebuilt/tool_node.py#L1031-L1063
[toolnode-map]: https://github.com/langchain-ai/langgraph/blob/452cf7cd7941c826eac700af27374650198dca13/libs/prebuilt/langgraph/prebuilt/tool_node.py#L861-L868
[toolnode-gather]: https://github.com/langchain-ai/langgraph/blob/452cf7cd7941c826eac700af27374650198dca13/libs/prebuilt/langgraph/prebuilt/tool_node.py#L900
[retry-loop]: https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/pregel/_retry.py#L622-L669
[commit]: https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/pregel/_runner.py#L588-L628
[reapply]: https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/pregel/_loop.py#L875-L888
[issue]: https://github.com/langchain-ai/langgraph/issues/9622
[issue-comment]: https://github.com/langchain-ai/langgraph/issues/9622#issuecomment-6779182738
[dqneo]: https://github.com/DQNeoLab/langchain/blob/ca81bb2daa0cffa97530039901bc5bae81014e16/neo-lab-evidence/langgraph-9622/README.md
