# External dependencies
from datetime import datetime
from pydantic import BaseModel


class ThreadsRequest(BaseModel):
    ticket_ids: list[str]


class Comment(BaseModel):
    date: datetime | None
    author: str | None
    type: str | None
    text: str | None


class ThreadPayload(BaseModel):
    priority: str | None
    requester_name: str | None
    requester_email: str | None
    parent_super_product_group: str
    org_id: str
    is_escalated: int
    comments: list[Comment]
