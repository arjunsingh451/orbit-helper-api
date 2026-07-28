# External dependencies
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Internal dependencies
from app.shared.config import get_settings
from .exceptions import ThreadsNotFound
from .repository import TYPE_MAP, build_threads_query

config = get_settings()


class ThreadsService:
    def __init__(self):
        conn_str = (
            f"mssql+pyodbc:///?odbc_connect="
            f"DRIVER={{SQL Server}};"
            f"SERVER={config.DATABASE_SERVER};"
            f"DATABASE={config.DATABASE_NAME};"
            f"Trusted_Connection=yes;"
        )
        self.engine = create_engine(conn_str, pool_pre_ping=True)

    def get_threads(self, ticket_ids: list[str]) -> dict:
        query = build_threads_query(ticket_ids)

        with Session(self.engine) as session:
            rows = session.execute(query).all()

        if not rows:
            raise ThreadsNotFound("No threads were found for the given ticket ID(s).")

        payload: dict = {}
        for row in rows:
            thread = payload.setdefault(
                row.TicketNumber,
                {
                    "priority": row.Priority,
                    "requester_name": row.RequestorName,
                    "requester_email": row.RequesterEmail,
                    "parent_super_product_group": row.ParentSuperProductGroup
                    or "Unknown",
                    "org_id": row.IMS_ORG_ID or "",
                    "is_escalated": row.is_escalated,
                    "comments": [],
                },
            )
            thread["comments"].append(
                {
                    "date": row.createdon,
                    "author": row.createdbyname,
                    "type": TYPE_MAP.get(row.EmailSource, row.EmailSource),
                    "text": row.description,
                }
            )

        return payload
