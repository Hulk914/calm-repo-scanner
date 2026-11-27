"""Q&A has a response deadline independent of provider timeouts and retry waiting."""

import asyncio
from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.api.routers.scans import require_scan
from app.api.schemas.scans import QuestionRequest
from app.core.config import get_settings
from app.services.question_service import answer_question

router = APIRouter(tags=["architecture questions"])


@router.post("/scans/{scan_id}/ask")
async def ask(scan_id: UUID, request: QuestionRequest):
    if len(request.question) > get_settings().question_max_chars:
        raise HTTPException(422, detail={"code": "QUESTION_TOO_LONG", "message": "Question exceeds the configured limit"})
    scan = await asyncio.to_thread(require_scan, scan_id)
    try:
        return await asyncio.wait_for(asyncio.to_thread(answer_question, scan, request.question),
                                       timeout=get_settings().qa_deadline_seconds)
    except TimeoutError:
        return {"source": "AI_UNAVAILABLE", "answer": "The question exceeded its processing deadline. Try a supported factual question.",
                "reason": "DEADLINE_EXCEEDED", "evidence": [], "evidence_ids": []}
