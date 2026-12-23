"""Tests for Amazon receipt detection and Capture filenames."""

import importlib.util
from email.message import EmailMessage
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fetch_amazon_receipts.py"
SPEC = importlib.util.spec_from_file_location("fetch_amazon_receipts", SCRIPT)
mod = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(mod)


def test_french_order_confirmation_is_receipt():
    assert mod.is_amazon_receipt(
        "Amazon.fr <confirmation-commande@amazon.fr>",
        'Commandé : "Sopalin essuie-tout"',
    )


def test_invoice_mail_is_receipt():
    assert mod.is_amazon_receipt(
        "Amazon.fr <invoice@amazon.fr>",
        "Votre facture Amazon.fr",
    )


def test_refund_mail_is_receipt():
    assert mod.is_amazon_receipt(
        "Amazon.fr <refund@amazon.fr>",
        "Votre remboursement Amazon.fr",
    )


def test_forwarded_order_is_receipt():
    assert mod.is_amazon_receipt(
        "Alexandre Landi <allandi@libero.it>",
        "Fwd: Commandé : Omega 3",
    )


def test_forwarded_english_ordered_is_receipt():
    assert mod.is_amazon_receipt(
        "Alexandre Landi <allandi@libero.it>",
        "Fwd: Ordered: ‘Microsoft Surface Slim Pen...’",
    )


def test_shipping_mail_is_not_receipt():
    assert not mod.is_amazon_receipt(
        "Amazon.fr <shipment-tracking@amazon.fr>",
        'Expédié : "Sopalin essuie-tout"',
    )


def test_delivery_mail_is_not_receipt():
    assert not mod.is_amazon_receipt(
        "Amazon.fr <order-update@amazon.fr>",
        'Livré : "Sopalin essuie-tout"',
    )


def test_login_mail_is_not_receipt():
    assert not mod.is_amazon_receipt(
        "Amazon <account-update@amazon.fr>",
        "amazon.fr: Connexion, tentative de connexion",
    )


def test_filename_uses_kind_date_and_digest():
    msg = EmailMessage()
    msg["Subject"] = 'Commandé : "Sopalin essuie-tout"'
    msg["Date"] = "Tue, 22 Dec 2026 14:28:00 +0100"
    msg["Message-ID"] = "<example@amazon.fr>"
    name = mod.receipt_filename(msg, b"raw")
    assert name.startswith("amazon-order-2026-12-22-")
    assert name.endswith(".eml")
