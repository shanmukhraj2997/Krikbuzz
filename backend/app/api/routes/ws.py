"""Real-time WebSocket endpoint: /ws?matchId=demo&since=0"""

from fastapi import APIRouter, Query, WebSocket

from app.database.session import AsyncSessionLocal
from app.websocket.manager import ws_manager

router = APIRouter(tags=["websocket"])


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str = Query(default="demo"),
    since: int = Query(default=0, ge=0),
):
    await ws_manager.handle_client(
        websocket=websocket,
        match_id=matchId,
        since=since,
        session_factory=AsyncSessionLocal,
    )
