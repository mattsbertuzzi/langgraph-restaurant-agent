# LangGraph: Senior-to-Junior Development Guide

A complete walkthrough of how to think about, design, and build a LangGraph application — using the **Luigi's Pizzeria booking chatbot** as the running example throughout.

---

## Table of Contents

1. [The Mental Model — What Problem Does LangGraph Solve?](#1-the-mental-model)
2. [Core Vocabulary](#2-core-vocabulary)
3. [State — The Single Source of Truth](#3-state)
4. [Nodes — Units of Work](#4-nodes)
5. [Edges — Control Flow](#5-edges)
6. [Building the Graph](#6-building-the-graph)
7. [Structured LLM Output — Making the AI Predictable](#7-structured-llm-output)
8. [Wiring LangGraph into FastAPI](#8-wiring-into-fastapi)
9. [Building the Luigi's Pizzeria Graph Step by Step](#9-step-by-step-build)
10. [Common Mistakes and How to Avoid Them](#10-common-mistakes)
11. [Debugging Tips](#11-debugging-tips)

---

## 1. The Mental Model

### Why not just call the LLM directly?

You could write a chatbot with a single LLM call. For very simple things, that is fine. But as soon as the AI needs to:

- **take actions** (read from a database, send an email, write to a spreadsheet)
- **make decisions** (route down different paths depending on what the user said)
- **remember things** across multiple steps (carry a booking date from one step to the next)

…a single call breaks down. You end up writing tangled `if/else` chains, passing enormous strings around, and losing track of what happened where.

**LangGraph's answer** is to model your AI application as a directed graph:

- Each **node** is one discrete step of work (one LLM call, one database read, one side effect).
- Each **edge** is a connection between steps, which can be conditional ("go here if available, go there if not").
- A shared **state** object travels through the graph, accumulating information as it goes.

Think of it like an airport departures board. Each gate is a node. A passenger (the state) moves from gate to gate. At each gate something happens. A conditional sign ("domestic → gate A, international → gate B") is a conditional edge.

### LangGraph vs plain Python

| Plain Python | LangGraph |
|---|---|
| Logic scattered across functions | Logic mapped explicitly as a graph |
| Hard to see the flow at a glance | Graph is inspectable, visualisable |
| State passed as arguments/globals | Single typed state object |
| Branching hidden inside functions | Branching declared as edges |
| Hard to add retries, persistence | Built-in checkpointing, streaming |

---

## 2. Core Vocabulary

Before writing any code, make sure these five terms are solid:

| Term | One-line definition |
|---|---|
| **State** | A typed dictionary that holds everything the graph knows at any point in time |
| **Node** | A plain Python function that reads from state and returns the keys it wants to update |
| **Edge** | A connection from one node to another |
| **Conditional Edge** | An edge whose destination is decided at runtime by a routing function |
| **StateGraph** | The object you use to register nodes and edges, then compile into a runnable graph |

---

## 3. State

### What it is

State is a `TypedDict` — a plain Python dictionary with type annotations. Every node in your graph receives the same state object and every node returns a partial update to it.

```python
# server/state.py
from typing import TypedDict, Optional, Annotated
from langgraph.graph.message import add_messages
import operator
import datetime


class BookingState(TypedDict):
    customer_query:  str
    customer_name:   Optional[str]
    is_availability: bool
    booking_time:    Optional[datetime.time]
    booking_date:    Optional[datetime.date]
    seat_number:     Optional[str]
    customer_notes:  Annotated[list, operator.add]
    message:         Annotated[list, add_messages]
```

### Reducers — the non-obvious part

Notice that two fields use `Annotated[list, <something>]`. This is how LangGraph handles fields that should **accumulate** rather than overwrite.

By default, when a node returns `{"customer_name": "Mario"}`, it replaces whatever `customer_name` was before. That is fine for scalar fields.

But for lists it is different:

- `Annotated[list, operator.add]` — each node's return value for this key is **appended** to the existing list. `operator.add` on lists means concatenation.
- `Annotated[list, add_messages]` — same idea but for LangChain message objects. `add_messages` also de-duplicates by message ID.

**Practical rule:** Use a reducer whenever multiple nodes should contribute to the same field without stomping on each other's work. `customer_notes` accumulates reasons from various nodes. `message` accumulates the full chat history.

### What to put in state

Only put things that need to travel between nodes. If a value is computed and used entirely inside a single node, keep it local. State is not a dumping ground — it is a contract between your nodes.

---

## 4. Nodes

### The signature

Every node is a plain function with this exact signature:

```python
def my_node(state: BookingState) -> dict:
    ...
    return {"key_to_update": new_value}
```

- It receives the **full state** as its only argument.
- It returns a **partial dict** — only the keys it wants to change. Keys it does not return are left untouched.
- It never mutates state in place. Always return a new dict.

### A minimal node

```python
# nodes/booking_assistant.py
from state import BookingState


def check_availability(state: BookingState) -> dict:
    query = state["customer_query"]
    # ... do work ...
    return {
        "is_availability": True,
        "booking_date":    "2026-06-01",
        "booking_time":    "19:00",
        "seat_number":     "2",
    }
```

### Nodes can do anything

A node is just a Python function. It can:

- Call an LLM
- Read from a database or API
- Write to a spreadsheet
- Send an email
- Do pure Python logic with no external calls at all

The graph does not care. It calls the function, takes the returned dict, merges it into state, and moves on.

### Nodes should do one thing

This is the most important design principle. A node that does too much is hard to debug, hard to route around, and hard to replace. If you find yourself writing a node that "extracts intent AND checks availability AND generates a reply", split it into three nodes.

---

## 5. Edges

### Simple edges

A simple edge says "always go from A to B":

```python
graph.add_edge("reply_customer", "booking_recorder")
```

After `reply_customer` finishes, the graph always moves to `booking_recorder`. No conditions.

### The START and END sentinels

`START` is where the graph begins. `END` is where it stops. Always import them:

```python
from langgraph.graph import StateGraph, START, END

graph.add_edge(START, "booking_assistant")  # entry point
graph.add_edge("booking_recorder", END)     # exit
```

### Conditional edges

This is where routing happens. You provide:
1. The source node.
2. A routing function that reads state and returns a string.
3. A dict mapping those strings to destination node names.

```python
def route(state: BookingState) -> str:
    if state["is_availability"]:
        return "reply_customer"
    return "notify_management"


graph.add_conditional_edges(
    "booking_assistant",     # source
    route,                   # routing function
    {
        "reply_customer":    "reply_customer",
        "notify_management": "notify_management",
    }
)
```

The routing function must return one of the keys in the dict. LangGraph uses the returned string to look up which node to go to next.

**Keep routing functions dumb.** They should only read state. No LLM calls, no side effects. The decision should already be encoded in state by the previous node.

---

## 6. Building the Graph

The full lifecycle is: define → register → compile → invoke.

```python
# server/graph.py
from langgraph.graph import StateGraph, START, END
from state import BookingState

# Import your node functions
from nodes.booking_assistant import check_availability
from nodes.reply_customer    import reply_customer
from nodes.booking_recorder  import booking_recorder
from nodes.notify_management import notify_management


def route(state: BookingState) -> str:
    return "reply_customer" if state["is_availability"] else "notify_management"


def build_graph():
    g = StateGraph(BookingState)

    # 1. Register every node
    g.add_node("booking_assistant", check_availability)
    g.add_node("reply_customer",    reply_customer)
    g.add_node("booking_recorder",  booking_recorder)
    g.add_node("notify_management", notify_management)

    # 2. Wire the edges
    g.add_edge(START, "booking_assistant")

    g.add_conditional_edges("booking_assistant", route, {
        "reply_customer":    "reply_customer",
        "notify_management": "notify_management",
    })

    g.add_edge("reply_customer",   "booking_recorder")
    g.add_edge("booking_recorder", END)
    g.add_edge("notify_management", END)

    # 3. Compile — this validates the graph and returns a runnable
    return g.compile()
```

### What `compile()` does

`compile()` validates that:
- Every node referenced in an edge actually exists.
- There are no dead ends (every path reaches `END`).
- The graph is a valid DAG for this configuration.

It returns a `CompiledStateGraph` object. This is what you call `.invoke()` on.

### Invoking the graph

```python
graph = build_graph()

result = graph.invoke({
    "customer_query":  "Table for 2 on Friday at 8pm please",
    "is_availability": False,   # required bool field — provide a default
    "customer_notes":  [],      # list fields need an initial value
    "message":         [],
})

# result is the final state dict after all nodes have run
print(result["message"][-1].content)   # the last AI message
```

You must provide initial values for all required fields when invoking. Optional fields (`Optional[str]`) can be omitted — they default to `None`.

---

## 7. Structured LLM Output

### Why it matters

An LLM that returns free text is hard to work with programmatically. You cannot reliably do `response["date"]` on a paragraph. Structured output forces the LLM to return a validated Pydantic object.

### How it works

```python
from pydantic import BaseModel
from typing import Optional
from langchain_openai import ChatOpenAI


class BookingIntent(BaseModel):
    date:  str           # "2026-06-01"
    time:  str           # "20:00"
    seats: int           # 2
    name:  Optional[str] # "Mario" or None


llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
intent_llm = llm.with_structured_output(BookingIntent)
```

`with_structured_output` wraps the LLM so that every response is parsed and validated against the Pydantic model. If the LLM returns something that does not match, LangChain raises an error rather than silently returning garbage.

### Temperature 0

For extraction and classification tasks, always use `temperature=0`. You want deterministic, reproducible outputs — not creative ones. For generating friendly reply text, a small temperature (0.3–0.5) adds naturalness without becoming unpredictable.

### Invoking a structured LLM

```python
from langchain_core.messages import SystemMessage, HumanMessage


intent: BookingIntent = intent_llm.invoke([
    SystemMessage(content="Extract booking details. Return date as YYYY-MM-DD..."),
    HumanMessage(content=state["customer_query"]),
])

# intent is a real BookingIntent object — fully typed
print(intent.date)   # "2026-06-01"
print(intent.seats)  # 2
```

The conversation is a list of message objects. `SystemMessage` sets the rules; `HumanMessage` is the user's input.

---

## 8. Wiring into FastAPI

The graph is a self-contained object. FastAPI's job is simply to receive the HTTP request, feed it to the graph, and return the result.

```python
# server/main.py
import re
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from graph import build_graph

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)

# Build once at startup — not on every request
graph = build_graph()

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class ChatRequest(BaseModel):
    message:    str
    session_id: str


class ChatResponse(BaseModel):
    reply:        str
    is_available: bool


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    clean_query = _CONTROL.sub("", req.message).strip()

    result = graph.invoke({
        "customer_query":  clean_query,
        "is_availability": False,
        "customer_notes":  [],
        "message":         [],
    })

    messages = result.get("message", [])
    reply = messages[-1].content if messages else "Something went wrong."

    return ChatResponse(
        reply=reply,
        is_available=bool(result.get("is_availability")),
    )
```

### Key decisions explained

**`graph = build_graph()` at module level** — the graph is compiled once when the server starts. Compiling it on every request would be slow and wasteful.

**Control character stripping** — always sanitise user input before injecting it into prompts. The regex removes null bytes and other non-printable characters that could confuse the LLM or cause injection attempts.

**`result.get("message", [])`** — defensive access. If a node crashes before adding a message, you get an empty list rather than a `KeyError`.

---

## 9. Step-by-Step Build

Here is the exact order to build the Luigi's Pizzeria graph. Do each section, run the server, verify it still responds, then move to the next.

### Step 1 — Implement `check_availability`

This is the entry node. It needs to:

1. Extract `date`, `time`, `seats`, and `name` from `state["customer_query"]` using a structured LLM call.
2. Call `utils/fetcher.py → check_availability(date)` to get the real data from Google Sheets.
3. Find the matching time slot in the returned rows.
4. Use a second LLM call to decide if `available_seats >= seats` and return `is_availability: True/False`.

```python
# nodes/booking_assistant.py — scaffold to fill in

from pydantic import BaseModel
from typing import Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from state import BookingState
from utils.fetcher import check_availability as fetch_slots
from dotenv import load_dotenv
load_dotenv()


class BookingIntent(BaseModel):
    date:  str
    time:  str
    seats: int
    name:  Optional[str] = None


llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
intent_llm = llm.with_structured_output(BookingIntent)

EXTRACT_PROMPT = """
# your extraction rules here
"""


def check_availability(state: BookingState) -> dict:
    intent = intent_llm.invoke([
        SystemMessage(content=EXTRACT_PROMPT),
        HumanMessage(content=state["customer_query"]),
    ])

    slots = fetch_slots(intent.date)       # list of dicts from Sheets
    requested_slot = next(
        (s for s in slots if s["time"] == intent.time),
        None
    )

    # TODO: handle slot not found, then run availability decision LLM
    # Return keys: is_availability, customer_name, booking_date, booking_time,
    #              seat_number, customer_notes
    return {}
```

**Test it in isolation** before wiring it into the graph:

```python
# scratch test — run from server/ directory
from nodes.booking_assistant import check_availability
from state import BookingState

fake_state: BookingState = {
    "customer_query":  "Table for 2 on Saturday at 8pm, name is Mario",
    "is_availability": False,
    "customer_notes":  [],
    "message":         [],
}
result = check_availability(fake_state)
print(result)
```

### Step 2 — Implement the routing function in `graph.py`

Once `check_availability` sets `is_availability`, the routing function can decide which branch to take:

```python
def route(state: BookingState) -> str:
    return "reply_customer" if state["is_availability"] else "notify_management"
```

Wire it in with `add_conditional_edges` as shown in section 6. At this point you can add placeholder nodes that just `return {}` and the graph will run end-to-end — it just will not produce a reply yet.

### Step 3 — Implement `reply_customer`

This node runs only when a slot is available. It should:

1. Read `booking_date`, `booking_time`, `seat_number`, `customer_name` from state.
2. Call the LLM with a system prompt that tells it to be Luigi, and a human message containing the booking details.
3. Return `{"message": [AIMessage(content=response.content)]}`.

```python
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from state import BookingState
from dotenv import load_dotenv
load_dotenv()

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)

REPLY_PROMPT = "You are Luigi..."


def reply_customer(state: BookingState) -> dict:
    # build context string from state fields
    # call llm.invoke([SystemMessage(...), HumanMessage(context)])
    # return {"message": [AIMessage(content=...)]}
    return {}
```

### Step 4 — Implement `notify_management`

Same shape as `reply_customer` but for the unavailable path:

```python
def notify_management(state: BookingState) -> dict:
    # The last entry in state["customer_notes"] has the reason from check_availability
    reason = (state.get("customer_notes") or ["No availability."])[-1]
    # call llm with an apology prompt, using reason as context
    # return {"message": [AIMessage(content=...)]}
    return {}
```

### Step 5 — Implement `booking_recorder`

No LLM needed here. This node:

1. Reads the confirmed booking fields from state.
2. Calls `utils/fetcher.py → record_booking(...)` to write a row to the Google Sheets `bookings` worksheet.
3. Returns `{}` (nothing to update in state).

You will need to add `record_booking` to `utils/fetcher.py`:

```python
import datetime

def record_booking(name: str, date: str, time: str, seats: int, notes: str) -> None:
    sheet = spreadsheet.worksheet("bookings")
    sheet.append_row([name, date, time, seats, notes, datetime.datetime.utcnow().isoformat()])
```

### Step 6 — Wire the graph and plug into FastAPI

Once all nodes work in isolation, update `graph.py` to import and register them all. Then update `main.py` to call `graph.invoke()` instead of returning the stub response.

The final FastAPI endpoint should look like the example in section 8.

---

## 10. Common Mistakes

### Returning the wrong keys from a node

If your node returns `{"is_available": True}` but the state field is called `is_availability`, the graph will not raise an error — it will just silently ignore the key. Always double-check key names against `state.py`.

### Forgetting initial values when invoking

LangGraph does not auto-initialise fields. If `customer_notes` is `Annotated[list, operator.add]` and you do not pass `"customer_notes": []` at invoke time, the first node to append to it will crash.

### Mutating state in place

```python
# WRONG — never do this
def my_node(state: BookingState) -> dict:
    state["customer_name"] = "Mario"
    return state
```

Always return a new dict. Mutating in place breaks LangGraph's diffing mechanism.

### Putting too much logic in the routing function

```python
# WRONG — routing function should not do LLM calls
def route(state: BookingState) -> str:
    result = llm.invoke(...)   # NO
    return result
```

The previous node should have already made the decision and encoded it in state. The routing function just reads it.

### Building the whole graph before testing anything

Build and test each node in isolation (plain Python function call) before wiring the graph. A bug inside a node is much easier to find outside of the graph machinery.

---

## 11. Debugging Tips

### Print state at each node

Add a `print(state)` at the top of each node during development. You will immediately see if a field is missing or has the wrong value.

### Use `graph.stream()` instead of `graph.invoke()`

`stream()` yields an event for every node that runs, so you can see intermediate state:

```python
for event in graph.stream({"customer_query": "Table for 2 at 8pm"}):
    print(event)
    # {"booking_assistant": {"is_availability": True, "booking_date": "2026-06-01", ...}}
```

### Check your Pydantic model matches the prompt

If the LLM keeps returning validation errors, print the raw response before structured output kicks in:

```python
raw_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
raw = raw_llm.invoke([SystemMessage(content=PROMPT), HumanMessage(content=query)])
print(raw.content)   # see exactly what the LLM returned
```

Then adjust your prompt until the output consistently matches your Pydantic model, and only then switch to `with_structured_output`.

### Use a `test_graph.py` file

Create a scratch file in `server/` that you never commit:

```python
# server/test_graph.py
from graph import build_graph

graph = build_graph()
result = graph.invoke({
    "customer_query":  "Table for 2, Saturday 8pm, name Mario",
    "is_availability": False,
    "customer_notes":  [],
    "message":         [],
})

for msg in result["message"]:
    print(msg.content)
```

Run it directly: `python test_graph.py`. This is faster than going through FastAPI every time.

---

## Quick Reference

```
State:   TypedDict — one shared dict that all nodes read from and write to
Node:    (state: BookingState) -> dict   — return only the keys you change
Edge:    graph.add_edge(A, B)            — always go from A to B
Cond.:   graph.add_conditional_edges(A, fn, {key: node})
Compile: graph.compile()                 — validates and returns a runnable
Invoke:  graph.invoke({initial_state})   — runs the full graph, returns final state
Stream:  graph.stream({initial_state})   — yields an event per node
```

---

*Built for the Luigi's Pizzeria project — Matteo, 2026*
