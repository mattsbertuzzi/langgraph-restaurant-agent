from langchain_core.messages import AIMessage
from state import BookingState


def no_booking(state: BookingState) -> dict:
    message = (
        "Okay, no problem. If you change your mind you know where we are. "
        "The pizza is not going anywhere. Ciao!"
    )
    return {"message": [AIMessage(content=message)], "phase": None}
