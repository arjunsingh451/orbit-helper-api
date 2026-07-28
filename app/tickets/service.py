# External dependencies
from datetime import datetime

# Internal dependencies
from app.shared.config import get_settings
from .utils import get_connection_builder, prettify_header
from .repository import get_dax
from .exceptions import ReactiveTicketsNotFound

config = get_settings()


class ReactiveTicketsService:
    def __init__(self):
        self.connection_builder = get_connection_builder()
        self.connection_url = (
            f"Data Source={config.SSAS_SERVER};Initial Catalog={config.SSAS_MODEL}"
        )

    def get_reactive_tickets(self, start_timestamp: datetime, end_timestamp: datetime):
        dax = get_dax(start_timestamp, end_timestamp)

        with self.connection_builder(conn_str=self.connection_url) as conn:
            with conn.cursor().execute(dax) as cursor:
                if not cursor.description:
                    raise ReactiveTicketsNotFound("No reactive tickets were found.")

                headers = [prettify_header(col.name) for col in cursor.description]
                for row in cursor.fetchall():
                    yield dict(zip(headers, row))
