from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_home, require_permission
from app.api.schemas import ConversationCreateRequest, ConversationMessageRequest
from app.core.errors import NotFoundError, ValidationError
from app.data.db import get_session
from app.data.models import Home, User
from app.data.repositories import ConversationRepository
from app.strategy import dialogue
from app.strategy.disambiguation import aliases_payload, load_inventory

router = APIRouter(prefix="/assist", tags=["assist"])


async def _owned_conversation(
    session: AsyncSession,
    home: Home,
    user: User,
    conversation_id: int,
):
    conversation = await ConversationRepository(session).get(conversation_id)
    if (
        conversation is None
        or conversation.home_id != home.id
        or conversation.user_id != user.id
    ):
        raise NotFoundError("对话不存在")
    return conversation


@router.get("/aliases")
async def list_aliases(
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("view")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    inventory = await load_inventory(session, home.id)
    return {"items": aliases_payload(inventory)}


@router.post("/conversations")
async def create_conversation(
    payload: ConversationCreateRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("view")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    conversation = await dialogue.create_conversation(
        session, home_id=home.id, user_id=user.id, title=payload.title
    )
    await session.commit()
    await session.refresh(conversation)
    return dialogue.serialize_conversation(conversation)


@router.get("/conversations")
async def list_conversations(
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("view")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    rows = await ConversationRepository(session).list_by_home_user(home.id, user.id)
    return {"items": [dialogue.serialize_conversation(row) for row in rows]}


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: int,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("view")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    conversation = await _owned_conversation(session, home, user, conversation_id)
    messages = await ConversationRepository(session).list_messages(conversation.id)
    return {
        **dialogue.serialize_conversation(conversation),
        "messages": [dialogue.serialize_message(message) for message in messages],
    }


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: int,
    payload: ConversationMessageRequest,
    home: Home = Depends(get_current_home),
    user: User = Depends(require_permission("view")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    conversation = await _owned_conversation(session, home, user, conversation_id)
    text = payload.text.strip()
    if not text:
        raise ValidationError("消息内容不能为空")
    result = await dialogue.handle_message(
        session,
        conversation,
        text=text,
        room_hint=payload.room,
    )
    await session.commit()
    result["conversation"] = dialogue.serialize_conversation(conversation)
    return result
