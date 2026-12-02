"""Client companies (walkthrough bug 36).

Projects require a client, but nothing in the app could create one. Admin, HR
and PMs can now list and add client companies. If a CLIENT portal account with
the same email already exists, the new client is linked to it.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import roles
from app.core.audit import write_audit_log
from app.core.rbac import require_role
from app.db.session import get_db
from app.models.client import Client
from app.models.enums import AuditAction, CommonStatus, UserType
from app.models.user_account import UserAccount

router = APIRouter(prefix="/api/v1/clients", tags=["Clients"])

client_managers = require_role([roles.ADMIN, roles.HR, roles.PM])


class ClientCreate(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    contact_person: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = Field(None, max_length=1000)


class ClientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    client_id: int
    company_name: str
    contact_person: str
    email: str
    phone: Optional[str] = None
    address: Optional[str] = None
    status: CommonStatus
    has_portal_account: bool = False


def _to_response(client: Client) -> ClientResponse:
    data = ClientResponse.model_validate(client)
    data.has_portal_account = client.account_id is not None
    return data


@router.get("", response_model=List[ClientResponse], summary="List client companies")
def list_clients(
    db: Session = Depends(get_db),
    _: UserAccount = Depends(client_managers),
) -> List[ClientResponse]:
    clients = db.query(Client).order_by(func.lower(Client.company_name)).all()
    return [_to_response(c) for c in clients]


@router.post(
    "",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a client company",
)
def create_client(
    payload: ClientCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(client_managers),
) -> ClientResponse:
    email = payload.email.strip().lower()
    if db.query(Client).filter(func.lower(Client.email) == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A client with this email already exists.")
    name = payload.company_name.strip()
    if db.query(Client).filter(func.lower(Client.company_name) == name.lower()).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A client with this company name already exists.")

    portal = (
        db.query(UserAccount)
        .filter(func.lower(UserAccount.email) == email, UserAccount.user_type == UserType.CLIENT)
        .first()
    )
    client = Client(
        account_id=portal.account_id if portal else None,
        company_name=name,
        contact_person=payload.contact_person.strip(),
        email=email,
        phone=payload.phone.strip() if payload.phone else None,
        address=payload.address.strip() if payload.address else None,
        status=CommonStatus.ACTIVE,
    )
    db.add(client)
    db.flush()
    write_audit_log(
        db=db,
        action=AuditAction.CREATE,
        entity_name="CLIENT",
        entity_ref_id=str(client.client_id),
        account_id=current_user.account_id,
        new_value={"company_name": client.company_name, "email": client.email},
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    db.refresh(client)
    return _to_response(client)


# ---------------------------------------------------------------------------
# Project managers, for the "Project manager" picker in Create Project.
# ---------------------------------------------------------------------------
from app.models.project_manager import ProjectManager  # noqa: E402

pm_router = APIRouter(prefix="/api/v1/project-managers", tags=["Clients"])


class ProjectManagerOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pm_id: int
    full_name: str
    email: str


@pm_router.get("", response_model=List[ProjectManagerOption], summary="List project managers")
def list_project_managers(
    db: Session = Depends(get_db),
    _: UserAccount = Depends(require_role([roles.ADMIN, roles.PM])),
) -> List[ProjectManagerOption]:
    rows = (
        db.query(ProjectManager)
        .filter(ProjectManager.status == CommonStatus.ACTIVE)
        .order_by(func.lower(ProjectManager.full_name))
        .all()
    )
    return [ProjectManagerOption.model_validate(r) for r in rows]
