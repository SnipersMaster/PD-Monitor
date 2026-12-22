import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils.translation import gettext as _

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def clean_contact(text):
    """An email address in lower case, or a phone number as +96891234567."""
    text = str(text).translate(ARABIC_DIGITS).strip()
    if "@" in text:
        text = text.lower()
        validate_email(text)
        return text
    number = re.sub(r"[\s\-().]", "", text)
    if number.startswith("00"):
        number = "+" + number[2:]
    if re.fullmatch(r"[79][0-9]{7}", number):  # an Omani mobile number without its country code
        number = "+968" + number
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", number):
        raise ValidationError(_("Enter an email address, or a mobile number with its country code."))
    return number


def is_phone(contact):
    return contact.startswith("+")
