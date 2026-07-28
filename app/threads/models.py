# External dependencies
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Incident(Base):
    __tablename__ = "vw_td_Incident"
    __table_args__ = {"schema": "dx"}

    Incident_SK = Column(Integer, primary_key=True)
    TicketNumber = Column(String, index=True)


class Priority(Base):
    __tablename__ = "vw_td_Priority"
    __table_args__ = {"schema": "dx"}

    Priority_SK = Column(Integer, primary_key=True)
    Priority = Column(String)


class Requestor(Base):
    __tablename__ = "td_Requestor"
    __table_args__ = {"schema": "dx"}

    Requestor_SK = Column(Integer, primary_key=True)
    RequestorName = Column(String)
    EMAIL = Column(String)


class SuperProductGroup(Base):
    __tablename__ = "vw_td_SuperProductGroup"
    __table_args__ = {"schema": "dx"}

    SuperProductGroup_SK = Column(Integer, primary_key=True)
    ParentSuperProductGroup = Column(String)


class CRMAccount(Base):
    __tablename__ = "vw_td_CRMAccount"
    __table_args__ = {"schema": "dx"}

    Account_SK = Column(Integer, primary_key=True)
    IMSOrgID = Column(String)


class Case(Base):
    """Maps dx.vw_tf_Case.

    Case_SK is assumed as the view's own surrogate key - the source script
    (service.py) never selects it, so this is inferred from the naming
    convention used by every other _SK column here and should be confirmed
    against the actual view definition.
    """

    __tablename__ = "vw_tf_Case"
    __table_args__ = {"schema": "dx"}

    Case_SK = Column(Integer, primary_key=True)
    Incident_SK = Column(Integer, ForeignKey(Incident.Incident_SK))
    Priority_SK = Column(Integer, ForeignKey(Priority.Priority_SK))
    Requestor_SK = Column(Integer, ForeignKey(Requestor.Requestor_SK))
    SuperProductGroup_SK = Column(
        Integer, ForeignKey(SuperProductGroup.SuperProductGroup_SK)
    )
    Account_SK = Column(Integer, ForeignKey(CRMAccount.Account_SK))
    IsEscalated_SK = Column(Integer)

    incident = relationship("Incident")
    priority = relationship("Priority")
    requestor = relationship("Requestor")
    super_product_group = relationship("SuperProductGroup")
    account = relationship("CRMAccount")


class EmailNote(Base):
    __tablename__ = "vw_tbl_EmailNotes"
    __table_args__ = {"schema": "dx"}

    Notes_SK = Column(Integer, primary_key=True)
    TicketNumber = Column(String, index=True)
    createdon = Column(DateTime)
    createdbyname = Column(String)
    EmailSource = Column(String)
    description = Column(String)
