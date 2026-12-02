"""Link a CLIENT portal account to the client company with the same email."""
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.client import Client
from app.models.enums import UserType
from app.models.user_account import UserAccount


def link_client_account(db: Session, account: UserAccount) -> Client | None:
    """If the account is a CLIENT and an unlinked client company has its email, link them.

    Flushes but does not commit. Returns the linked client, or None.
    """
    user_type = account.user_type.value if hasattr(account.user_type, "value") else str(account.user_type)
    if user_type != UserType.CLIENT.value:
        return None
    client = (
        db.query(Client)
        .filter(func.lower(Client.email) == account.email.lower(), Client.account_id.is_(None))
        .first()
    )
    if client:
        client.account_id = account.account_id
        db.flush()
    return client
