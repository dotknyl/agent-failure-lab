"""One ToolNode, two tool calls, one retry: the tool that succeeded runs again.

Run with: uv run python examples/minimal.py
"""

import threading

from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import RetryPolicy

charges = []
reserve_calls = []
charged = threading.Event()


class StockUnavailable(Exception):
    pass


@tool
def charge_card(order_id: str) -> str:
    """Charge the card. Always succeeds."""
    charges.append(order_id)
    charged.set()
    return "charged"


@tool
def reserve_stock(order_id: str) -> str:
    """Reserve stock. Fails on the first call, after the charge has happened."""
    reserve_calls.append(order_id)
    if len(reserve_calls) == 1:
        if not charged.wait(timeout=10):
            raise SystemExit("charge_card never ran")
        raise StockUnavailable
    return "reserved"


graph = StateGraph(MessagesState)
graph.add_node(
    "tools",
    ToolNode([charge_card, reserve_stock]),
    retry_policy=RetryPolicy(max_attempts=2, initial_interval=0, jitter=False, retry_on=StockUnavailable),
)
graph.add_edge(START, "tools")

request = AIMessage(content="", tool_calls=[
    {"name": "charge_card", "args": {"order_id": "order-1"}, "id": "call-1"},
    {"name": "reserve_stock", "args": {"order_id": "order-1"}, "id": "call-2"},
])
result = graph.compile().invoke({"messages": [request]})

print("tool messages:", [m.content for m in result["messages"][1:]])
print("charges made: ", len(charges))
