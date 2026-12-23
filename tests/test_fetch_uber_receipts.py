"""Tests for Uber receipt detection and Capture filenames."""

import importlib.util
from email.message import EmailMessage
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fetch_uber_receipts.py"
SPEC = importlib.util.spec_from_file_location("fetch_uber_receipts", SCRIPT)
mod = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(mod)


def test_direct_uber_trip_is_receipt():
    assert mod.is_uber_receipt(
        "Uber Receipts <receipts@uber.com>",
        "Your Tuesday afternoon trip with Uber",
    )


def test_forwarded_eats_is_receipt():
    assert mod.is_uber_receipt(
        "Alexandre Landi <allandi@libero.it>",
        "Fwd: [Personal] Your Tuesday afternoon order with Uber Eats",
    )


def test_welcome_mail_is_not_receipt():
    assert not mod.is_uber_receipt(
        "Infomaniak <no-reply@infomaniak.com>",
        "Bienvenue sur my kSuite",
    )


def test_uber_login_mail_is_not_receipt():
    assert not mod.is_uber_receipt(
        "Uber <noreply@uber.com>",
        "Your Uber verification code",
    )


def test_filename_uses_kind_date_and_digest():
    msg = EmailMessage()
    msg["Subject"] = "Your Tuesday afternoon order with Uber Eats"
    msg["Date"] = "Tue, 22 Dec 2026 14:28:00 +0100"
    msg["Message-ID"] = "<example@uber.com>"
    name = mod.receipt_filename(msg, b"raw")
    assert name.startswith("uber-eats-2026-12-22-")
    assert name.endswith(".eml")
