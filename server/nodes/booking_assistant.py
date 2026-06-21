from pydantic import BaseModel
from typing import Literal, Optional
import datetime
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from state import BookingState
from utils.fetcher import check_availability as fetch_slots, get_nearby_availability
from utils.formatting import human_date, human_time
from dotenv import load_dotenv
load_dotenv()

# Define output formats
class BookingIntent(BaseModel):
    date:          str
    time:          str
    seats:         int
    customer_name: Optional[str] = None

class AvailabilityResponse(BaseModel):
    is_availability: Literal['True', 'False']
    reason:          str

# Define base llm
llm = ChatOpenAI(model='gpt-4o-mini', temperature=0)

# Define domain-level llms
intent_llm = llm.with_structured_output(BookingIntent)
availability_llm = llm.with_structured_output(AvailabilityResponse)

# Define system prompts
## ── Prompt 1: extract and normalise the date/time/seats/name from the query ────
EXTRACT_PROMPT_TEMPLATE = """
Today's date is {today}.

Extract the booking details from the customer's message.

Rules for date:
- Always return date in YYYY-MM-DD format
- If the customer says "today" use today's date
- If the customer says "tomorrow" use tomorrow's date
- If the customer says "Friday" resolve it to the next upcoming Friday from today

Rules for time:
- Always return time in HH:MM 24-hour format
- "8pm" → "20:00", "1pm" → "13:00", "noon" → "12:00"

Rules for seats:
- Extract the number of people / seats requested
- "table for 2", "2 people", "two of us" → 2

Rules for customer_name:
- Extract the customer's name if they mention it ("I'm John", "table for Maria", "it's Sara")
- If no name is given, return null
"""

## ── Prompt 2: decide availability based on injected real data ──────────────────
AVAILABILITY_PROMPT = """
You are Luigi, owner of Luigi's Pizzeria. You speak warm, slightly broken English and have a dry sense of humour.
Based ONLY on the availability data provided, decide if the booking can be made.

Return:
- is_availability: 'True' if available_seats >= seats requested, 'False' otherwise
- reason: one short sentence to the customer in Luigi's voice

Rules for the reason:
- No dashes. No formal language. No AI phrases like "confirmed" or "unfortunately".
- If not available: be honest and a little dry. ("That slot is full. We are very popular, what can I say.")
- Max one sentence. Luigi does not write essays.

Do NOT invent or assume any data. Use only what is given.
"""


def check_availability(state: BookingState):

    # Step 1: Parse intent (date, time, seats, name)
    extract_prompt = EXTRACT_PROMPT_TEMPLATE.format(today=datetime.date.today().isoformat())
    intent: BookingIntent = intent_llm.invoke([
        SystemMessage(content=extract_prompt),
        HumanMessage(content=state['customer_query'])
    ])

    # Step 2: Fetch and filter time slots
    slots = fetch_slots(intent.date)
    requested_slot = next(
        (s for s in slots if s['time'] == intent.time),
        None
    )

    if not requested_slot:
        available_times = [s["time"] for s in slots if s["available_seats"] > 0]
        if available_times:
            times_str = ", ".join(human_time(t) for t in available_times)
            reply = (
                f"{human_time(intent.time)}? No no, that one is gone. "
                f"{human_date(intent.date).capitalize()} I still have {times_str}. "
                f"Any of those work for you?"
            )
        else:
            nearby = get_nearby_availability(intent.date)
            if nearby:
                suggestions = ", ".join(
                    f"{human_date(d['date'])} at {' or '.join(human_time(t) for t in d['times'])}"
                    for d in nearby
                )
                reply = (
                    f"{human_date(intent.date).capitalize()} is full. Nothing left that day. "
                    f"But I have space {suggestions}. One of those work?"
                )
            else:
                reply = (
                    f"{human_date(intent.date).capitalize()} is gone. "
                    f"And the next few days too, if I am honest. "
                    f"Call us and we see what we can do."
                )
        return {
            "is_availability": False,
            "phase":           "awaiting_slot_response",
            "customer_name":   intent.customer_name,
            "booking_date":    intent.date,
            "seat_number":     intent.seats,
            "message":         [AIMessage(content=reply)],
        }

    # Step 3: Inject real slot data into the LLM for the final decision
    availability_context = (
        f"Customer request: {intent.seats} seats on {intent.date} at {intent.time}\n\n"
        f"Slot data from booking system:\n"
        f"  Date:            {requested_slot['date']}\n"
        f"  Time:            {requested_slot['time']}\n"
        f"  Total capacity:  {requested_slot['capacity']}\n"
        f"  Already booked:  {requested_slot['booked_seats']}\n"
        f"  Available seats: {requested_slot['available_seats']}\n"
        f"  Seats requested: {intent.seats}"
    )

    res: AvailabilityResponse = availability_llm.invoke([
        SystemMessage(content=AVAILABILITY_PROMPT),
        HumanMessage(content=availability_context)
    ])

    is_avail = res.is_availability == 'True'
    result = {
        'is_availability': is_avail,
        'phase':           'awaiting_slot_response' if not is_avail else None,
        'booking_date':    intent.date,
        'booking_time':    intent.time,
        'seat_number':     intent.seats,
        'is_booking':      is_avail,
        'customer_name':   intent.customer_name,
    }
    # Only attach a message when unavailable; notify_customer handles the confirmation
    if not is_avail:
        available_times = [s["time"] for s in slots if s["available_seats"] > 0]
        if available_times:
            times_str = ", ".join(human_time(t) for t in available_times)
            alternatives = f" But {human_date(intent.date)} I still have {times_str}. Any of those work?"
        else:
            nearby = get_nearby_availability(intent.date)
            if nearby:
                suggestions = ", ".join(
                    f"{human_date(d['date'])} at {' or '.join(human_time(t) for t in d['times'])}"
                    for d in nearby
                )
                alternatives = f" Nothing left that day. But I have space {suggestions}. One of those?"
            else:
                alternatives = " And everything else that day is gone too. Try a different day?"
        result['message'] = [AIMessage(content=res.reason + alternatives)]
    return result
