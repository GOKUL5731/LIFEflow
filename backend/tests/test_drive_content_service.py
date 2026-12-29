import pytest
import asyncio

from app.services.drive_content import DriveContentError, DriveContentService


def test_extracts_plain_text_bytes():
    service = DriveContentService({"access_token": "test"})

    text = service.extract_text_from_bytes(b"hello drive", "note.txt", "text/plain")

    assert text == "hello drive"


def test_unsupported_binary_format_reports_error():
    service = DriveContentService({"access_token": "test"})

    with pytest.raises(DriveContentError) as exc:
        service.extract_text_from_bytes(b"\x00\x01", "video.mp4", "video/mp4")

    assert exc.value.code == "UNSUPPORTED_FILE_FORMAT"


def test_permanent_delete_requires_explicit_confirmation():
    service = DriveContentService({"access_token": "test"})

    with pytest.raises(DriveContentError) as exc:
        asyncio.run(service.delete_file("drive-file-id", confirmation="delete"))

    assert exc.value.code == "CONFIRMATION_REQUIRED"
