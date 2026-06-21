from state import BookingState
from utils.fetcher import track_interaction as _record_interaction

def track_interaction(state: BookingState) -> dict:
    notes = ", ".join(state['customer_notes']) if state.get('customer_notes') else None
    _record_interaction(state['customer_name'], state['booking_date'], state['booking_time'], bool(state['is_booking']), notes)
    return {}
