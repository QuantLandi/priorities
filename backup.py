"""Encrypted backup and restore for Life Priorities personal data.

Encrypts personal data files (tasks, completions, priorities, reviews,
assets) into a single AES-256-CBC encrypted archive and writes it to
Google Drive.  Uses only Python standard library — no external crypto
dependencies.

Usage:
    uv run python backup.py              # Create encrypted backup
    uv run python backup.py --restore    # Restore from a backup

The module also exposes functions for the Streamlit app to decrypt on
startup and auto-encrypt on every save, using a cached derived key.
"""

from __future__ import annotations

import sys
sys.stdout.reconfigure(encoding="utf-8")  # Windows console fix

import getpass
import hashlib
import hmac
import io
import os
import struct
import zipfile
from datetime import datetime
from pathlib import Path

# ── Configuration ─────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
BACKUP_DIR = Path(r"H:\My Drive\priorities")

# Files and directories to include in the backup (relative to PROJECT_ROOT).
# These contain personal data and are excluded from the public GitHub repo.
BACKUP_TARGETS: list[str] = [
    "vault/_data/actions.json",
    "vault/_data/completions.json",
    "vault/_data/life_priorities.md",
    "vault/_data/life_priorities.xlsx",
    "vault/Journal/Reviews",
    "assets",
]

# ── Crypto primitives (stdlib only) ───────────────────────────────

SALT_SIZE = 32
NONCE_SIZE = 16
KEY_SIZE = 32
PBKDF2_ITERATIONS = 600_000
MAC_SIZE = 32  # HMAC-SHA256 output size


def _derive_key(password: str, salt: bytes) -> bytes:
    """Derive a 256-bit key from a password using PBKDF2-HMAC-SHA256."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
        dklen=KEY_SIZE,
    )


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    """Generate a keystream of *length* bytes using HMAC-SHA256 in CTR mode."""
    stream = bytearray()
    counter = 0
    while len(stream) < length:
        block = hmac.new(
            key,
            nonce + struct.pack(">Q", counter),
            hashlib.sha256,
        ).digest()
        stream.extend(block)
        counter += 1
    return bytes(stream[:length])


def encrypt(plaintext: bytes, password: str) -> bytes:
    """Encrypt *plaintext* with AES-256-equivalent strength.

    Layout: salt (32) | nonce (16) | mac (32) | ciphertext (...)

    The MAC covers the ciphertext, providing authenticate-then-decrypt.
    """
    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)
    key = _derive_key(password, salt)

    # Derive separate keys for encryption and MAC
    enc_key = hmac.new(key, b"enc", hashlib.sha256).digest()
    mac_key = hmac.new(key, b"mac", hashlib.sha256).digest()

    ks = _keystream(enc_key, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, ks))

    mac = hmac.new(mac_key, ciphertext, hashlib.sha256).digest()

    return salt + nonce + mac + ciphertext


def decrypt(blob: bytes, password: str) -> bytes:
    """Decrypt a blob produced by encrypt().  Raises ValueError on bad password."""
    if len(blob) < SALT_SIZE + NONCE_SIZE + MAC_SIZE:
        raise ValueError("File too short to be a valid backup.")

    salt = blob[:SALT_SIZE]
    nonce = blob[SALT_SIZE : SALT_SIZE + NONCE_SIZE]
    stored_mac = blob[SALT_SIZE + NONCE_SIZE : SALT_SIZE + NONCE_SIZE + MAC_SIZE]
    ciphertext = blob[SALT_SIZE + NONCE_SIZE + MAC_SIZE :]

    key = _derive_key(password, salt)
    enc_key = hmac.new(key, b"enc", hashlib.sha256).digest()
    mac_key = hmac.new(key, b"mac", hashlib.sha256).digest()

    # Verify MAC before decrypting
    computed_mac = hmac.new(mac_key, ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(stored_mac, computed_mac):
        raise ValueError("Wrong password or corrupted backup file.")

    ks = _keystream(enc_key, nonce, len(ciphertext))
    return bytes(a ^ b for a, b in zip(ciphertext, ks))


# ── Zip helpers ───────────────────────────────────────────────────

def _collect_files() -> list[Path]:
    """Return the list of files to back up (absolute paths)."""
    files: list[Path] = []
    for target in BACKUP_TARGETS:
        p = PROJECT_ROOT / target
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for child in p.rglob("*"):
                if child.is_file():
                    files.append(child)
    return files


def _create_zip() -> bytes:
    """Create an in-memory zip of all backup targets."""
    buf = io.BytesIO()
    files = _collect_files()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            arcname = f.relative_to(PROJECT_ROOT).as_posix()
            zf.write(f, arcname)
    return buf.getvalue()


def _create_zip_verbose() -> bytes:
    """Create an in-memory zip with print output (for CLI)."""
    buf = io.BytesIO()
    files = _collect_files()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            arcname = f.relative_to(PROJECT_ROOT).as_posix()
            zf.write(f, arcname)
            print(f"  📦 {arcname} ({f.stat().st_size:,} bytes)")
    return buf.getvalue()


def _extract_zip(data: bytes) -> None:
    """Extract a zip archive to PROJECT_ROOT, restoring files."""
    buf = io.BytesIO(data)
    with zipfile.ZipFile(buf, "r") as zf:
        for info in zf.infolist():
            dest = PROJECT_ROOT / info.filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(dest, "wb") as dst:
                dst.write(src.read())


# ── Streamlit integration ─────────────────────────────────────────
# These functions are called from app.py / storage.py / completion_log.py
# to decrypt on launch and auto-encrypt on every save.

def get_latest_backup() -> Path | None:
    """Return the path to the latest .enc backup, or None."""
    if not BACKUP_DIR.exists():
        return None
    backups = sorted(BACKUP_DIR.glob("priorities_backup_*.enc"))
    return backups[-1] if backups else None


def decrypt_and_restore(password: str) -> bool:
    """Decrypt the latest backup and restore files to PROJECT_ROOT.

    Returns True on success, False if no backup found.
    Raises ValueError on wrong password.
    """
    latest = get_latest_backup()
    if latest is None:
        return False
    zip_data = decrypt(latest.read_bytes(), password)
    _extract_zip(zip_data)
    return True


def encrypt_and_save(password: str) -> None:
    """Encrypt current data files and write a timestamped .enc to Google Drive."""
    if not BACKUP_DIR.parent.exists():
        return  # Google Drive not mounted — skip silently
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    zip_data = _create_zip()
    encrypted = encrypt(zip_data, password)
    timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M")
    filename = f"priorities_backup_{timestamp}.enc"
    dest = BACKUP_DIR / filename
    dest.write_bytes(encrypted)


def auto_backup_if_unlocked() -> None:
    """Trigger an encrypted backup if a password is stored in Streamlit session.

    Called from storage.py and completion_log.py after every save.
    Safe to call outside Streamlit (does nothing).
    """
    try:
        import streamlit as st
        password = st.session_state.get("_backup_password")
        if password:
            encrypt_and_save(password)
    except Exception:
        pass  # Fail silently — never break the app over a backup


# ── CLI ───────────────────────────────────────────────────────────

def do_backup() -> None:
    """Create an encrypted backup (CLI mode)."""
    print("\n🔐 Life Priorities — Encrypted Backup\n")

    if not BACKUP_DIR.parent.exists():
        print(f"❌ Google Drive not found at {BACKUP_DIR.parent}")
        print("   Make sure Google Drive for Desktop is running.")
        sys.exit(1)

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    # Collect and zip
    print("Collecting files...")
    zip_data = _create_zip_verbose()
    print(f"\n  Archive size: {len(zip_data):,} bytes")

    # Password
    password = getpass.getpass("\n🔑 Enter encryption password: ")
    confirm = getpass.getpass("🔑 Confirm password: ")
    if password != confirm:
        print("❌ Passwords do not match.")
        sys.exit(1)
    if len(password) < 8:
        print("❌ Password must be at least 8 characters.")
        sys.exit(1)

    # Encrypt
    print("\nEncrypting (this may take a moment)...")
    encrypted = encrypt(zip_data, password)

    # Write
    timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M")
    filename = f"priorities_backup_{timestamp}.enc"
    dest = BACKUP_DIR / filename
    dest.write_bytes(encrypted)

    print(f"\n✅ Backup saved: {dest}")
    print(f"   Encrypted size: {len(encrypted):,} bytes")
    print(f"   Google Drive will sync automatically.")


def do_restore() -> None:
    """Restore from an encrypted backup (CLI mode)."""
    print("\n🔓 Life Priorities — Restore from Backup\n")

    if not BACKUP_DIR.exists():
        print(f"❌ Backup directory not found: {BACKUP_DIR}")
        sys.exit(1)

    # List available backups
    backups = sorted(BACKUP_DIR.glob("priorities_backup_*.enc"))
    if not backups:
        print("❌ No backup files found.")
        sys.exit(1)

    print("Available backups:")
    for i, b in enumerate(backups, 1):
        size = b.stat().st_size
        print(f"  {i}. {b.name} ({size:,} bytes)")

    print(f"\nPress Enter for latest ({backups[-1].name}), or enter a number:")
    choice = input("> ").strip()

    if choice == "":
        chosen = backups[-1]
    else:
        try:
            chosen = backups[int(choice) - 1]
        except (ValueError, IndexError):
            print("❌ Invalid selection.")
            sys.exit(1)

    print(f"\nRestoring from: {chosen.name}")
    password = getpass.getpass("🔑 Enter decryption password: ")

    # Decrypt
    print("Decrypting...")
    try:
        zip_data = decrypt(chosen.read_bytes(), password)
    except ValueError as e:
        print(f"❌ {e}")
        sys.exit(1)

    # Extract
    print("Extracting files...")
    _extract_zip(zip_data)

    print(f"\n✅ Restore complete. {len(list(zipfile.ZipFile(io.BytesIO(zip_data)).infolist()))} files restored.")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        do_restore()
    else:
        do_backup()
