"""First-pass checks on listing text.

Listings that trip a rule go to `pending_review` for an admin instead of going live.
Swap `needs_review` for a Gemini / Vertex AI call in production to also check photos.
"""
import re

BLOCKED = [
    r"\bbroker(age)?\b",
    r"\bcommission\b",
    r"\bpay (an )?advance\b",
    r"\bsend money\b",
    r"\bgoogle ?pay\b.*\bbefore\b",
]
PHONE_IN_TEXT = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}")
URL_IN_TEXT = re.compile(r"https?://|www\.", re.I)


def needs_review(*texts: str | None) -> str | None:
    """Return a reason if the text should be reviewed, else None."""
    blob = " ".join(t for t in texts if t).lower()
    for pat in BLOCKED:
        if re.search(pat, blob):
            return f"matched rule: {pat}"
    if PHONE_IN_TEXT.search(blob):
        return "phone number in description"
    if URL_IN_TEXT.search(blob):
        return "link in description"
    return None
