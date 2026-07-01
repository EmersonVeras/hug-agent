import re
from datetime import datetime
from uuid import uuid4

from fastapi import HTTPException
from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Conversation, ConversationSummary, Message, Patient, PatientMemory

RECENT_MESSAGE_LIMIT = 8
SUMMARY_TRIGGER_COUNT = 12
RECALL_REFERENCE_LIMIT = 6

RECALL_PATTERNS = [
    re.compile(r"\b(lembra|lembrar|lembro|recorda|recordar)\b", re.IGNORECASE),
    re.compile(r"\b(qual|quais)\b.*\b(sintoma|sintomas|falei|disse|mencionei)\b", re.IGNORECASE),
    re.compile(r"\b(o que)\b.*\b(falei|disse|mencionei|comentei)\b", re.IGNORECASE),
]

PET_PATTERNS = [
    (re.compile(r"\b(tenho|meu|minha)\b.*\b(cachorro|cachorra|cao|cão|cadela)\b", re.IGNORECASE), "pet_dog", "Paciente mencionou que tem um cachorro."),
    (re.compile(r"\b(tenho|meu|minha)\b.*\b(gato|gata)\b", re.IGNORECASE), "pet_cat", "Paciente mencionou que tem um gato."),
]


def get_or_create_conversation(
    session: Session, patient_id: str, conversation_id: str | None
) -> tuple[Conversation, bool]:
    patient = session.get(Patient, patient_id)
    if patient is None:
        patient = Patient(id=patient_id)
        session.add(patient)
        session.flush()

    if conversation_id:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            conversation = Conversation(id=conversation_id, patient_id=patient_id)
            session.add(conversation)
            session.flush()
            return conversation, True
        if conversation.patient_id != patient_id:
            raise HTTPException(status_code=400, detail="conversation_id does not belong to patient_id")
        conversation.updated_at = datetime.utcnow()
        return conversation, False

    stmt = (
        select(Conversation)
        .where(Conversation.patient_id == patient_id)
        .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
        .limit(1)
    )
    existing_conversation = session.scalars(stmt).first()
    if existing_conversation is not None:
        existing_conversation.updated_at = datetime.utcnow()
        return existing_conversation, False

    conversation = Conversation(id=str(uuid4()), patient_id=patient_id)
    session.add(conversation)
    session.flush()
    return conversation, True


def get_recent_messages(session: Session, conversation_id: str, limit: int = RECENT_MESSAGE_LIMIT) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    )
    return list(reversed(session.scalars(stmt).all()))


def get_summary(session: Session, conversation_id: str) -> ConversationSummary | None:
    stmt = select(ConversationSummary).where(ConversationSummary.conversation_id == conversation_id)
    return session.scalars(stmt).first()


def get_memory_lines(session: Session, patient_id: str) -> list[str]:
    stmt = (
        select(PatientMemory)
        .where(PatientMemory.patient_id == patient_id)
        .order_by(PatientMemory.updated_at.desc(), PatientMemory.id.desc())
        .limit(10)
    )
    memories = session.scalars(stmt).all()
    return [f"- {memory.value}" for memory in memories]


def persist_message(session: Session, conversation_id: str, role: str, content: str) -> Message:
    message = Message(conversation_id=conversation_id, role=role, content=content)
    session.add(message)
    conversation = session.get(Conversation, conversation_id)
    if conversation is not None:
        conversation.updated_at = datetime.utcnow()
    session.flush()
    return message


def is_recall_question(message: str) -> bool:
    return any(pattern.search(message) for pattern in RECALL_PATTERNS)


def get_recall_reference_lines(
    recent_messages: list[Message], current_message: str, limit: int = RECALL_REFERENCE_LIMIT
) -> list[str]:
    if not is_recall_question(current_message):
        return []

    prior_user_messages = [message.content for message in recent_messages if message.role == "user"]
    if not prior_user_messages:
        return []

    return [f"- {content}" for content in prior_user_messages[-limit:]]


def extract_patient_memories(session: Session, patient_id: str, message: str) -> None:
    for pattern, key, value in PET_PATTERNS:
        if not pattern.search(message):
            continue

        stmt = select(PatientMemory).where(
            PatientMemory.patient_id == patient_id,
            PatientMemory.category == "pets",
            PatientMemory.key == key,
        )
        memory = session.scalars(stmt).first()

        if memory is None:
            memory = PatientMemory(
                patient_id=patient_id,
                category="pets",
                key=key,
                value=value,
                confidence=0.9,
                updated_at=datetime.utcnow(),
            )
            session.add(memory)
        else:
            memory.value = value
            memory.confidence = 0.9
            memory.updated_at = datetime.utcnow()


def build_prompt_messages(
    system_prompt: str,
    memory_lines: list[str],
    summary: ConversationSummary | None,
    recent_messages: list[Message],
    current_message: str,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt.strip()}]

    if memory_lines:
        messages.append(
            {
                "role": "system",
                "content": "Contexto persistido do paciente:\n" + "\n".join(memory_lines),
            }
        )

    if summary and summary.summary:
        messages.append(
            {
                "role": "system",
                "content": "Resumo da conversa ate agora:\n" + summary.summary,
            }
        )

    recall_reference_lines = get_recall_reference_lines(recent_messages, current_message)
    if recall_reference_lines:
        messages.append(
            {
                "role": "system",
                "content": (
                    "Pergunta de lembranca detectada. Responda apenas com base nas falas anteriores do usuario "
                    "listadas abaixo. Se a informacao nao estiver nelas, diga claramente que nao foi mencionada.\n"
                    + "\n".join(recall_reference_lines)
                ),
            }
        )

    messages.extend({"role": message.role, "content": message.content} for message in recent_messages)
    messages.append({"role": "user", "content": current_message})
    return messages


def refresh_summary(
    session: Session,
    client: OpenAI,
    conversation_id: str,
    recent_limit: int = RECENT_MESSAGE_LIMIT,
    trigger_count: int = SUMMARY_TRIGGER_COUNT,
) -> None:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    messages = session.scalars(stmt).all()
    if len(messages) <= trigger_count:
        return

    summary_cutoff = len(messages) - recent_limit
    if summary_cutoff <= 0:
        return

    summary = get_summary(session, conversation_id)
    covered_count = summary.message_count_covered if summary else 0
    if summary_cutoff <= covered_count:
        return

    transcript = "\n".join(
        f"{message.role}: {message.content}" for message in messages[:summary_cutoff]
    )

    completion = client.chat.completions.create(
        model="moonshotai/Kimi-K2-Instruct-0905",
        messages=[
            {
                "role": "system",
                "content": (
                    "Resuma em portugues os pontos duradouros e o contexto emocional da conversa. "
                    "Nao invente fatos e mantenha o texto curto."
                ),
            },
            {"role": "user", "content": transcript},
        ],
    )
    summary_text = (completion.choices[0].message.content or "").strip()
    if not summary_text:
        return

    if summary is None:
        summary = ConversationSummary(
            conversation_id=conversation_id,
            summary=summary_text,
            message_count_covered=summary_cutoff,
            updated_at=datetime.utcnow(),
        )
        session.add(summary)
        return

    summary.summary = summary_text
    summary.message_count_covered = summary_cutoff
    summary.updated_at = datetime.utcnow()