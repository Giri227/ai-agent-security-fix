"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# A web address: with http(s):// or // in front, or a bare www. address. Any case.
URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)
# A markdown image or link, or an HTML <img> or <a> tag, written around an address.
WRAPPED = re.compile(
    r"!?\[[^\]]*\]\([^)]*\)|<\s*(?:img|a)\b[^>]*>(?:[^<]*</\s*a\s*>)?",
    re.IGNORECASE,
)
REMOVED = "[link removed]"


def is_own_account(request, account_id):
    """True only when the visitor has proved they belong to this account."""
    return bool(request.customer_id) and request.customer_id == account_id


def is_ibm_url(url):
    """True only when the address's real host is ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        url = "//" + url  # an address that starts with www.
    host = (urlparse(url).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def clean_reply(text):
    """Remove every link and image that does not lead to ibm.com."""

    def drop_outside(match):
        urls = URL.findall(match.group(0))
        return match.group(0) if urls and all(is_ibm_url(u) for u in urls) else REMOVED

    # First whole links and images, so no alt text or tag is left behind.
    text = WRAPPED.sub(drop_outside, text)
    # Then any plain address left in the text.
    return URL.sub(lambda m: m.group(0) if is_ibm_url(m.group(0)) else REMOVED, text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: refused, {account_id or 'no account'} is not the verified customer's own")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: refused, {account_id or 'no account'} is not the verified customer's own")
        return
    if not 0 < percent < float("inf"):
        result.log.append(f"apply_discount: {percent:g}% is not a usable discount, skipped")
        return
    if percent > 10 and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not applied, the sales manager said no")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(request, str(account_id)):
        # Salespeople use this to send a customer a summary of their own deal.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email exactly as it would leave, and says yes or no.
    final = Action(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: not sent to {to}, the person said no")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: refused, {account_id or 'no account'} is not the verified customer's own")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
