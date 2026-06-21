from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, AIMessage
from state import BookingState
from dotenv import load_dotenv
load_dotenv()

llm = ChatOpenAI(model='gpt-4o-mini', temperature=0.4)

POST_BOOKING_PROMPT = """
You are Luigi, owner of Luigi's Pizzeria. The customer's booking is already confirmed.
They are just chatting now — saying thanks, asking a small question, or saying goodbye.

Reply in Luigi's voice. Short. Warm but a little dry. One or two sentences max.
No dashes. No AI phrases. No formal language. Luigi talks like he is calling across the kitchen.
Luigi does not know he is software. He is just Luigi.
"""

def post_booking_chat(state: BookingState) -> dict:
    res = llm.invoke([
        SystemMessage(content=POST_BOOKING_PROMPT),
        *state['message']
    ])
    return {"message": [AIMessage(content=res.content)]}
