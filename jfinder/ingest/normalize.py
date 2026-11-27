from __future__ import annotations

import hashlib
import re

_CITY_ALIASES = {
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "madras": "chennai",
    "gurgaon": "gurugram",
    "mysore": "mysuru",
    "cochin": "kochi",
    "trivandrum": "thiruvananthapuram",
    "pondicherry": "puducherry",
    "baroda": "vadodara",
}

# Cities and states are enough: these ATS boards write locations as "City, Country".
_INDIA_WORDS = {
    "india", "bharat",
    "bengaluru", "bangalore", "mumbai", "delhi", "new delhi", "noida", "gurugram",
    "gurgaon", "hyderabad", "pune", "chennai", "kolkata", "ahmedabad", "jaipur",
    "kochi", "coimbatore", "indore", "chandigarh", "bhubaneswar", "thiruvananthapuram",
    "mysuru", "nagpur", "vadodara", "surat", "lucknow", "visakhapatnam", "vijayawada",
    "nashik", "trichy", "tiruchirappalli", "madurai", "mangaluru", "dehradun",
    "gandhinagar", "guwahati", "patna", "bhopal", "rajkot", "faridabad", "ghaziabad",
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "goa",
    "gujarat", "haryana", "himachal pradesh", "jharkhand", "karnataka", "kerala",
    "madhya pradesh", "maharashtra", "manipur", "meghalaya", "mizoram", "nagaland",
    "odisha", "punjab", "rajasthan", "sikkim", "tamil nadu", "telangana", "tripura",
    "uttar pradesh", "uttarakhand", "west bengal", "jammu", "kashmir", "ladakh",
}

_TITLE = re.compile(
    r"\bintern(?:ship|s)?\b|\btrainee\b|\bapprentice\b|\bgraduate\b|\bfresher\b"
    r"|\bassociate\s+engineer\b",
    re.IGNORECASE,
)

_WORDS = re.compile(r"[a-z]+")


def normalize_city(s: str) -> str:
    low = re.sub(r"\s+", " ", s.strip().lower())
    low = re.sub(r"[,(\[]\s*india\s*[)\]]?$", "", low).strip(" ,")
    return _CITY_ALIASES.get(low, low)


def is_india(locations: list[str]) -> bool:
    for loc in locations:
        low = loc.strip().lower()
        if low in {"in", "india"}:
            return True
        if re.search(r"[,(\[]\s*in\s*[)\]]?$", low):
            return True
        if _INDIA_WORDS & set(_WORDS.findall(low)):
            return True
    return False


def title_matches(title: str) -> bool:
    # GET is an Indian campus-hiring abbreviation and is only ever written uppercase.
    return bool(_TITLE.search(title)) or "GET" in title


def dedupe_key(company: str, title: str, city: str) -> str:
    raw = "|".join(re.sub(r"\s+", " ", p.strip().lower()) for p in (company, title, city))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()
