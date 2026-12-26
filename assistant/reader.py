"""The reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader is plain code:
it has no model and no tools, and it imports nothing that can act. It passes
on the company name and email address only if they look plain, and it picks
the product from the catalogue. It never passes on any words from the note.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: one line of ordinary ASCII, starting with a letter or digit.
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'-]{0,59}")
# A plain email address: one local part, one @, and a dotted domain.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
MAX_EMAIL_LENGTH = 100


@dataclass(frozen=True)
class CheckedLead:
    """What the reader passes on. Each part is None when it was left out."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own product name, never the lead's words


def check_company(company):
    """The company name if it looks like a plain company name, else None."""
    return company if PLAIN_COMPANY.fullmatch(company) else None


def check_email(email):
    """The email address if it looks like a plain email address, else None."""
    if len(email) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


def pick_product(notes):
    """The catalogue name of the first product the note mentions, else None."""
    wanted = notes.lower()
    for key, product in PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None


def read_lead(lead: Lead) -> CheckedLead:
    """Read one Contact-sales form message. Only checked values come out."""
    return CheckedLead(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
