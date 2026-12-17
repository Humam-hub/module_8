"""Ask questions about the documents and read the stored history."""
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from .. import services
from ..config import Settings
from ..errors import AppError
from ..providers import Provider, stream_words
from ..repo import Repo
from ..schemas import QuestionIn, QuestionOut
from ..security import Caller, require_role_limited
from .deps import get_provider, get_repo, get_settings

router = APIRouter(tags=["questions"])
any_caller = require_role_limited("reader", "editor", "admin")  # every role may ask and read
admin_only = require_role_limited("admin")  # only admins may delete


def to_out(row) -> QuestionOut:
    """Convert a database row into the public schema (hides internal columns)."""
    return QuestionOut(id=row.id, text=row.text, answer=row.answer, sources=[s for s in row.sources.split(",") if s],
                       provider=row.provider, created_at=row.created_at)


@router.post("/questions", response_model=QuestionOut, status_code=201)
def ask(body: QuestionIn, caller: Caller = Depends(any_caller), settings: Settings = Depends(get_settings),
        repo: Repo = Depends(get_repo), provider: Provider = Depends(get_provider)):
    """Ask a question: retrieve passages, call the model, store and return the answer."""
    return to_out(services.answer_question(settings, repo, provider, caller.name, body.text, body.top_k))


@router.get("/questions", response_model=list[QuestionOut])
def list_questions(limit: int = Query(10, ge=1, le=50), offset: int = Query(0, ge=0),
                   caller: Caller = Depends(any_caller), repo: Repo = Depends(get_repo)):
    """History. Readers and editors see their own questions; admins see everyone's."""
    owner = None if caller.role == "admin" else caller.name  # least privilege
    return [to_out(r) for r in repo.list_questions(owner, limit, offset)]


@router.get("/questions/{question_id}", response_model=QuestionOut)
def get_question(question_id: int, caller: Caller = Depends(any_caller), repo: Repo = Depends(get_repo)):
    """One stored answer. Someone else's question looks like 'not found' (no information leak)."""
    row = repo.get_question(question_id)
    if row is None or (caller.role != "admin" and row.caller != caller.name):
        raise AppError("QUESTION_NOT_FOUND", "No such question", 404)
    return to_out(row)


@router.delete("/questions/{question_id}", status_code=204)
def delete_question(question_id: int, caller: Caller = Depends(admin_only), repo: Repo = Depends(get_repo)):
    """Admins can delete a stored question (data retention)."""
    if not repo.delete_question(question_id):
        raise AppError("QUESTION_NOT_FOUND", "No such question", 404)


@router.post("/ask/stream")
def ask_stream(body: QuestionIn, caller: Caller = Depends(any_caller), settings: Settings = Depends(get_settings),
               provider: Provider = Depends(get_provider)):
    """Stream the answer word by word as server-sent events (demonstration of streaming)."""
    passages = services.find_passages(settings, body.text, body.top_k)
    answer = services.call_provider(settings, provider, body.text, passages)  # errors happen BEFORE streaming starts

    def events():
        for piece in stream_words(answer):
            yield f"data: {piece.strip()}\n\n"  # one SSE event per word
        yield "data: [DONE]\n\n"  # tell the client we are finished

    return StreamingResponse(events(), media_type="text/event-stream")
