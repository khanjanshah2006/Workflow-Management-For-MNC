"""
WorkSphere Group 6 Non-Functional Load Test (Locust)
====================================================
Logs in once during test start (respecting the 20 req/min /auth/login limiter)
and shares Bearer tokens across all virtual users.

Modes:
  - Local / authenticated load (default):
      LOCUST_PASSWORD=Password@123 locust -f docs/testing/non-functional/locustfile.py --host http://127.0.0.1:8012 --headless -u 10 -r 2 -t 2m --csv docs/testing/non-functional/locust_local_10u
  - Live read-only /health smoke (when private prod credentials are withheld):
      LOCUST_MODE=live_public locust -f docs/testing/non-functional/locustfile.py --host https://worksphere-api-ku9x.onrender.com --headless -u 10 -r 2 -t 30s --csv docs/testing/non-functional/locust_live_10u
"""

import os
import threading
import urllib.error
import urllib.request
import json
from locust import HttpUser, between, events, task

_TOKEN_LOCK = threading.Lock()
_SHARED_TOKENS: dict[str, str] = {}
_DISCOVERED_IDS: dict[str, int] = {}

LOCUST_MODE = os.environ.get("LOCUST_MODE", "authenticated").strip().lower()
LOCUST_PASSWORD = os.environ.get("LOCUST_PASSWORD", "Password@123")
LOCUST_SHARED_TOKEN = os.environ.get("LOCUST_SHARED_TOKEN", "").strip()


def _http_json(method: str, url: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict | list | None]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        return exc.code, None


@events.test_start.add_listener
def _init_shared_tokens(environment, **kwargs):
    """Authenticate once before users spawn so /auth/login stays below 20/min."""
    if LOCUST_MODE == "live_public":
        return

    host = (environment.host or "http://127.0.0.1:8012").rstrip("/")
    with _TOKEN_LOCK:
        if LOCUST_SHARED_TOKEN:
            _SHARED_TOKENS["employee"] = LOCUST_SHARED_TOKEN
            return

        role_accounts = {
            "employee": "ravi.kumar@company.com",
            "pm": "pm@company.com",
            "exec": "executive@company.com",
            "its": "it.support@company.com",
            "client": "client@acme.com",
            "admin": "admin@company.com",
        }
        for role_key, email in role_accounts.items():
            status_code, payload = _http_json(
                "POST",
                f"{host}/api/v1/auth/login",
                body={"email": email, "password": LOCUST_PASSWORD},
            )
            if status_code == 200 and isinstance(payload, dict) and payload.get("access_token"):
                _SHARED_TOKENS[role_key] = payload["access_token"]

        if "pm" in _SHARED_TOKENS:
            code, prjs = _http_json(
                "GET",
                f"{host}/api/v1/projects",
                headers={"Authorization": f"Bearer {_SHARED_TOKENS['pm']}"},
            )
            if code == 200:
                items = prjs.get("items", []) if isinstance(prjs, dict) else prjs
                if items:
                    _DISCOVERED_IDS["pm_project_id"] = items[0]["project_id"]

        if "client" in _SHARED_TOKENS:
            code, c_prjs = _http_json(
                "GET",
                f"{host}/api/v1/client/projects",
                headers={"Authorization": f"Bearer {_SHARED_TOKENS['client']}"},
            )
            if code == 200 and isinstance(c_prjs, list) and c_prjs:
                _DISCOVERED_IDS["client_project_id"] = c_prjs[0]["project_id"]


class WorkSphereUser(HttpUser):
    wait_time = between(0.4, 1.2)

    def _hdr(self, role_key: str) -> dict[str, str]:
        tok = _SHARED_TOKENS.get(role_key) or _SHARED_TOKENS.get("employee", "")
        return {"Authorization": f"Bearer {tok}"} if tok else {}

    @task(2)
    def health_check(self):
        self.client.get("/health", name="GET /health")

    @task(4)
    def auth_me(self):
        if LOCUST_MODE == "live_public" or not self._hdr("employee"):
            self.client.get("/health", name="GET /health [public]")
            return
        self.client.get("/api/v1/auth/me", headers=self._hdr("employee"), name="GET /api/v1/auth/me")

    @task(5)
    def employee_my_tasks(self):
        if LOCUST_MODE == "live_public" or not self._hdr("employee"):
            return
        self.client.get("/api/v1/tasks/my-tasks", headers=self._hdr("employee"), name="GET /api/v1/tasks/my-tasks")

    @task(3)
    def pm_dashboard(self):
        if LOCUST_MODE == "live_public" or not _SHARED_TOKENS.get("pm"):
            return
        pid = _DISCOVERED_IDS.get("pm_project_id")
        if pid:
            self.client.get(
                f"/api/v1/projects/{pid}/dashboard",
                headers=self._hdr("pm"),
                name="GET /api/v1/projects/{id}/dashboard",
            )

    @task(2)
    def executive_dashboard(self):
        if LOCUST_MODE == "live_public" or not _SHARED_TOKENS.get("exec"):
            return
        self.client.get(
            "/api/v1/executive/dashboard",
            headers=self._hdr("exec"),
            name="GET /api/v1/executive/dashboard",
        )

    @task(3)
    def support_triage_queue(self):
        if LOCUST_MODE == "live_public" or not _SHARED_TOKENS.get("its"):
            return
        self.client.get(
            "/api/v1/support/tickets",
            headers=self._hdr("its"),
            name="GET /api/v1/support/tickets",
        )
        self.client.get(
            "/api/v1/support/tickets/queue/metrics",
            headers=self._hdr("its"),
            name="GET /api/v1/support/tickets/queue/metrics",
        )

    @task(2)
    def client_portal_overview(self):
        if LOCUST_MODE == "live_public" or not _SHARED_TOKENS.get("client"):
            return
        self.client.get(
            "/api/v1/client/projects",
            headers=self._hdr("client"),
            name="GET /api/v1/client/projects",
        )

    @task(1)
    def admin_audit_logs(self):
        if LOCUST_MODE == "live_public" or not _SHARED_TOKENS.get("admin"):
            return
        self.client.get(
            "/api/v1/audit-logs?limit=20",
            headers=self._hdr("admin"),
            name="GET /api/v1/audit-logs",
        )
