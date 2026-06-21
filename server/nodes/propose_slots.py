from pydantic import BaseModel
from typing import Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from state import BookingState
from dotenv import load_dotenv
load_dotenv()

class AcceptanceState(BaseModel):
    is_booking:    bool
    booking_date:  Optional[str] = None
    booking_time:  Optional[str] = None
    seat_number:   Optional[int] = None
    customer_name: Optional[str] = None

llm = ChatOpenAI(model='gpt-4o-mini', temperature=0)
structured_llm = llm.with_structured_output(AcceptanceState)

STAFF_RESPONSE = """
You are the booking agent for Luigi's Pizzeria.

Earlier in this conversation you told the customer their requested slot was not available and offered alternative times.

Read the full conversation. Decide whether the customer has accepted one of those alternatives.

Return:
- is_booking: true  if the customer clearly picks a slot ("yes", "8pm works", "okay let's do Friday", "sure")
- is_booking: false if the customer declines, says none of the times work, wants to leave, or is vague
- booking_date: the date of the accepted slot in YYYY-MM-DD format (take from the offered alternatives)
- booking_time: the time of the accepted slot in HH:MM 24-hour format
- seat_number: the number of seats (same as the original request unless the customer changes it)
- customer_name: the customer's name if mentioned anywhere in the conversation, otherwise null

Do not infer acceptance from politeness. If they say "maybe" or "I'll think about it", return false.
Do not invent a slot that was not offered. Only confirm acceptance of what was already proposed.
If is_booking is false, leave all other fields as null.
"""

def propose_slots(state: BookingState) -> dict:
    res = structured_llm.invoke([
        SystemMessage(content=STAFF_RESPONSE),
        *state['message']
    ])

    result: dict = {'is_booking': bool(res.is_booking)}
    if res.is_booking:
        if res.booking_date:
            result['booking_date'] = res.booking_date
        if res.booking_time:
            result['booking_time'] = res.booking_time
        if res.seat_number:
            result['seat_number'] = res.seat_number
        if res.customer_name:
            result['customer_name'] = res.customer_name
    return result
