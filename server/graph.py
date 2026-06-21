from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from state import BookingState
from nodes.booking_assistant import check_availability
from nodes.reply_customer import notify_customer
from nodes.booking_recorder import booking_recorder
from nodes.interaction_tracker import track_interaction
from nodes.propose_slots import propose_slots
from nodes.no_booking import no_booking
from nodes.post_booking_chat import post_booking_chat


def build_graph():
    g = StateGraph(BookingState)

    g.add_node('check_availability', check_availability)
    g.add_node('booking_recorder', booking_recorder)
    g.add_node('notify_customer', notify_customer)
    g.add_node('track_interaction', track_interaction)
    g.add_node('propose_slots', propose_slots)
    g.add_node('no_booking', no_booking)
    g.add_node('post_booking_chat', post_booking_chat)

    def phase_router(state: BookingState):
        phase = state.get('phase')
        if phase == 'awaiting_slot_response':
            return 'propose_slots'
        if phase == 'booking_complete':
            return 'post_booking_chat'
        return 'check_availability'

    def booking_router(state: BookingState):
        return 'booking_recorder' if state.get('is_availability') else END

    def proposal_router(state: BookingState):
        return 'booking_recorder' if state.get('is_booking') else 'no_booking'

    g.add_conditional_edges(START, phase_router, {
        'check_availability': 'check_availability',
        'propose_slots':      'propose_slots',
        'post_booking_chat':  'post_booking_chat',
    })

    g.add_conditional_edges('check_availability', booking_router, {
        'booking_recorder': 'booking_recorder',
        END: END,
    })
    g.add_edge('booking_recorder', 'notify_customer')
    g.add_edge('notify_customer', 'track_interaction')

    g.add_conditional_edges('propose_slots', proposal_router, {
        'booking_recorder': 'booking_recorder',
        'no_booking':       'no_booking',
    })
    g.add_edge('no_booking', 'track_interaction')
    g.add_edge('post_booking_chat', END)

    g.add_edge('track_interaction', END)
    return g.compile(checkpointer=MemorySaver())
