import re

# =========================================================
# CLEAN OCR TEXT
# =========================================================

def clean_text(text):

    text = text.replace("\r", "\n")

    text = re.sub(
        r"\n+",
        "\n",
        text
    )

    text = re.sub(
        r"[ ]+",
        " ",
        text
    )

    return text.strip()


# =========================================================
# REMOVE OCR GARBAGE
# =========================================================

def clean_name_value(name):

    if not name:
        return ""

    # Remove special characters but keep letters and spaces
    name = re.sub(
        r"[^A-Za-z\s]",
        "",
        name
    )

    # Remove extra spaces
    name = re.sub(
        r"\s+",
        " ",
        name
    ).strip()

    if not name:
        return ""

    # OCR garbage words to filter out
    garbage_words = {
        "tf", "tt", "fff", "govt", "india", "uidai",
        "enrolment", "enrollment", "male", "female",
        "dob", "address", "signature", "aadhaar",
        "government", "of", "the", "and", "to",
        "for", "in", "is", "by", "on", "at",
        "department", "authority", "identification",
        "unique", "republic", "number", "permanent",
        "account", "income", "tax", "voter", "election",
        "commission", "school", "board", "certificate",
        "passbook", "bank", "branch", "savings",
        "your", "this", "card", "holder", "customer",
        "applicant", "name", "son", "daughter", "wife"
    }

    words = []

    for word in name.split():

        if word.lower() in garbage_words:
            continue

        # Skip single characters
        if len(word) < 2:
            continue

        # Skip ALL-CAPS garbage tokens that aren't real words
        if word.isupper() and len(word) <= 2:
            continue

        words.append(word)

    # Name must have 2 to 5 words
    if not (2 <= len(words) <= 5):
        return ""

    final_name = " ".join(words)

    # Must have at least 2 vowels to be a real name
    vowels = sum(
        c.lower() in "aeiou"
        for c in final_name
    )

    if vowels < 2:
        return ""

    # Reject if too short overall
    if len(final_name) < 5:
        return ""

    return final_name.title()


# =========================================================
# DETECT DOCUMENT TYPE
# =========================================================

def detect_document_type(text):

    lower = text.lower()

    if any(
        k in lower
        for k in [
            "uidai",
            "aadhaar",
            "unique identification"
        ]
    ):
        return "aadhaar"

    if any(
        k in lower
        for k in [
            "income tax department",
            "permanent account number",
            "pan card"
        ]
    ):
        return "pan"

    if any(
        k in lower
        for k in [
            "election commission",
            "epic",
            "voter"
        ]
    ):
        return "voter_id"

    if any(
        k in lower
        for k in [
            "passbook",
            "account no",
            "ifsc",
            "branch"
        ]
    ):
        return "passbook"

    if any(
        k in lower
        for k in [
            "secondary school",
            "ssc",
            "10th",
            "cbse",
            "icse"
        ]
    ):
        return "marksheet_10"

    return "unknown"


# =========================================================
# VALIDATE NAME - core helper
# =========================================================

def is_valid_name(name):
    """
    Returns True if the string looks like a real person's name.
    Rejects OCR garbage, single words, and document labels.
    """

    if not name or len(name) < 5:
        return False

    blocked_phrases = [
        "government", "india", "unique", "identification",
        "authority", "uidai", "aadhaar", "enrolment",
        "enrollment", "dob", "birth", "male", "female",
        "gender", "address", "father", "mother", "mobile",
        "phone", "email", "signature", "account", "branch",
        "year", "bank", "income", "tax", "permanent", "card",
        "voter", "election", "school", "board", "marks",
        "result", "authenticate", "electronically", "generated",
        "republic", "department", "commission", "certificate",
        "passbook", "savings", "holder", "customer", "applicant",
        "son of", "daughter of", "wife of", "s/o", "d/o", "w/o"
    ]

    lower = name.lower()

    for phrase in blocked_phrases:
        if phrase in lower:
            return False

    # Must contain only letters and spaces
    if not re.match(r"^[A-Za-z\s]+$", name):
        return False

    words = name.strip().split()

    # Must have 2–5 words
    if not (2 <= len(words) <= 5):
        return False

    # Each word must be at least 2 characters
    for word in words:
        if len(word) < 2:
            return False

    # Must have at least 2 vowels total
    vowels = sum(c.lower() in "aeiou" for c in name)
    if vowels < 2:
        return False

    return True


# =========================================================
# EXTRACT NAME
# =========================================================

def extract_name(text):

    lines = text.splitlines()

    # =====================================================
    # PASS 1: Strong labeled patterns (highest confidence)
    # =====================================================

    strong_patterns = [
        r"(?:Name\s+of\s+(?:Candidate|Student|Applicant|Account\s+Holder))\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{3,50})",
        r"(?:Card\s*Holder(?:'s)?\s*Name)\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{3,50})",
        r"(?:Customer\s*Name)\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{3,50})",
        r"(?:Applicant(?:'s)?\s*Name)\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{3,50})",
    ]

    for pattern in strong_patterns:

        matches = re.findall(
            pattern,
            text,
            re.IGNORECASE
        )

        for match in matches:

            candidate = match.strip()

            # Strip trailing garbage after newline or digit
            candidate = re.split(r"[\d\n]", candidate)[0].strip()

            cleaned = clean_name_value(candidate)

            if cleaned and is_valid_name(cleaned):
                return cleaned

    # =====================================================
    # PASS 2: Generic "Name:" label
    # =====================================================

    name_label_pattern = re.compile(
        r"^(?:Name)\s*[:\-]\s*([A-Za-z][A-Za-z\s]{3,50})",
        re.IGNORECASE | re.MULTILINE
    )

    for match in name_label_pattern.finditer(text):

        candidate = match.group(1).strip()
        candidate = re.split(r"[\d\n]", candidate)[0].strip()

        cleaned = clean_name_value(candidate)

        if cleaned and is_valid_name(cleaned):
            return cleaned

    # =====================================================
    # PASS 3: Inline "Name" anywhere on a line
    # =====================================================

    inline_name_pattern = re.compile(
        r"Name\s*[:\-]?\s*([A-Z][A-Za-z\s]{3,50})",
        re.IGNORECASE
    )

    for match in inline_name_pattern.finditer(text):

        candidate = match.group(1).strip()
        candidate = re.split(r"[\d\n]", candidate)[0].strip()

        cleaned = clean_name_value(candidate)

        if cleaned and is_valid_name(cleaned):
            return cleaned

    # =====================================================
    # PASS 4: Line after "To," or after a known header block
    # (Aadhaar cards often have name on a standalone line)
    # =====================================================

    skip_keywords = {
        "government", "india", "unique", "identification",
        "authority", "uidai", "aadhaar", "enrolment",
        "enrollment", "dob", "birth", "male", "female",
        "gender", "address", "father", "mother", "mobile",
        "phone", "email", "signature", "account", "branch",
        "bank", "income", "tax", "permanent", "card",
        "voter", "election", "school", "board", "marks",
        "result", "authenticate", "electronically", "generated",
        "republic", "department", "commission", "certificate",
        "passbook", "savings", "holder", "customer", "applicant",
        "name", "son", "daughter", "wife", "year", "date",
        "number", "no.", "pincode", "district", "state",
        "village", "street", "road", "lane", "nagar",
        "colony", "flat", "plot", "house", "near", "cross"
    }

    # Collect candidate lines with a scoring mechanism
    candidates = []

    for i, line in enumerate(lines):

        line = line.strip()

        if len(line) < 5 or len(line) > 60:
            continue

        lower = line.lower()

        # Must not contain digits
        if re.search(r"\d", line):
            continue

        # Must not contain special chars (except spaces)
        if not re.match(r"^[A-Za-z\s]+$", line):
            continue

        # Skip lines containing blocked keywords
        skip = False
        for kw in skip_keywords:
            if kw in lower:
                skip = True
                break

        if skip:
            continue

        words = line.split()

        # Name lines: 2–5 words, each capitalized or title-case
        if not (2 <= len(words) <= 5):
            continue

        # Each word min 2 chars
        if any(len(w) < 2 for w in words):
            continue

        # At least one word starts with uppercase
        if not any(w[0].isupper() for w in words):
            continue

        vowels = sum(c.lower() in "aeiou" for c in line)

        if vowels < 2:
            continue

        # Score: higher = more likely to be a name
        score = 0

        # Prefer lines where every word is title-cased
        if all(w.istitle() for w in words):
            score += 3

        # Prefer 2–3 word names
        if 2 <= len(words) <= 3:
            score += 2

        # Prefer lines earlier in the document
        # (names usually appear near the top)
        score -= i * 0.05

        candidates.append((score, line, i))

    if candidates:

        # Sort by score descending
        candidates.sort(key=lambda x: -x[0])

        for score, line, idx in candidates:

            cleaned = clean_name_value(line)

            if cleaned and is_valid_name(cleaned):
                return cleaned

    return ""


# =========================================================
# EXTRACT FATHER NAME  — FIXED
# =========================================================

def extract_father_name(text):

    # Tokens that signal end of a father-name capture
    stop_tokens = re.compile(
        r"\b(?:dob|date|birth|gender|male|female|address|mobile|phone|"
        r"email|pincode|district|state|village|road|flat|plot|"
        r"house|near|nagar|colony|branch|account|ifsc|bank|"
        r"government|india|uidai|aadhaar|enrolment|signature)\b",
        re.IGNORECASE
    )

    patterns = [
        # "Father's Name :" or "Father Name :"
        r"Father(?:'s|s)?\s*Name\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",

        # "S/O:" or "S/O " (son of)
        r"[Ss]\s*/\s*[Oo]\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",

        # "D/O:" or "D/O " (daughter of)
        r"[Dd]\s*/\s*[Oo]\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",

        # "W/O:" or "W/O " (wife of)
        r"[Ww]\s*/\s*[Oo]\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",

        # "Son of"
        r"[Ss]on\s+[Oo]f\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",

        # "Daughter of"
        r"[Dd]aughter\s+[Oo]f\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",

        # "Wife of"
        r"[Ww]ife\s+[Oo]f\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{1,60})",
    ]

    for pattern in patterns:

        match = re.search(pattern, text, re.IGNORECASE)

        if not match:
            continue

        candidate = match.group(1).strip()

        # Cut off at newline or digit
        candidate = re.split(r"[\d\n\r]", candidate)[0].strip()

        # Cut off at stop-word tokens
        stop_match = stop_tokens.search(candidate)
        if stop_match:
            candidate = candidate[:stop_match.start()].strip()

        # Strip trailing punctuation
        candidate = candidate.strip(" ,.-:/")

        if not candidate:
            continue

        # Clean: keep only letters and spaces
        cleaned = re.sub(r"[^A-Za-z\s]", "", candidate)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        if not cleaned or len(cleaned) < 3:
            continue

        words = cleaned.split()

        # Allow 1–5 words (father names can be a single word)
        if not (1 <= len(words) <= 5):
            continue

        if any(len(w) < 2 for w in words):
            continue

        vowels = sum(c.lower() in "aeiou" for c in cleaned)
        if vowels < 2:
            continue

        return cleaned.title()

    return ""


# =========================================================
# EXTRACT ADDRESS
# =========================================================

def extract_address(text):

    lines = text.splitlines()

    address_lines = []

    collecting = False

    address_keywords = [

        "address",
        "addr",
        "road",
        "street",
        "lane",
        "nagar",
        "colony",
        "village",
        "district",
        "mandal",
        "state",
        "flat",
        "plot",
        "house",
        "near",
        "cross",
        "main road",
        "pincode",
        "pin"
    ]

    stop_words = [

        "uidai",
        "government",
        "dob",
        "male",
        "female",
        "gender",
        "mobile",
        "phone",
        "email",
        "signature",
        "occupation",
        "nationality",
        "authenticate",
        "electronically",
        "generated",
        "aadhaar is valid",
        "aadhaar no",
        "enrolment"
    ]

    for line in lines:

        line = line.strip()

        if len(line) < 3:
            continue

        lower = line.lower()

        if any(
            word in lower
            for word in address_keywords
        ):
            collecting = True

        if collecting:

            if any(
                stop in lower
                for stop in stop_words
            ):
                break

            if len(line) > 100:
                continue

            weird_chars = len(
                re.findall(
                    r"[^A-Za-z0-9\s,\-\/]",
                    line
                )
            )

            if weird_chars > 5:
                continue

            address_lines.append(line)

    # =====================================================
    # PINCODE FALLBACK
    # =====================================================

    if not address_lines:

        for i, line in enumerate(lines):

            if re.search(r"\b\d{6}\b", line):

                start = max(0, i - 2)
                end = min(len(lines), i + 2)
                address_lines = lines[start:end]

                break

    address = ", ".join(address_lines)

    address = re.sub(
        r"Address\s*[:\-]?",
        "",
        address,
        flags=re.IGNORECASE
    )

    address = re.sub(r"\s+", " ", address)
    address = re.sub(r",+", ",", address)

    garbage_patterns = [
        r"To establish identity.*",
        r"This is electronically generated.*",
        r"Aadhaar is valid.*",
        r"Your Aadhaar No.*",
        r"VID.*",
        r"1947.*"
    ]

    for pattern in garbage_patterns:

        address = re.sub(
            pattern,
            "",
            address,
            flags=re.IGNORECASE
        )

    address = address.strip(" ,.-")

    return address[:250]


# =========================================================
# EXTRACT DOB
# =========================================================

def extract_dob(text):

    patterns = [

        r"DOB\s*[:\-]?\s*(\d{2}[\/\-]\d{2}[\/\-]\d{4})",

        r"Date of Birth\s*[:\-]?\s*(\d{2}[\/\-]\d{2}[\/\-]\d{4})",

        r"\b(\d{2}[\/\-]\d{2}[\/\-]\d{4})\b",

        r"\b(\d{2}[\/\-]\d{2}[\/\-]\d{2})\b"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return match.group(1)

    return ""


# =========================================================
# EXTRACT GENDER
# =========================================================

def extract_gender(text):

    match = re.search(
        r"\b(Male|Female|Transgender)\b",
        text,
        re.IGNORECASE
    )

    if match:
        return match.group(1).title()

    return ""


# =========================================================
# EXTRACT AADHAAR
# =========================================================

def extract_aadhaar(text):

    match = re.search(
        r"\b\d{4}\s?\d{4}\s?\d{4}\b",
        text
    )

    if match:

        aadhaar = match.group(0).replace(" ", "")

        return aadhaar

    return ""


# =========================================================
# EXTRACT PAN
# =========================================================

def extract_pan(text):

    match = re.search(
        r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
        text
    )

    if match:
        return match.group(0)

    return ""


# =========================================================
# EXTRACT MOBILE
# =========================================================

def extract_mobile(text):

    match = re.search(
        r"(?:\+91[\-\s]?)?[6-9]\d{9}",
        text
    )

    if match:

        mobile = match.group(0)
        mobile = re.sub(r"[\+\-\s]", "", mobile)

        return mobile[-10:]

    return ""


# =========================================================
# EXTRACT EMAIL
# =========================================================

def extract_email(text):

    match = re.search(
        r"[\w\.-]+@[\w\.-]+\.\w+",
        text
    )

    if match:
        return match.group(0)

    return ""


# =========================================================
# EXTRACT BANK DETAILS
# =========================================================

def extract_bank_details(text):

    data = {
        "account_no": "",
        "ifsc": "",
        "branch": "",
        "bank_name": ""
    }

    match = re.search(
        r"(?:Account\s*(?:No|Number)?\s*[:\-]?\s*)(\d{9,18})",
        text,
        re.IGNORECASE
    )

    if match:
        data["account_no"] = match.group(1)

    match = re.search(
        r"\b[A-Z]{4}0[A-Z0-9]{6}\b",
        text
    )

    if match:
        data["ifsc"] = match.group(0)

    match = re.search(
        r"Branch\s*[:\-]?\s*(.+)",
        text,
        re.IGNORECASE
    )

    if match:
        branch = match.group(1).split("\n")[0]
        data["branch"] = branch[:80]

    banks = [
        "State Bank of India",
        "SBI",
        "HDFC Bank",
        "ICICI Bank",
        "Axis Bank",
        "Canara Bank",
        "Union Bank"
    ]

    for bank in banks:

        if bank.lower() in text.lower():
            data["bank_name"] = bank
            break

    return data


# =========================================================
# MAIN EXTRACTION
# =========================================================

def extract_details(text, doc_type=None):

    text = clean_text(text)

    if not doc_type:
        doc_type = detect_document_type(text)

    data = {

        "doc_type": doc_type,

        "name": extract_name(text),

        "father_name": extract_father_name(text),

        "dob": extract_dob(text),

        "gender": extract_gender(text),

        "aadhaar": extract_aadhaar(text),

        "pan": extract_pan(text),

        "mobile": extract_mobile(text),

        "telephone": extract_mobile(text),

        "email": extract_email(text),

        "address": extract_address(text),

        "indian_address": extract_address(text),

        "overseas_address": extract_address(text),

        "nationality": "Indian",

        "occupation": "Private Employee"
    }

    if doc_type == "passbook":

        bank = extract_bank_details(text)
        data.update(bank)

    return data


# =========================================================
# FORM FILLER
# =========================================================

def fill_form(form_type, docs_texts):

    extracted_docs = []

    for key, text in docs_texts.items():

        extracted = extract_details(text, key)
        extracted_docs.append(extracted)

    form = {

        "name": "",
        "father_name": "",
        "dob": "",
        "gender": "",
        "aadhaar": "",
        "pan": "",
        "mobile": "",
        "telephone": "",
        "email": "",
        "address": "",
        "indian_address": "",
        "overseas_address": "",
        "occupation": "Private Employee",
        "nationality": "Indian",
        "branch": "",
        "account_no": "",
        "ifsc": "",
        "bank_name": "",
        "account_type": "Savings",
        "photo_uploaded": False,
        "signature_uploaded": False
    }

    priority = [
        "aadhaar",
        "pan",
        "voter_id",
        "passbook",
        "marksheet_10"
    ]

    for doc_type in priority:

        for doc in extracted_docs:

            if doc.get("doc_type") != doc_type:
                continue

            for key, value in doc.items():

                if value and not form.get(key):
                    form[key] = value

    for doc in extracted_docs:

        if doc["doc_type"] == "photo":
            form["photo_uploaded"] = True

        if doc["doc_type"] == "signature":
            form["signature_uploaded"] = True

    if form["address"]:
        form["indian_address"] = form["address"]
        form["overseas_address"] = form["address"]

    if form["mobile"]:
        form["telephone"] = form["mobile"]

    return form