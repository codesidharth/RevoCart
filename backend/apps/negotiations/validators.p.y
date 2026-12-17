import re

PHONE = re.compile(r"(?<!\w)(?:\+?91[\s-]?)?[6-9](?:[\s-]?\d){9}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def is_valid_imei(value):
    """15 digits that pass the Luhn checksum."""
    if not re.fullmatch(r"[0-9]{15}", value):
        return False
    total = 0
    for position, char in enumerate(value):
        digit = int(char) * (2 if position % 2 else 1)
        total += digit - 9 if digit > 9 else digit
    return total % 10 == 0


def mask_contacts(text):
    """Hide phone numbers and emails in buyer-seller chat."""
    return PHONE.sub("[hidden]", EMAIL.sub("[hidden]", text))