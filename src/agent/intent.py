from enum import Enum
from typing import Optional
import re


class Intent(Enum):
    BOOK_APPOINTMENT = "book_appointment"
    CANCEL_APPOINTMENT = "cancel_appointment"
    CHECK_AVAILABILITY = "check_availability"
    LIST_DOCTORS = "list_doctors"
    PROVIDE_NAME = "provide_name"
    PROVIDE_PHONE = "provide_phone"
    PROVIDE_SYMPTOMS = "provide_symptoms"
    PROVIDE_TIME = "provide_time"
    CONFIRM = "confirm"
    DENY = "deny"
    GREETING = "greeting"
    FAREWELL = "farewell"
    UNKNOWN = "unknown"


INTENT_KEYWORDS = {
    Intent.BOOK_APPOINTMENT: [
        "اپوائنٹمنٹ", "ملاقات", "بک", "وقت لینا", "ڈاکٹر سے ملنا", "appointment"
    ],
    Intent.CANCEL_APPOINTMENT: [
        "منسوخ", "cancel", "رد کرنا", "نہیں آنا"
    ],
    Intent.CHECK_AVAILABILITY: [
        "دستیاب", "خالی وقت", "کب", "available", "schedule"
    ],
    Intent.LIST_DOCTORS: [
        "ڈاکٹر", "فہرست", "کون سے", "doctors", "specialist"
    ],
    Intent.CONFIRM: [
        "ہاں", "جی", "ٹھیک ہے", "بالکل", "yes", "ok", "okay", "confirm"
    ],
    Intent.DENY: [
        "نہیں", "نا", "no", "نہیں چاہیے"
    ],
    Intent.GREETING: [
        "السلام", "ہیلو", "hello", "hi", "آداب", "نمستے"
    ],
    Intent.FAREWELL: [
        "خدا حافظ", "الوداع", "bye", "goodbye", "شکریہ", "thank"
    ],
}


def detect_intent(text: str) -> Intent:
    text_lower = text.lower()

    for intent, keywords in INTENT_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text_lower:
                return intent

    return Intent.UNKNOWN


def extract_phone_number(text: str) -> Optional[str]:
    patterns = [
        r"03\d{9}",
        r"92\d{10}",
        r"\+92\d{10}",
        r"0\d{10}",
    ]
    for pattern in patterns:
        match = re.search(pattern, text.replace(" ", "").replace("-", ""))
        if match:
            return match.group()
    return None


def extract_time_preference(text: str) -> Optional[dict]:
    days_map = {
        "پیر": "Monday",
        "منگل": "Tuesday",
        "بدھ": "Wednesday",
        "جمعرات": "Thursday",
        "جمعہ": "Friday",
        "ہفتہ": "Saturday",
        "اتوار": "Sunday",
        "monday": "Monday",
        "tuesday": "Tuesday",
        "wednesday": "Wednesday",
        "thursday": "Thursday",
        "friday": "Friday",
        "saturday": "Saturday",
        "sunday": "Sunday",
    }

    result = {}

    text_lower = text.lower()
    for urdu_day, eng_day in days_map.items():
        if urdu_day in text_lower:
            result["day"] = eng_day
            break

    time_match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(بجے|am|pm)?", text_lower)
    if time_match:
        hour = int(time_match.group(1))
        minute = time_match.group(2) or "00"
        meridiem = time_match.group(3) or ""
        if "pm" in meridiem and hour < 12:
            hour += 12
        result["time"] = f"{hour:02d}:{minute}"

    return result if result else None
