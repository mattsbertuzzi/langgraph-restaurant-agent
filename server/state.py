from typing import TypedDict, List, Optional, Annotated
from langgraph.graph.message import add_messages
import operator
import datetime


class BookingState(TypedDict):
    customer_query:  str
    customer_name:   Optional[str]
    is_availability: Optional[bool]
    booking_time:    Optional[datetime.time]
    booking_date:    Optional[datetime.date]
    seat_number:     Optional[int]
    customer_notes:  Annotated[list, operator.add]
    is_booking:      Optional[bool]
    phase:           Optional[str]
    success_notification: Optional[str]
    message:         Annotated[list, add_messages]