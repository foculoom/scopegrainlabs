"""Invoice drafting, numbering and finalisation."""
from dataclasses import dataclass, field
from decimal import Decimal

INVOICE_PREFIX = "LL"


@dataclass
class LineItem:
    description: str
    quantity: int
    unit_amount: Decimal


@dataclass
class Invoice:
    account_id: str
    number: str
    lines: list = field(default_factory=list)
    status: str = "draft"

    def subtotal(self):
        return sum((li.unit_amount * li.quantity for li in self.lines), Decimal("0"))


def build_invoice_number(account_seq, year):
    return f"{INVOICE_PREFIX}-{year}-{account_seq:06d}"


def finalize(invoice, tax_amount):
    if invoice.status != "draft":
        raise ValueError("only draft invoices can be finalized")
    if not invoice.lines:
        raise ValueError("an invoice needs at least one line item")
    invoice.status = "open"
    return invoice.subtotal() + tax_amount


def void(invoice):
    if invoice.status == "paid":
        raise ValueError("paid invoices are refunded, not voided")
    invoice.status = "void"
