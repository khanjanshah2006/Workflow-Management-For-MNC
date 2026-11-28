import pytest

from scripts.seed_wave3_demo import PUBLIC_DEMO_PASSWORDS, resolve_seed_target

PG_URL = "postgresql://seeder:url-secret@db.example.invalid:5432/wms"
CUSTOM_PASSWORD = "Custom-Seed-Pass-9"
FLAG = {"SEED_ALLOW_NON_SQLITE": "1"}


def test_sqlite_without_seed_password_uses_public_default():
    assert resolve_seed_target("sqlite:///wms_dev.db", {}) == "Password@123"


def test_sqlite_uses_seed_password_when_set():
    assert resolve_seed_target("sqlite:///wms_dev.db", {"SEED_PASSWORD": CUSTOM_PASSWORD}) == CUSTOM_PASSWORD


def test_non_sqlite_without_flag_is_refused():
    with pytest.raises(SystemExit):
        resolve_seed_target(PG_URL, {})


def test_non_sqlite_with_flag_requires_seed_password():
    with pytest.raises(SystemExit):
        resolve_seed_target(PG_URL, dict(FLAG))


@pytest.mark.parametrize("password", sorted(PUBLIC_DEMO_PASSWORDS))
def test_non_sqlite_rejects_public_demo_passwords(password):
    with pytest.raises(SystemExit):
        resolve_seed_target(PG_URL, {**FLAG, "SEED_PASSWORD": password})


def test_non_sqlite_with_custom_password_returns_it():
    assert resolve_seed_target(PG_URL, {**FLAG, "SEED_PASSWORD": CUSTOM_PASSWORD}) == CUSTOM_PASSWORD


@pytest.mark.parametrize("environ", [
    {"SEED_PASSWORD": CUSTOM_PASSWORD},
    {**FLAG, "SEED_PASSWORD": "Admin@123"},
    {**FLAG, "SEED_PASSWORD": "Password@123"},
])
def test_refusal_message_never_contains_password(environ):
    with pytest.raises(SystemExit) as exc:
        resolve_seed_target(PG_URL, environ)
    assert environ["SEED_PASSWORD"] not in str(exc.value.code)


def test_refusal_message_shows_host_but_not_url_credentials():
    with pytest.raises(SystemExit) as exc:
        resolve_seed_target(PG_URL, {})
    message = str(exc.value.code)
    assert "db.example.invalid:5432/wms" in message
    assert "url-secret" not in message
