"""Unit tests for central database file storage & streaming helpers (app/core/files.py)."""

import io
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.files import (
    extract_upload_data,
    get_file_extension,
    save_file,
    stream_file,
)
from app.db.base import Base
from app.models.enums import UserType
from app.models.user_account import UserAccount


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_get_file_extension_recognizes_compound_and_simple():
    assert get_file_extension("ARCHIVE.TAR.GZ") == ".tar.gz"
    assert get_file_extension("Report.Final.PDF") == ".pdf"
    assert get_file_extension("README") == ""


def test_extract_upload_data_variants_and_errors():
    # 1. File-like .file wrapper (UploadFile style) returning str
    class UnseekableFile:
        def read(self):
            return "hello-text"

        def seek(self, *_args):
            raise OSError("cannot seek")

    wrapper = SimpleNamespace(file=UnseekableFile(), filename="note.txt", content_type="text/plain")
    assert extract_upload_data(wrapper) == ("note.txt", b"hello-text", "text/plain")

    # 2. Tuples (3-tuple bytes, 2-tuple str, 1-tuple ValueError)
    assert extract_upload_data(("doc.pdf", b"%PDF", "application/pdf")) == ("doc.pdf", b"%PDF", "application/pdf")
    assert extract_upload_data(("data.csv", "a,b\n1,2")) == ("data.csv", b"a,b\n1,2", "application/octet-stream")
    with pytest.raises(ValueError, match="Invalid upload tuple"):
        extract_upload_data(("only-name",))

    # 3. Dict upload
    assert extract_upload_data({"filename": "memo.txt", "content": "hi"}) == (
        "memo.txt",
        b"hi",
        "application/octet-stream",
    )

    # 4. Object with .filename + .data
    obj_data = SimpleNamespace(filename="img.png", data="png-bytes", content_type="image/png")
    assert extract_upload_data(obj_data) == ("img.png", b"png-bytes", "image/png")

    # 5. Direct .read() stream
    class StrStream(io.StringIO):
        filename = "stream.csv"
        content_type = "text/csv"

    assert extract_upload_data(StrStream("x,y")) == ("stream.csv", b"x,y", "text/csv")

    # 6. Unsupported type
    with pytest.raises(ValueError, match="Unsupported upload type"):
        extract_upload_data(12345)


def test_save_file_validation_metadata_and_streaming(db):
    # Disallowed extension for TASK_SUBMISSION -> 400
    with pytest.raises(HTTPException) as exc_ext:
        save_file(db, "TASK_SUBMISSION", ("malware.exe", b"MZ"))
    assert exc_ext.value.status_code == 400

    # Size exceeding max_upload_bytes -> 400
    oversized = b"x" * (settings.max_upload_bytes + 1)
    with pytest.raises(HTTPException) as exc_size:
        save_file(db, "TASK_SUBMISSION", ("huge.pdf", oversized))
    assert exc_size.value.status_code == 400

    # uploaded_by variants: UserAccount, UUID object, valid UUID str, invalid UUID str
    acc = UserAccount(
        account_id=uuid4(), email="uploader@company.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True
    )
    db.add(acc)
    db.flush()

    f1 = save_file(
        db,
        "TASK_SUBMISSION",
        ("../unsafe/bundle.tar.gz", b"gz-bytes", "application/octet-stream"),
        uploaded_by=acc,
    )
    assert f1.filename == "bundle.tar.gz"
    assert f1.uploaded_by == acc.account_id
    assert len(f1.sha256) == 64

    uid = uuid4()
    f2 = save_file(
        db,
        "EXECUTIVE_REPORT",
        ("quarterly.csv", b"kpi,val\nok,1", "application/octet-stream"),
        uploaded_by=uid,
    )
    assert f2.uploaded_by == uid
    assert "csv" in f2.content_type

    f3 = save_file(
        db,
        "EXECUTIVE_REPORT",
        ("summary.pdf", b"%PDF-1.4", "application/octet-stream"),
        uploaded_by=str(uid),
    )
    assert f3.uploaded_by == uid
    assert f3.content_type == "application/pdf"

    f4 = save_file(
        db,
        "DEFAULT_UNKNOWN_PURPOSE",
        ("报告.pdf", b"%PDF-1.4", ""),
        uploaded_by="not-a-uuid",
    )
    assert f4.uploaded_by is None

    # Stream file with non-Latin UTF-8 filename safely builds ASCII + UTF-8 Content-Disposition
    resp = stream_file(f4)
    cd = resp.headers["Content-Disposition"]
    assert 'filename="attachment.pdf"' in cd
    assert "filename*=UTF-8''" in cd
    assert resp.headers["Content-Length"] == str(f4.size_bytes)

    # Stream ASCII filename override
    resp_ascii = stream_file(f3, filename='exec "report".pdf')
    assert 'filename="exec report.pdf"' in resp_ascii.headers["Content-Disposition"]
