"""Copy Amazon receipt emails from a.landi@ik.me into the kDrive Capture folder.

Usage:
    uv run python scripts/fetch_amazon_receipts.py
"""

from __future__ import annotations

import ctypes
import email
import hashlib
import imaplib
import json
import re
import sys
from ctypes import wintypes
from datetime import UTC, datetime
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from pathlib import Path

IMAP_HOST = "mail.infomaniak.com"
IMAP_PORT = 993
IMAP_USER = "a.landi@ik.me"
CREDENTIAL_TARGET = "priorities/uber-imap/password"
CAPTURE_DIR = Path.home() / "kDrive kSuite Alexandre Landi" / "Capture"
STATE_PATH = Path.home() / "AppData" / "Local" / "priorities" / "amazon-receipts-seen.json"

RECEIPT_SUBJECT = re.compile(
    r"(command[eé]|ordered|order confirmation|your amazon.+order|"
    r"invoice|facture|refund|remboursement|receipt|reçu)",
    re.IGNORECASE,
)
SKIP_SUBJECT = re.compile(
    r"(expédié|expedie|shipped|livré|livre|delivered|out for delivery|"
    r"en cours de livraison|dispatch)",
    re.IGNORECASE,
)


class CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def decode_header_value(value: str | None) -> str:
    if not value:
        return ""
    return str(make_header(decode_header(value)))


def is_amazon_receipt(sender: str, subject: str) -> bool:
    sender_l = sender.lower()
    subject_l = subject.lower()
    looks_amazon = "amazon" in sender_l or "amazon" in subject_l
    amazon_order_subject = bool(re.search(r"(command[eé]|ordered)\s*:", subject_l))
    if not looks_amazon and not amazon_order_subject:
        return False
    if SKIP_SUBJECT.search(subject_l) and not RECEIPT_SUBJECT.search(subject_l):
        return False
    return bool(RECEIPT_SUBJECT.search(subject_l))


def message_date(msg: email.message.Message) -> datetime:
    raw = msg.get("Date")
    if raw:
        try:
            parsed = parsedate_to_datetime(raw)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=UTC)
            return parsed
        except (TypeError, ValueError, IndexError):
            pass
    return datetime.now(UTC)


def receipt_filename(msg: email.message.Message, raw: bytes) -> str:
    message_id = (msg.get("Message-ID") or "").strip() or hashlib.sha256(raw).hexdigest()
    digest = hashlib.sha256(message_id.encode("utf-8")).hexdigest()[:10]
    day = message_date(msg).astimezone().strftime("%Y-%m-%d")
    subject = decode_header_value(msg.get("Subject")).lower()
    if "refund" in subject or "remboursement" in subject:
        kind = "refund"
    elif "invoice" in subject or "facture" in subject:
        kind = "invoice"
    else:
        kind = "order"
    return f"amazon-{kind}-{day}-{digest}.eml"


def read_imap_password() -> str:
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    cred_read = advapi32.CredReadW
    cred_read.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    cred_read.restype = wintypes.BOOL
    cred_free = advapi32.CredFree
    cred_free.argtypes = [ctypes.c_void_p]

    ptr = ctypes.c_void_p()
    if not cred_read(CREDENTIAL_TARGET, 1, 0, ctypes.byref(ptr)):
        raise SystemExit(f"Missing Windows credential: {CREDENTIAL_TARGET}")
    try:
        cred = ctypes.cast(ptr, ctypes.POINTER(CREDENTIAL)).contents
        if cred.CredentialBlobSize == 0:
            raise SystemExit(f"Empty Windows credential: {CREDENTIAL_TARGET}")
        return ctypes.wstring_at(cred.CredentialBlob, cred.CredentialBlobSize // 2)
    finally:
        cred_free(ptr)


def load_seen() -> set[str]:
    if not STATE_PATH.exists():
        return set()
    data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return set(data.get("message_ids", []))


def save_seen(message_ids: set[str]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"message_ids": sorted(message_ids)}
    STATE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def fetch_receipts() -> int:
    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
    seen = load_seen()
    saved = 0

    password = read_imap_password()
    imap = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    try:
        imap.login(IMAP_USER, password)
        password = ""
        imap.select("INBOX", readonly=True)
        typ, data = imap.search(None, "ALL")
        if typ != "OK":
            raise SystemExit("IMAP search failed")
        ids = data[0].split() if data and data[0] else []
        for msg_id in ids:
            typ, fetched = imap.fetch(msg_id, "(BODY.PEEK[])")
            if typ != "OK" or not fetched or not isinstance(fetched[0], tuple):
                continue
            raw = fetched[0][1]
            msg = email.message_from_bytes(raw)
            sender = decode_header_value(msg.get("From"))
            subject = decode_header_value(msg.get("Subject"))
            if not is_amazon_receipt(sender, subject):
                continue
            key = (msg.get("Message-ID") or "").strip() or hashlib.sha256(raw).hexdigest()
            if key in seen:
                continue
            dest = CAPTURE_DIR / receipt_filename(msg, raw)
            dest.write_bytes(raw)
            seen.add(key)
            saved += 1
            print(f"Saved {dest.name}")
    finally:
        try:
            imap.logout()
        except Exception:
            pass

    save_seen(seen)
    print(f"Copied {saved} new Amazon receipt(s) to Capture.")
    return saved


def main() -> int:
    fetch_receipts()
    return 0


if __name__ == "__main__":
    sys.exit(main())
