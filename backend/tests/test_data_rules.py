"""Regression tests for the round-2 data-rule fixes.

E-14 task dates and milestone, E-15 done tasks locked, R2-8 assignment notice,
R2-12 submit sets 100%, R2-48 reassign message, E-16 deactivation with open
tasks, E-21 project input, E-22 completing with open tasks, E-23 duplicate
milestones, G-16 one lead per team, G-4 clients and elevated access, E-6 and
R2-2 input checks.
"""
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.core.validators import validate_joining_date, validate_person_name, validate_phone
from app.features.employees.schemas import EmployeeCreate
from app.models.enums import TaskStatus
from app.models.notification import Notification
from app.models.task import Task

from tests.test_access_scoping import _h, client, factory, world  # noqa: F401


def _task_body(ids, **extra):
    body = {"project_id": ids["proj_a"], "team_id": ids["team"], "title": "New work"}
    body.update(extra)
    return body


def test_task_milestone_must_belong_to_project(client, world):
    acc, ids = world
    mid = client.post(
        f"/api/v1/projects/{ids['proj_b']}/milestones",
        json={"title": "B1", "target_date": "2026-06-01"}, headers=_h(acc["pm_b"]),
    ).json()["id"]
    resp = client.post("/api/v1/tasks", json=_task_body(ids, milestone_id=mid), headers=_h(acc["pm_a"]))
    assert resp.status_code == 400
    assert "another project" in resp.json()["detail"]


def test_task_dates_must_fit_project_and_not_be_past(client, world):
    acc, ids = world
    past = (date.today() - timedelta(days=3)).isoformat()
    assert client.post("/api/v1/tasks", json=_task_body(ids, due_date=past), headers=_h(acc["pm_a"])).status_code == 400
    early = client.post("/api/v1/tasks", json=_task_body(ids, start_date="2025-01-01"), headers=_h(acc["pm_a"]))
    assert early.status_code == 400 and "before the project starts" in early.json()["detail"]
    late = client.post("/api/v1/tasks", json=_task_body(ids, due_date="2030-01-01"), headers=_h(acc["pm_a"]))
    assert late.status_code == 400 and "after the project ends" in late.json()["detail"]
    ok_due = (date.today() + timedelta(days=5)).isoformat()
    assert client.post("/api/v1/tasks", json=_task_body(ids, due_date=ok_due), headers=_h(acc["pm_a"])).status_code == 201


def test_create_with_assignee_notifies_them(client, world, factory):
    acc, ids = world
    resp = client.post(
        "/api/v1/tasks", json=_task_body(ids, assigned_to=ids["emp_dev"]), headers=_h(acc["pm_a"])
    )
    assert resp.status_code == 201
    db = factory()
    assert db.query(Notification).filter(Notification.account_id == acc["dev"].account_id).count() == 1


def test_done_task_is_locked(client, world, factory):
    acc, ids = world
    db = factory()
    task = db.get(Task, ids["task"])
    task.status = TaskStatus.DONE
    db.commit()
    prog = client.put(
        f"/api/v1/tasks/{ids['task']}/progress",
        json={"status": "IN_PROGRESS", "progress_pct": 10}, headers=_h(acc["dev"]),
    )
    assert prog.status_code == 409
    re = client.put(
        f"/api/v1/tasks/{ids['task']}/reassign",
        json={"new_assignee_id": ids["emp_outsider"], "reason": "needs a different person"},
        headers=_h(acc["pm_a"]),
    )
    assert re.status_code == 409


def test_submit_sets_progress_to_100(client, world, factory):
    acc, ids = world
    db = factory()
    task = db.get(Task, ids["task"])
    task.status = TaskStatus.IN_PROGRESS
    task.progress_pct = 40
    db.commit()
    resp = client.post(
        f"/api/v1/tasks/{ids['task']}/submit", data={"remarks": "finished"}, headers=_h(acc["dev"])
    )
    assert resp.status_code in (200, 201), resp.text
    db = factory()
    assert db.get(Task, ids["task"]).progress_pct == 100


def test_cannot_deactivate_user_with_open_tasks(client, world):
    acc, ids = world
    resp = client.patch(
        f"/api/v1/admin/users/{acc['dev'].account_id}/status", json={"is_active": False}, headers=_h(acc["admin"])
    )
    assert resp.status_code == 409
    assert "open task" in resp.json()["detail"]
    # someone with no tasks can be deactivated
    ok = client.patch(
        f"/api/v1/admin/users/{acc['outsider'].account_id}/status", json={"is_active": False}, headers=_h(acc["admin"])
    )
    assert ok.status_code == 200


def test_project_input_and_pm_identity(client, world):
    acc, ids = world
    base = {"project_code": "PX-1", "name": "X", "start_date": "2026-02-01", "client_id": 1}
    blank = client.post("/api/v1/projects", json={**base, "project_code": "  ", "name": "  "}, headers=_h(acc["pm_a"]))
    assert blank.status_code == 422
    other_pm = client.post("/api/v1/projects", json={**base, "name": "Valid name", "pm_id": 2}, headers=_h(acc["pm_a"]))
    assert other_pm.status_code == 403


def test_completing_project_with_open_tasks_needs_confirmation(client, world):
    acc, ids = world
    pid = ids["proj_a"]
    assert client.put(f"/api/v1/projects/{pid}/status", json={"status": "ACTIVE"}, headers=_h(acc["pm_a"])).status_code == 200
    blocked = client.put(f"/api/v1/projects/{pid}/status", json={"status": "COMPLETED"}, headers=_h(acc["pm_a"]))
    assert blocked.status_code == 409
    done = client.put(
        f"/api/v1/projects/{pid}/status", json={"status": "COMPLETED", "confirm": True}, headers=_h(acc["pm_a"])
    )
    assert done.status_code == 200


def test_duplicate_milestone_title_conflicts(client, world):
    acc, ids = world
    url = f"/api/v1/projects/{ids['proj_a']}/milestones"
    body = {"title": "Launch", "target_date": "2026-06-01"}
    assert client.post(url, json=body, headers=_h(acc["pm_a"])).status_code == 201
    assert client.post(url, json={**body, "title": " launch "}, headers=_h(acc["pm_a"])).status_code == 409


def test_one_person_leads_one_active_project_team(client, world):
    acc, ids = world
    resp = client.post(
        f"/api/v1/projects/{ids['proj_a']}/teams",
        json={"name": "Second", "lead_emp_id": ids["emp_dev"]}, headers=_h(acc["pm_a"]),
    )
    assert resp.status_code == 201  # dev leads nothing yet
    again = client.post(
        f"/api/v1/projects/{ids['proj_a']}/teams",
        json={"name": "Third", "lead_emp_id": ids["emp_dev"]}, headers=_h(acc["pm_a"]),
    )
    assert again.status_code == 409


def test_elevated_access_not_for_clients(client, world):
    acc, ids = world
    expires = (date.today() + timedelta(days=3)).isoformat() + "T12:00:00"
    resp = client.post(
        "/api/v1/admin/elevated-access",
        json={"user_id": str(acc["client_a"].account_id), "granted_role": "HR", "expires_at": expires,
              "reason": "temporary cover for leave"},
        headers=_h(acc["admin"]),
    )
    assert resp.status_code == 403


def test_validators():
    assert validate_phone(" ") is None
    assert validate_phone("+91 98765 43210")
    for bad in ("abc", "12", "+" + "9" * 20):
        with pytest.raises(ValueError):
            validate_phone(bad)
    with pytest.raises(ValueError):
        validate_person_name("   ")
    with pytest.raises(ValueError):
        validate_person_name("1234")
    assert validate_person_name("  Asha   Rao ") == "Asha Rao"
    with pytest.raises(ValueError):
        validate_joining_date(date(1900, 1, 1))
    with pytest.raises(ValueError):
        validate_joining_date(date.today() + timedelta(days=800))
    with pytest.raises(ValidationError):
        EmployeeCreate(full_name="  ", email="a@scope-example.com", designation="Dev", date_of_joining=date.today())
