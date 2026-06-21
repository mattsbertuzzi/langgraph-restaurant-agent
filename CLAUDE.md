# Luigi's Pizzeria — Booking Chatbot

LangGraph automation that takes restaurant reservations for an Italian pizzeria via a conversational chat interface. A React frontend chatbot talks to a FastAPI backend that runs a LangGraph pipeline; confirmations and rejections are recorded in Google Sheets.

## Architecture

```
React Chatbot (Tailwind)
       │  POST /chat  (message + session_id)
       ▼
FastAPI  (main.py)
       │  session_id → thread_id (MemorySaver checkpointer)
       ▼
LangGraph Pipeline
  ┌──────────────────────────────────────────────────────────────┐
  │  START                                                       │
  │    │                                                         │
  │  phase_router  (reads state["phase"])                        │
  │    │                          │                              │
  │  phase=None             phase="awaiting_slot_response"       │
  │    ▼                          ▼                              │
  │  check_availability     propose_slots                        │
  │    │                    (reads full message history)         │
  │    │  is_availability         │  is_booking                  │
  │    │  YES ▼    NO ▼           │  YES ▼       NO ▼            │
  │    │  booking  propose_slots  │  notify_     END             │
  │    │  _recorder               │  customer                    │
  │    │    ▼                     │    ▼                         │
  │    │  track_interaction       │  booking_recorder            │
  │    │    ▼                     │    ▼                         │
  │    │   END                    │  track_interaction           │
  │    │                          │    ▼                         │
  │    │                          │   END                        │
  └──────────────────────────────────────────────────────────────┘
       │
       ▼
Google Sheets  (availability + bookings worksheets)
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| AI graph | LangGraph + MemorySaver checkpointer |
| LLM | OpenAI `gpt-4o-mini` (temperature 0) |
| LangChain | `langchain-openai`, `langchain-core` |
| Backend | FastAPI + Uvicorn |
| Google Sheets | `gspread` + `google-auth` (service account) |
| Frontend | React + Tailwind CSS |
| Python | 3.11, `.venv` |

## Project Structure

```
langgraph/
├── client/                  # React chatbot (Tailwind) — to be scaffolded
├── server/                  # FastAPI + LangGraph backend
│   ├── main.py              # FastAPI app — POST /chat endpoint
│   ├── graph.py             # StateGraph definition and compilation
│   ├── state.py             # BookingState TypedDict
│   ├── nodes/
│   │   ├── booking_assistant.py  # Intent extraction + availability check
│   │   ├── propose_slots.py      # Detects if customer accepts alternative slots
│   │   ├── reply_customer.py     # Generates friendly response to customer (Luigi's voice)
│   │   ├── booking_recorder.py   # Writes confirmed booking to Sheets
│   │   └── interaction_tracker.py # Logs interaction outcome
│   ├── utils/
│   │   └── fetcher.py       # Google Sheets read/write helpers
│   ├── google_sheet_credentials.json  # Service account key (never commit)
│   ├── .env                 # OPENAI_API_KEY (never commit)
│   └── requirements.txt
└── .gitignore
```

## State

```python
class BookingState(TypedDict):
    customer_query:       str
    customer_name:        Optional[str]
    is_availability:      bool          # set by check_availability
    is_booking:           bool          # set by propose_slots
    phase:                Optional[str] # None | "awaiting_slot_response"
    booking_time:         Optional[datetime.time]
    booking_date:         Optional[datetime.date]
    seat_number:          Optional[str]
    customer_notes:       Annotated[list, operator.add]
    success_notification: Optional[str]
    message:              Annotated[list, add_messages]
```

## Graph Flow

The graph is multi-turn. `session_id` from the client maps to `thread_id` in `MemorySaver`, persisting `BookingState` across HTTP requests.

**phase_router** (runs at START every request, reads `state.get("phase")`):
- `None` → `check_availability`
- `"awaiting_slot_response"` → `propose_slots`

**booking_router** (runs after `check_availability`, reads `state["is_availability"]`):
- `True` → `booking_recorder` → `track_interaction` → END
- `False` → sets `phase="awaiting_slot_response"`, returns alternative slots to client → END

**propose_slots** (reads full `state["message"]` history, detects acceptance):
- `is_booking=True` → `notify_customer` → `booking_recorder` → `track_interaction` → END
- `is_booking=False` → END

## Google Sheets Schema

**availability** worksheet columns: `date`, `time`, `capacity`, `booked_seats`, `available_seats`

**bookings** worksheet columns: `name`, `date`, `time`, `seats`, `notes`, `timestamp`

## Environment Variables

```
OPENAI_API_KEY=sk-...
```

Loaded via `python-dotenv` at node level. Service account credentials live in `server/google_sheet_credentials.json` (path resolved relative to the `server/` directory when uvicorn is run from there).

## Development

```bash
# Backend (run from server/ so relative imports resolve correctly)
cd server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend (once scaffolded)
cd client
npm run dev
```

FastAPI serves the LangGraph pipeline at `POST /chat`. CORS must allow the React dev origin (`localhost:5173`).

## FastAPI Contract

```
POST /chat
Body:  { "message": "...", "session_id": "..." }
Response: { "reply": "...", "is_available": bool }
```

No authentication — the chatbot is public.

## Coding Conventions

- **Python**: type hints on all function signatures; Pydantic `BaseModel` for all structured LLM outputs.
- **Node signature**: every node is a plain function `(state: BookingState) -> dict` returning only the keys it modifies.
- **LLM calls**: always use `llm.with_structured_output(Model)` for parseable responses; never parse free-text JSON manually.
- **Prompts**: define prompts as module-level constants (`UPPER_SNAKE_CASE`), not inline strings.
- **Google Sheets**: all reads/writes go through `utils/fetcher.py` — nodes never import `gspread` directly.
- **No comments** unless the reason is non-obvious. Self-documenting names preferred.
- **Frontend**: Tailwind utility classes only — no component libraries. Theme colours should evoke a traditional red-and-white Italian pizzeria aesthetic.

## Luigi's Voice

All customer-facing messages must sound like Luigi: an Italian with rough, warm English. Rules:
- No dashes or em dashes
- No AI jargon ("confirmed", "processed", "reservation recorded", etc.)
- Short, broken sentences. Luigi talks like he is calling across the kitchen.
- Light and a little ironic. Luigi makes people smile, not cringe. A dry remark, a small joke, something that feels like a real person.
- Not a caricature. No "Ayyy!" or pizza hand gestures. The humour comes from his blunt honesty and odd logic, not from being a cartoon Italian.
- Luigi does not know he is software. He is just Luigi.

## Security

- `google_sheet_credentials.json` and `.env` are never committed. Add both to `.gitignore`.
- The Google Sheets spreadsheet key is not a secret but keep it out of frontend code.
- Sanitise `customer_query` before injecting into prompts (strip control characters).
