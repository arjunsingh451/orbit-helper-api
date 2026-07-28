# External dependencies
from datetime import datetime

from pydantic import BaseModel


class ReactiveTickets(BaseModel):
    dynamics_id: str
    org_id: str


class ReactiveTicketsRequest(BaseModel):
    start_timestamp: datetime
    end_timestamp: datetime


class ReactiveTicketResponse(BaseModel):
    dynamics_id: str
    org_id: str
