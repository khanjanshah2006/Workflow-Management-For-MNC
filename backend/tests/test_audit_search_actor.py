"""Audit log: actor shown, search covers action/IP/actor, export logged as EXPORT (bugs 17, 22, 24)."""
from datetime import date

from app.core.audit import write_audit_log
from app.models.audit_log import AuditLog
from app.models.employee import Employee
from app.models.enums import AuditAction, CommonStatus, UserType
from tests.test_account_password_and_pm_profile import _account, _headers, client, factory  # noqa: F401


def test_audit_actor_search_and_export_action(client, factory):  # noqa: F811
    admin = _account(factory, "adminkhanjan@test.com", UserType.ADMIN)
    db = factory()
    db.add(Employee(account_id=admin.account_id, emp_code="EMP-1", full_name="Khanjan Shah",
                    email="adminkhanjan@test.com", designation="Admin", date_of_joining=date(2026, 12, 1),
                    status=CommonStatus.ACTIVE))
    db.commit()
    write_audit_log(db=db, action=AuditAction.LOGIN, entity_name="USER_ACCOUNT", entity_ref_id=str(admin.account_id),
                    account_id=admin.account_id, new_value={"status": "SUCCESS"}, ip_address="14.99.144.2")
    write_audit_log(db=db, action=AuditAction.UPDATE, entity_name="TASK_OVERDUE_SWEEP", entity_ref_id="sweep",
                    account_id=None, new_value={"flagged": 0}, ip_address="20.1.2.3")
    db.close()
    h = _headers(admin)

    def search(q):
        return client.get("/api/v1/audit-logs", params={"q": q}, headers=h).json()["items"]

    login = search("login")
    assert [i["action"] for i in login] == ["LOGIN"]
    assert login[0]["actor_email"] == "adminkhanjan@test.com" and login[0]["actor_name"] == "Khanjan Shah"
    assert [i["entity_name"] for i in search("14.99.144")] == ["USER_ACCOUNT"]
    assert [i["action"] for i in search("Khanjan")] == ["LOGIN"]

    export = client.get("/api/v1/audit-logs/export", headers=h)
    assert export.status_code == 200
    db = factory()
    row = db.query(AuditLog).filter(AuditLog.entity_name == "AUDIT_LOG").one()
    action = row.action.value if hasattr(row.action, "value") else row.action
    assert action == "EXPORT" and row.ip_address
    db.close()
