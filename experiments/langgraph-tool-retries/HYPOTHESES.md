# Experiment design and predictions

Committed before the harness and before any recorded result. The predictions come from reading the installed
source and [issue #9622](https://github.com/langchain-ai/langgraph/issues/9622), and from one throwaway probe of the
four T2/T3 topology and recovery combinations. They are predictions to check, not blind guesses. This file is not
edited to match the results; differences are reported in the README.

## Shared setup

Two fake business tools, called through the real `ToolNode`:

- **Tool A, `charge_card`**: commits one row to a SQLite ledger and returns.
- **Tool B, `reserve_stock`**: raises `TransientToolError` the first time its body runs. On later calls it commits
  one row and returns.

Tool B may not raise until Tool A is finished. With one `ToolNode`, "finished" means A's tool run has ended. With
sibling nodes, it means the checkpointer has saved A's node output, because only a saved output can survive a
failure. A wait that times out invalidates the run instead of counting as a fault.

Controlled in every scenario: package versions, tools, first failure, sync execution, no model. `RetryPolicy`, where
used, has two total attempts, no delay, no jitter and an explicit `retry_on`. T2, T3 and T4 also fix the
checkpointer (`SqliteSaver`) and `durability="sync"`.

## T1: is a tool error converted, or does it reach the retry policy?

Twelve cells: `handle_tool_errors` left at its default, `True`, or `False`; invalid arguments or an exception
raised by a valid call; with and without a policy. `retry_on` includes both exception types, so a cell without a
retry cannot be explained by an ineligible exception. The tool fails on every call.

| `handle_tool_errors` | Invalid arguments | Execution exception |
|---|---|---|
| default | error `ToolMessage`; 1 node execution even with a policy | escapes; 2 node executions with a policy |
| `True` | error `ToolMessage`; 1 node execution even with a policy | error `ToolMessage`; 1 node execution even with a policy |
| `False` | escapes; 2 with a policy; tool body never entered | escapes; 2 node executions with a policy |

## T2: one `ToolNode`, two calls, one fails

| Cell | Setting | Prediction |
|---|---|---|
| T2-A | errors propagate, no policy | A runs once, its effect stays, the graph fails |
| T2-B | errors propagate, policy | the whole node runs again: A twice, B twice, two charges |
| T2-C | errors converted, same policy | no retry: A once, B once, graph completes, stock never reserved |

## T3: topology and recovery mechanism, separated

The same operations and first failure in a 2x2, so that a difference can be assigned to one factor:

| | Node `RetryPolicy` | Failure, then `invoke(None)` |
|---|---|---|
| **One `ToolNode`** | T2-B: A runs twice | T3-B: A runs twice |
| **Sibling nodes** | T3-C: A runs once | T3-A: A runs once |

Prediction: the node boundary decides whether A runs again, and the recovery mechanism does not. After the failure,
A's output should appear among the pending writes for sibling nodes and be absent for the single `ToolNode`.

T3-D is a control: the T3-A failure followed by the *same input submitted again* on the same thread instead of
`None`. Prediction: both nodes run again and A charges twice. What happens to A's already saved message is not
predicted.

## T4: repeated execution versus repeated effect

T2-B again, changing only the ledger table. T4-A has no uniqueness constraint. T4-B has a unique index on an
operation key derived from the order ID. Prediction: A runs twice and attempts two writes in both. T4-A commits two
charges; T4-B commits one and deduplicates one.

## Not covered by design

Async execution, process crashes, timeouts after a commit, other LangGraph versions, model-initiated repeat calls,
and any store other than local SQLite.
