"""Admin-only simulation and observability endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.commentary_service import commentary_service
from app.core.config import settings
from app.core.deps import require_admin
from app.core.redis_client import redis_manager
from app.database.session import get_db
from app.models.ball import Ball
from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.ball import BallOut
from app.services.ball_service import record_next_simulated_ball
from app.services.scoring_service import ball_to_schema
from app.simulator.demo_simulator import demo_simulator
from app.websocket.manager import ws_manager

router = APIRouter(tags=["admin"])


class SimulateRequest(BaseModel):
    outcome: Optional[str] = None


@router.post("/api/matches/{match_id}/simulate", response_model=BallOut)
async def trigger_simulate(
    match_id: str,
    payload: Optional[SimulateRequest] = None,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Force the next simulated delivery immediately (server-enforced admin role)."""
    forced = payload.outcome if payload else None
    try:
        return await record_next_simulated_ball(db, match_id, forced_outcome=forced)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))


@router.get("/api/admin/status")
async def admin_status(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Return simulator health, commentary queue observability, counts, and recent balls."""
    match_id = settings.DEMO_MATCH_ID
    match = await db.get(Match, match_id)

    total_users = int((await db.execute(select(func.count(User.id)))).scalar_one())
    total_balls = int(
        (await db.execute(select(func.count(Ball.id)).where(Ball.match_id == match_id))).scalar_one()
    )
    pending_commentary = int(
        (
            await db.execute(
                select(func.count(Ball.id)).where(
                    Ball.match_id == match_id, Ball.commentary_status == "pending"
                )
            )
        ).scalar_one()
    )
    total_predictions = int(
        (
            await db.execute(
                select(func.count(Prediction.id)).where(Prediction.match_id == match_id)
            )
        ).scalar_one()
    )
    total_messages = int(
        (
            await db.execute(
                select(func.count(ChatMessage.id)).where(ChatMessage.match_id == match_id)
            )
        ).scalar_one()
    )

    recent_q = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id)
        .order_by(desc(Ball.seq))
        .limit(15)
    )
    recent_balls = [ball_to_schema(b).model_dump(mode="json") for b in recent_q.scalars().all()]

    return {
        "simulator": demo_simulator.status(),
        "commentary": {**commentary_service.status(), "pending_in_db": pending_commentary},
        "infrastructure": {
            "database": "postgresql" if settings.is_postgres else "sqlite",
            "redis_connected": redis_manager.is_available,
            "active_ws_connections": ws_manager.total_connections(),
            "ai_provider": settings.AI_PROVIDER,
        },
        "match": {
            "id": match.id if match else match_id,
            "title": match.title if match else settings.DEMO_MATCH_TITLE,
            "status": match.status if match else "missing",
            "current_innings": match.current_innings if match else 1,
            "current_over": match.current_over if match else 1,
            "next_seq": match.next_seq if match else 1,
        },
        "metrics": {
            "total_users": total_users,
            "total_balls": total_balls,
            "total_predictions": total_predictions,
            "total_chat_messages": total_messages,
        },
        "recent_balls": recent_balls,
    }
