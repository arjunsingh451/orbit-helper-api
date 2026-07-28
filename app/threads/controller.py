# External dependencies
from typing import Annotated
from fastapi import APIRouter, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

# Internal dependencies
from .exceptions import ThreadsNotFound
from .schemas import ThreadPayload, ThreadsRequest
from .service import ThreadsService

router = APIRouter(prefix="/threads", tags=["threads"])


@router.get("", response_model=dict[str, ThreadPayload])
def get_threads(request: Annotated[ThreadsRequest, Query()]) -> JSONResponse:
    service = ThreadsService()

    try:
        threads = service.get_threads(request.ticket_ids)
    except ThreadsNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return JSONResponse(content=jsonable_encoder(threads))
