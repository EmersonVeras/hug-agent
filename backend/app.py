import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .admin_api import router as admin_router
from . import admin_models  # noqa: F401
from .chat_memory import (
    build_prompt_messages,
    extract_patient_memories,
    get_memory_lines,
    get_or_create_conversation,
    get_recent_messages,
    get_summary,
    persist_message,
    refresh_summary,
)
from .db import Base, get_engine, get_session

load_dotenv()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=get_engine())
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin_router)

client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=os.environ["HF_TOKEN"],
)

class ChatRequest(BaseModel):
    patient_id: str
    message: str
    conversation_id: str | None = None

@app.post("/chat")
async def chat(request: ChatRequest, session: Session = Depends(get_session)):
    system_prompt = """
        You are a psychologist support.
        You need to support the patient with some reflexions.
        The patient just talk em portuguese, so you need to answer in portuguese too.
        Use the persisted context as supporting history, but if the user contradicts an older detail,
        prefer the newest statement.
        When the user asks what they said before or asks you to remember a prior symptom or detail,
        answer only from the stored conversation history. Never invent missing past details.
        If the earlier detail is not in the available history, say that clearly.
    """

    conversation, _ = get_or_create_conversation(
        session=session,
        patient_id=request.patient_id,
        conversation_id=request.conversation_id,
    )

    memory_lines = get_memory_lines(session, request.patient_id)
    summary = get_summary(session, conversation.id)
    recent_messages = get_recent_messages(session, conversation.id)
    model_messages = build_prompt_messages(
        system_prompt=system_prompt,
        memory_lines=memory_lines,
        summary=summary,
        recent_messages=recent_messages,
        current_message=request.message,
    )

    completion = client.chat.completions.create(
        model="moonshotai/Kimi-K2-Instruct-0905",
        messages=model_messages,
    )

    assistant_message = completion.choices[0].message.content or ""

    persist_message(session, conversation.id, "user", request.message)
    persist_message(session, conversation.id, "assistant", assistant_message)
    extract_patient_memories(session, request.patient_id, request.message)
    refresh_summary(session, client, conversation.id)
    session.commit()

    return {
        "conversation_id": conversation.id,
        "patient_id": request.patient_id,
        "message": assistant_message,
    }