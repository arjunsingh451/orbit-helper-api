# External dependencies
from sqlalchemy import Select, case, select

# Internal dependencies
from .models import CRMAccount, Case, EmailNote, Incident, Priority, Requestor, SuperProductGroup

# Only fetch tickets belonging to these product groups.
PRODUCT_FILTER = [
    "AEP",
]

# EmailSource -> human-readable note type
TYPE_MAP = {
    "ent_customernote": "customer-facing",
    "ent_internalnotes": "internal-note",
}


def build_threads_query(ticket_ids: list[str]) -> Select:
    return (
        select(
            EmailNote.TicketNumber,
            EmailNote.createdon,
            EmailNote.createdbyname,
            EmailNote.EmailSource,
            EmailNote.description,
            Priority.Priority,
            Requestor.RequestorName,
            Requestor.EMAIL.label("RequesterEmail"),
            SuperProductGroup.ParentSuperProductGroup,
            CRMAccount.IMSOrgID.label("IMS_ORG_ID"),
            case((Case.IsEscalated_SK == 1, 1), else_=0).label("is_escalated"),
        )
        .join(Incident, Incident.TicketNumber == EmailNote.TicketNumber)
        .join(Case, Case.Incident_SK == Incident.Incident_SK)
        .join(Priority, Priority.Priority_SK == Case.Priority_SK)
        .outerjoin(Requestor, Requestor.Requestor_SK == Case.Requestor_SK)
        .outerjoin(
            SuperProductGroup,
            SuperProductGroup.SuperProductGroup_SK == Case.SuperProductGroup_SK,
        )
        .outerjoin(CRMAccount, CRMAccount.Account_SK == Case.Account_SK)
        .where(
            EmailNote.TicketNumber.isnot(None),
            EmailNote.description.isnot(None),
            EmailNote.TicketNumber.in_(ticket_ids),
            SuperProductGroup.ParentSuperProductGroup.in_(PRODUCT_FILTER),
        )
        .order_by(EmailNote.TicketNumber, EmailNote.createdon.asc())
    )
