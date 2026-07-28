# External dependencies
from datetime import datetime


def get_dax(start_timestamp: datetime, end_timestamp: datetime) -> str:
    return f"""
EVALUATE
CALCULATETABLE(
    SUMMARIZECOLUMNS(
        'CRM Account'[IMS Org ID],
        'Incident'[Ticket Number],
        'Super Product Group'[ParentSuperProductGroup],
        'CRM Account'[Account Name],
        'Incident'[Created DateTime]
    ),
    'Date'[Fiscal Date] >= DATE({start_timestamp.year},{start_timestamp.month},{start_timestamp.day}),
    'Date'[Fiscal Date] <= DATE({end_timestamp.year},{end_timestamp.month},{end_timestamp.day}),
)
ORDER BY 'Incident'[Created DateTime]
""".strip()
