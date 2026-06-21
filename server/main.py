from dotenv import load_dotenv
load_dotenv()

import os

_missing = [v for v in ("OPENAI_API_KEY", "GOOGLE_SHEET_KEY") if not os.getenv(v)]
if _missing:
    raise RuntimeError(f"Missing required environment variables: {', '.join(_missing)}")

import re
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from graph import build_graph

_CONTROL_CHARS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

def _sanitise(text: str) -> str:
    return _CONTROL_CHARS.sub('', text).strip()

app = FastAPI()

_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:5174").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

graph = build_graph()


class ChatRequest(BaseModel):
    message:    str
    session_id: str


class ChatResponse(BaseModel):
    reply:        str
    is_available: bool


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    clean = _sanitise(req.message)
    config = {"configurable": {"thread_id": req.session_id}}
    state = await graph.ainvoke(
        {"customer_query": clean, "message": [HumanMessage(content=clean)]},
        config=config,
    )
    reply = state["message"][-1].content
    return ChatResponse(reply=reply, is_available=state.get("is_availability", False))
