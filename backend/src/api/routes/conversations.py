import logging

from backend.src.api.deps import (
    get_conversations_service,
    get_conversations_ws_service,
    get_current_user,
)
from backend.src.application.conversations_service import ConversationsService
from backend.src.application.conversations_ws_service import ConversationsWsService
from backend.src.infra.ws.connection_manager import manager
from backend.src.models.users import Users
from backend.src.schemas.conversations import (
    ConversationListResponse,
    ConversationResponse,
    MessageCreate,
    MessageListResponse,
    MessageResponse,
)
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from starlette import status

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "",
    response_model=ConversationListResponse,
    summary="Список переписок текущего пользователя",
    description="Возвращает все переписки, доступные текущему пользователю через его матчи.",
)
async def get_conversations(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    current_user: Users = Depends(get_current_user),
    service: ConversationsService = Depends(get_conversations_service),
):
    return await service.get_conversations(page=page, size=size, user_id=current_user.id)


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
    summary="Получить переписку по ID",
    description="Доступна только участникам соответствующего матча.",
)
async def get_conversation(
    conversation_id: str,
    current_user: Users = Depends(get_current_user),
    service: ConversationsService = Depends(get_conversations_service),
):
    return await service.get_conversation(conversation_id=conversation_id, user_id=current_user.id)


@router.get(
    "/{conversation_id}/messages",
    response_model=MessageListResponse,
    summary="Сообщения переписки",
    description="Возвращает постраничный список сообщений, отсортированных по времени.",
)
async def get_messages(
    conversation_id: str,
    page: int = Query(0, ge=0),
    size: int = Query(50, ge=1, le=200),
    current_user: Users = Depends(get_current_user),
    service: ConversationsService = Depends(get_conversations_service),
):
    return await service.get_messages(
        conversation_id=conversation_id,
        page=page,
        size=size,
        user_id=current_user.id,
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Отправить сообщение (HTTP)",
    description="Добавляет сообщение в переписку. Переписка должна быть активной. "
    "Для real-time используйте WebSocket на /{conversation_id}/ws.",
)
async def send_message(
    conversation_id: str,
    body: MessageCreate,
    current_user: Users = Depends(get_current_user),
    service: ConversationsService = Depends(get_conversations_service),
):
    return await service.send_message(
        conversation_id=conversation_id,
        user_id=current_user.id,
        message_text=body.message_text,
    )


@router.post(
    "/{conversation_id}/close",
    response_model=ConversationResponse,
    summary="Закрыть переписку",
    description="Закрывает переписку и связанный матч. Доступно участникам.",
)
async def close_conversation(
    conversation_id: str,
    current_user: Users = Depends(get_current_user),
    service: ConversationsService = Depends(get_conversations_service),
):
    return await service.close_conversation(
        conversation_id=conversation_id, user_id=current_user.id
    )


@router.websocket("/{conversation_id}/ws")
async def conversation_ws(
    websocket: WebSocket,
    conversation_id: str,
    token: str = Query(...),
    ws_service: ConversationsWsService = Depends(get_conversations_ws_service),
):
    """WebSocket for real-time messaging within a conversation.

    Connect: ws://host/api/v1/conversations/{id}/ws?token=<access_token>

    Incoming:  {"type": "message", "text": "..."}
    Outgoing:  {"type": "message", "id": "...", "sender_user_id": "...", "text": "...", "created_at": "..."}
               {"type": "error", "code": "..."}
               {"type": "conversation_closed"}
    """
    try:
        ws_user_id = await ws_service.authenticate_connection(
            conversation_id=conversation_id,
            token=token,
        )
    except Exception:
        await websocket.close(code=4001, reason="unauthorized")
        return

    await manager.connect(conversation_id, websocket)

    try:
        while True:
            raw = await websocket.receive_json()
            error = await ws_service.process_incoming_message(
                conversation_id=conversation_id,
                user_id=ws_user_id,
                raw_payload=raw,
            )
            if error is not None:
                await websocket.send_json(error.model_dump(mode="json", exclude_none=True))

    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(conversation_id, websocket)
