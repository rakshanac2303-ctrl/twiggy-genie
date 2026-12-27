from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import ChatMessageIn, ChatResponseOut
from ..services.agent import run_chat_turn

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponseOut)
async def chat(payload: ChatMessageIn, db: Session = Depends(get_db)):
    return await run_chat_turn(
        db,
        user_id=payload.user_id,
        message=payload.message,
        history=payload.history,
    )
