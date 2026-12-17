"""Upload company documents (editors and admins only)."""
from fastapi import APIRouter, Depends, UploadFile, File

from .. import services
from ..config import Settings
from ..repo import Repo
from ..schemas import DocumentOut
from ..security import Caller, require_role_limited
from .deps import get_repo, get_settings

router = APIRouter(tags=["documents"])
can_write = require_role_limited("editor", "admin")
can_read = require_role_limited("reader", "editor", "admin")


@router.post("/documents", response_model=DocumentOut, status_code=201)
async def upload(file: UploadFile = File(...), caller: Caller = Depends(can_write),
                 settings: Settings = Depends(get_settings), repo: Repo = Depends(get_repo)):
    """Upload a .md or .txt file. We read at most limit+1 bytes so a huge file never fills memory."""
    data = await file.read(settings.max_upload_bytes + 1)  # one extra byte reveals "too big"
    row = services.save_upload(settings, repo, caller.name, file.filename or "", data)
    return DocumentOut(id=row.id, original_name=row.original_name, size_bytes=row.size_bytes, created_at=row.created_at)


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(caller: Caller = Depends(can_read), repo: Repo = Depends(get_repo)):
    """List uploaded documents."""
    return [DocumentOut(id=r.id, original_name=r.original_name, size_bytes=r.size_bytes, created_at=r.created_at)
            for r in repo.list_documents()]
