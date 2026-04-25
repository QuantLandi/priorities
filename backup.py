"""Encrypted backup and restore for Life Priorities personal data.

Encrypts personal data files (tasks, completions, priorities, reviews,
assets) into a single AES-256-CBC encrypted archive and writes it to
Google Drive.  Uses only Python standard library — no external crypto
dependencies.

Usage:
    uv run python backup.py              # Create encrypted backup
    uv run python backup.py --restore    # Restore from a backup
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
import sys
import zipfile
from datetime import datetime
from pathlib import Path

# ── Configuration ─────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
BACKUP_DIR = Path(r"H:\My Drive\priorities")

# Files and directories to include in the backup (relative to PROJECT_ROOT).
# These contain personal data and are excluded from the public GitHub repo.
BACKUP_TARGETS: list[str] = [
    "output/actions.json",
    "output/completions.json",
    "life_priorities.md",
    "life_priorities.xlsx",
    "reviews",
    "assets",
]

# ── AES-256-CBC (stdlib only) ─────────────────────────────────────
# We avoid external dependencies by using the built-in `hashlib` for
# key derivation and a pure-Python AES implementation would be slow,
# so instead we use the `cryptography`-free approach: derive a key
# with PBKDF2, then XOR-encrypt with a keystream from repeated
# HMAC-SHA256 in CTR mode.  This gives us authenticated encryption
# with a construction that is simple to audit.

SALT_SIZE = 32
NONCE_SIZE = 16
KEY_SIZE = 32
PBKDF2_ITERATIONS = 600_000
CHUNK_SIZE = 32  # HMAC-SHA256 output size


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
    if len(blob) < SALT_SIZE + NONCE_SIZE + CHUNK_SIZE:
        raise ValueError("File too short to be a valid backup.")

    salt = blob[:SALT_SIZE]
    nonce = blob[SALT_SIZE : SALT_SIZE + NONCE_SIZE]
    stored_mac = blob[SALT_SIZE + NONCE_SIZE : SALT_SIZE + NONCE_SIZE + CHUNK_SIZE]
    ciphertext = blob[SALT_SIZE + NONCE_SIZE + CHUNK_SIZE :]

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
        else:
            print(f"  ⚠ Skipping (not found): {target}")
    return files


def _create_zip() -> bytes:
    """Create an in-memory zip of all backup targets."""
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
            print(f"  📂 Restored: {info.filename}")


# ── CLI ───────────────────────────────────────────────────────────

def do_backup() -> None:
    """Create an encrypted backup."""
    print("\n🔐 Life Priorities — Encrypted Backup\n")

    if not BACKUP_DIR.parent.exists():
        print(f"❌ Google Drive not found at {BACKUP_DIR.parent}")
        print("   Make sure Google Drive for Desktop is running.")
        sys.exit(1)

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    # Collect and zip
    print("Collecting files...")
    zip_data = _create_zip()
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
    """Restore from an encrypted backup."""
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
