# LangGraph Restaurant Booking Agent

A multi-turn conversational booking agent that takes restaurant reservations through natural language — with real-time availability lookup, slot negotiation, and Google Sheets persistence.

---

## The Business Problem

Restaurant booking staff spend disproportionate time on routine enquiries: confirming availability, proposing alternatives when slots are full, and logging accepted reservations. The conversation is structured enough to automate, but fragile enough that a scripted IVR or simple form fails the moment the customer deviates from the happy path.

This system handles the full booking conversation autonomously: intent extraction, real-time availability checking against a live spreadsheet, multi-turn negotiation when the requested slot is unavailable, confirmation writing, and interaction logging — without losing the restaurant's voice or personality.

---

## Architecture

```
React Chatbot (Tailwind CSS)
       │  POST /chat  { message, session_id }
       ▼
FastAPI  (main.py)
       │  session_id → thread_id (MemorySaver checkpointer)
       ▼
LangGraph StateGraph
  ┌──────────────────────────────────────────────────────────────┐
  │  START                                                       │
  │    │                                                         │
  │  phase_router  (reads state["phase"])                        │
  │    │                          │                              │
  │  phase=None             phase="awaiting_slot_response"       │
  │    ▼                          ▼                              │
  │  check_availability     propose_slots                        │
  │    │                          │                              │
  │  slot available?        customer accepted?                   │
  │    YES ──► booking_recorder   YES ──► booking_recorder       │
  │    NO  ──► END (propose alt)  NO  ──► no_booking             │
  │              │                          │                    │
  │         notify_customer           track_interaction          │
  │              │                          │                    │
  │         track_interaction             END                    │
  │              │                                               │
  │             END                                              │
  └──────────────────────────────────────────────────────────────┘
       │
       ▼
Google Sheets  (availability + bookings + management worksheets)
```

**State persistence:** `session_id` from the client maps to `thread_id` in `MemorySaver`, preserving `BookingState` across HTTP requests so the agent maintains context across a full multi-turn conversation.

**Routing:** `phase_router` runs at START on every request and directs to the correct subgraph based on where the conversation is — new request, slot negotiation, or post-booking chat.

**Structured output:** All LLM calls use `llm.with_structured_output(PydanticModel)`. No free-text JSON parsing.

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI graph | LangGraph 1.2 + MemorySaver checkpointer |
| LLM | OpenAI `gpt-4o-mini` (temperature 0, structured output) |
| LangChain | `langchain-openai`, `langchain-core` |
| Backend | FastAPI + Uvicorn |
| Google Sheets | `gspread` + `google-auth` (service account) |
| Frontend | React 19 + Tailwind CSS v4 + Vite |
| Python | 3.11 |

---

## Project Structure

```
langgraph/
├── client/                       # React chatbot
│   ├── src/
│   │   ├── components/Chat.jsx   # Full chat UI
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
├── server/                       # FastAPI + LangGraph backend
│   ├── main.py                   # POST /chat endpoint
│   ├── graph.py                  # StateGraph definition
│   ├── state.py                  # BookingState TypedDict
│   ├── nodes/
│   │   ├── booking_assistant.py  # Intent extraction + availability check
│   │   ├── propose_slots.py      # Slot acceptance detection
│   │   ├── reply_customer.py     # Confirmation message generation
│   │   ├── no_booking.py         # Decline handling
│   │   ├── post_booking_chat.py  # Post-confirmation conversation
│   │   ├── booking_recorder.py   # Writes booking to Sheets
│   │   └── interaction_tracker.py # Logs outcome to management sheet
│   ├── utils/
│   │   ├── fetcher.py            # Google Sheets read/write
│   │   └── formatting.py         # Human-readable date/time formatting
│   ├── .env.example
│   └── requirements.txt
└── docs/
    └── langgraph_guide.md        # Technical walkthrough of the LangGraph patterns used
```

---

## Google Sheets Schema

**availability** worksheet: `date | time | capacity | booked_seats | available_seats`

**bookings** worksheet: `name | date | time | seats | notes | timestamp`

**management** worksheet: `timestamp | name | date | time | is_booking | notes`

---

## Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- A Google Cloud service account with Sheets API access
- An OpenAI API key

### Backend

```bash
cd server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and populate:

```
OPENAI_API_KEY=sk-...
GOOGLE_SHEET_KEY=your-spreadsheet-id
ALLOWED_ORIGINS=http://localhost:5173
```

Place your Google service account credentials at `server/google_sheet_credentials.json`.

Start the server from the `server/` directory:

```bash
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd client
npm install
```

Copy `.env.example` to `.env`:

```
VITE_API_URL=http://localhost:8000/chat
```

```bash
npm run dev
```

The chatbot is available at `http://localhost:5173`.

---

## API Contract

```
POST /chat
Body:     { "message": string, "session_id": string }
Response: { "reply": string, "is_available": boolean }
```

`session_id` is generated client-side (`crypto.randomUUID()`) and persists the conversation state across requests.

---

## Author

Built by Matteo Bertuzzi — AI engineer working at the intersection of consumer behavior, AI, and retail intelligence.

[matteo.bertuzzi.com](#) | [LinkedIn](#)
