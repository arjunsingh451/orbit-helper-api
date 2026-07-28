# External dependencies
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

# Internal dependencies
from .exceptions import DLLNotFoundException, ReactiveTicketsNotFound
from .schemas import ReactiveTicketsRequest
from .service import ReactiveTicketsService

router = APIRouter(prefix="/reactive-tickets", tags=["reactive-tickets"])

# Documentation-only shape of a row yielded by ReactiveTicketsService - not
# enforced as a response_model, since column types coming back from the SSAS
# cube aren't known ahead of time. Keep the property names in sync with the
# SUMMARIZECOLUMNS projection in repository.get_dax.
_REACTIVE_TICKET_ROW_SCHEMA = {
    "type": "object",
    "properties": {
        column: {}
        for column in (
            "IMS Org ID",
            "Ticket Number",
            "ParentSuperProductGroup",
            "Account Name",
            "Created DateTime",
        )
    },
}


@router.get(
    "",
    responses={
        200: {
            "description": "Rows returned by the reactive-tickets cube query.",
            "content": {
                "application/json": {
                    "schema": {"type": "array", "items": _REACTIVE_TICKET_ROW_SCHEMA}
                }
            },
        }
    },
)
def get_reactive_tickets(
    request: Annotated[ReactiveTicketsRequest, Query()],
) -> JSONResponse:
    service = ReactiveTicketsService()

    try:
        tickets = list(
            service.get_reactive_tickets(
                request.start_timestamp, request.end_timestamp
            )
        )
    except ReactiveTicketsNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DLLNotFoundException as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return JSONResponse(content=jsonable_encoder(tickets))
