from state import BookingState
from utils.fetcher import record_booking

def booking_recorder(state: BookingState) -> dict:
    notes = ", ".join(state['customer_notes']) if state.get('customer_notes') else None
    record_booking(state['customer_name'], state['booking_date'], state['booking_time'], state['seat_number'], notes)
    return {}
