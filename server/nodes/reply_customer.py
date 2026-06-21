from langchain_core.messages import AIMessage
from state import BookingState
from utils.formatting import human_date, human_time


def notify_customer(state: BookingState):
    name_part = f"Okay {state['customer_name']}" if state.get('customer_name') else "Okay"
    success_mes = (
        f"{name_part}, I write you down. {state['seat_number']} people, "
        f"{human_date(state['booking_date'])} at {human_time(state['booking_time'])}. "
        f"You bring the appetite, I bring the pizza. Vabbene, no?"
    )
    return {"message": [AIMessage(content=success_mes)], "phase": "booking_complete"}
