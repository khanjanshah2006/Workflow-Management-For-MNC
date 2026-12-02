"""User Admin list: names, name search and MFA state (walkthrough bugs 11, 32)."""
from datetime import date

from app.models.employee import Employee
from app.models.enums import CommonStatus, UserType
from app.models.user_account import UserAccount
from tests.test_account_password_and_pm_profile import _account, _headers, client, factory  # noqa: F401


def test_list_shows_names_mfa_and_searches_by_name(client, factory):  # noqa: F811
    admin = _account(factory, "admin@test.com", UserType.ADMIN)
    priya = _account(factory, "hrpriya@test.com", UserType.HR)
    db = factory()
    db.add(Employee(account_id=priya.account_id, emp_code="EMP-1001", full_name="Priya Mehta",
                    email="hrpriya@test.com", designation="HR Manager", date_of_joining=date(2026, 12, 2),
                    status=CommonStatus.ACTIVE))
    db.get(UserAccount, admin.account_id).is_mfa_enabled = True
    db.commit()
    db.close()

    res = client.get("/api/v1/admin/users", params={"search": "Priya"}, headers=_headers(admin))
    assert res.status_code == 200
    items = res.json()["items"]
    assert [i["email"] for i in items] == ["hrpriya@test.com"]
    assert items[0]["full_name"] == "Priya Mehta"

    everyone = {i["email"]: i for i in client.get("/api/v1/admin/users", headers=_headers(admin)).json()["items"]}
    assert everyone["admin@test.com"]["is_mfa_enabled"] is True
    assert everyone["hrpriya@test.com"]["is_mfa_enabled"] is False
