from flask import Flask, render_template, request, send_file
from werkzeug.utils import secure_filename

import os
import uuid
import cv2
import easyocr
import traceback

from pdf2image import convert_from_path

from utils.extractor import fill_form
from utils.pdf_generator import generate_pdf

# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)

# =========================================================
# PROJECT DIRECTORIES
# =========================================================

BASE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

UPLOAD_FOLDER = os.path.join(
    BASE_DIR,
    "uploads"
)

GENERATED_FOLDER = os.path.join(
    BASE_DIR,
    "generated_forms"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)

os.makedirs(
    GENERATED_FOLDER,
    exist_ok=True
)

# =========================================================
# ALLOWED FILE TYPES
# =========================================================

ALLOWED_EXTENSIONS = {
    "png",
    "jpg",
    "jpeg",
    "pdf"
}

def allowed_file(filename):

    return (
        "." in filename
        and
        filename.rsplit(
            ".",
            1
        )[1].lower() in ALLOWED_EXTENSIONS
    )

# =========================================================
# FORM DOCUMENT TYPES
# =========================================================

FORM_DOC_KEYS = {

    "account": [
        "aadhaar",
        "voter_id",
        "pan",
        "photo",
        "signature"
    ],

    "atm": [
        "passbook",
        "aadhaar"
    ],

    "pan": [
        "aadhaar",
        "marksheet_10"
    ]
}

FORM_TYPE_MAP = {

    "account": "bank_account",

    "atm": "atm_card",

    "pan": "pan_application"
}

# =========================================================
# OCR READER
# =========================================================

reader = easyocr.Reader(
    ['en'],
    gpu=False,
    verbose=False
)

# =========================================================
# HOME PAGE
# =========================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )

# =========================================================
# REQUIREMENTS PAGE
# =========================================================

@app.route(
    "/requirements",
    methods=["POST"]
)
def requirements():

    form_type = request.form.get(
        "form_type",
        ""
    )

    if form_type not in FORM_DOC_KEYS:

        return """
        <h2>
        Invalid Form Type
        </h2>
        """

    return render_template(
        "requirements.html",
        form_type=form_type
    )

# =========================================================
# BLUR CHECK
# =========================================================

def is_blurry(image_path):

    image = cv2.imread(image_path)

    if image is None:
        return True

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    blur_value = cv2.Laplacian(
        gray,
        cv2.CV_64F
    ).var()

    return blur_value < 40

# =========================================================
# IMAGE PREPROCESSING
# =========================================================

def preprocess_image(image_path):

    image = cv2.imread(image_path)

    if image is None:
        return None

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    gray = cv2.bilateralFilter(
        gray,
        11,
        17,
        17
    )

    processed = cv2.threshold(
        gray,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )[1]

    return processed

# =========================================================
# OCR FROM IMAGE
# =========================================================

def extract_text_from_image(filepath):

    try:

        processed = preprocess_image(
            filepath
        )

        if processed is None:
            return ""

        temp_path = os.path.join(
            UPLOAD_FOLDER,
            f"processed_{uuid.uuid4()}.jpg"
        )

        cv2.imwrite(
            temp_path,
            processed
        )

        result = reader.readtext(
            temp_path,
            detail=0,
            paragraph=False
        )

        if os.path.exists(temp_path):

            os.remove(temp_path)

        return "\n".join(result)

    except Exception as e:

        print("OCR ERROR:", e)

        return ""

# =========================================================
# PROCESS PDF
# =========================================================

def process_pdf(filepath):

    text = ""

    try:

        pages = convert_from_path(
            filepath,
            dpi=200
        )

        for index, page in enumerate(pages):

            temp_image_path = os.path.join(
                UPLOAD_FOLDER,
                f"pdf_page_{index}.jpg"
            )

            page.save(
                temp_image_path,
                "JPEG"
            )

            text += (
                "\n"
                + extract_text_from_image(
                    temp_image_path
                )
            )

            if os.path.exists(temp_image_path):

                os.remove(temp_image_path)

    except Exception as e:

        print("PDF ERROR:", e)

    return text

# =========================================================
# OCR SINGLE FILE
# =========================================================

def ocr_file(file, doc_key):

    if doc_key in [
        "photo",
        "signature"
    ]:

        return doc_key

    filename = (
        str(uuid.uuid4())
        + "_"
        + secure_filename(file.filename)
    )

    filepath = os.path.join(
        app.config["UPLOAD_FOLDER"],
        filename
    )

    file.save(filepath)

    ext = filepath.rsplit(
        ".",
        1
    )[-1].lower()

    try:

        if ext in [
            "jpg",
            "jpeg",
            "png"
        ]:

            if is_blurry(filepath):

                return None

            return extract_text_from_image(
                filepath
            )

        elif ext == "pdf":

            return process_pdf(
                filepath
            )

    finally:

        if os.path.exists(filepath):

            os.remove(filepath)

    return ""

# =========================================================
# UPLOAD ROUTE
# =========================================================

@app.route(
    "/upload",
    methods=["POST"]
)
def upload():

    try:

        form_type = request.form.get(
            "form_type",
            ""
        )

        if form_type not in FORM_DOC_KEYS:

            return """
            <h2>
            Invalid Form Type
            </h2>
            """

        docs_texts = {}

        expected_keys = FORM_DOC_KEYS[
            form_type
        ]

        for doc_key in expected_keys:

            file = request.files.get(
                doc_key
            )

            if not file:
                continue

            if file.filename == "":
                continue

            if not allowed_file(
                file.filename
            ):

                return f"""
                <h2>
                Invalid file format for {doc_key}
                </h2>
                """

            ocr_text = ocr_file(
                file,
                doc_key
            )

            if ocr_text is None:

                return f"""
                <h2>
                Uploaded {doc_key} image is blurry.
                Please upload clear image.
                </h2>
                """

            docs_texts[doc_key] = ocr_text

            print(f"\n===== OCR : {doc_key} =====\n")
            print(ocr_text)

        mobile_number = request.form.get("mobile_number", "")
        registered_mobile_number = request.form.get("registered_mobile_number", "")
        email_id = request.form.get("email_id", "")
        bank_account_number = request.form.get("bank_account_number", "")

        manual_text = ""

        if mobile_number:
            manual_text += f"\nMobile: {mobile_number}"

        if registered_mobile_number:
            manual_text += f"\nMobile: {registered_mobile_number}"

        if email_id:
            manual_text += f"\nEmail: {email_id}"

        if bank_account_number:
            manual_text += f"\nAccount Number: {bank_account_number}"

        if manual_text:
            docs_texts["manual_contact"] = manual_text

        fill_form_type = FORM_TYPE_MAP[form_type]

        data = fill_form(
            fill_form_type,
            docs_texts
        )

        invalid_words = [
            "male",
            "female",
            "dob",
            "address",
            "government",
            "india",
            "uidai",
            "signature",
            "branch",
            "account"
        ]

        for key in ["name", "father_name", "mother_name"]:

            value = data.get(key, "")

            if value:

                lower = value.lower()

                for word in invalid_words:

                    if word in lower:

                        data[key] = ""
                        break

        if mobile_number:
            data["mobile"] = mobile_number
            data["telephone"] = mobile_number

        if registered_mobile_number:
            data["mobile"] = registered_mobile_number
            data["telephone"] = registered_mobile_number

        if email_id:
            data["email"] = email_id

        if bank_account_number:
            data["account_no"] = bank_account_number

        if data.get("address"):
            data["indian_address"] = data["address"]
            data["overseas_address"] = data["address"]

        all_fields = [
            "name","dob","gender","aadhaar","pan","voter_id","mobile",
            "telephone","email","address","indian_address","overseas_address",
            "father_name","mother_name","occupation","nationality","branch",
            "account_no","ifsc","bank_name","account_type","roll_no",
            "school_name","board_name","pass_year","percentage","grade",
            "second_applicant","third_applicant","photo_uploaded","signature_uploaded"
        ]

        for field in all_fields:
            if field not in data:
                data[field] = ""

        print("\n========== FINAL EXTRACTED DATA ==========\n")

        for k, v in data.items():
            print(f"{k:<25}: {v}")

        templates = {
            "account": "account_form.html",
            "atm": "atm_card.html",
            "pan": "pan_card.html"
        }

        return render_template(
            templates[form_type],
            data=data
        )

    except Exception as e:

        print("\nUPLOAD ERROR:\n")
        traceback.print_exc()

        return f"""
        <h2>Application Error</h2>
        <p>{str(e)}</p>
        """

# =========================================================
# GENERATE PDF
# =========================================================

@app.route("/generate_pdf", methods=["POST"])
def generate_pdf_route():

    try:

        form_type = request.form.get("form_type", "")
        data = request.form.to_dict()

        templates = {
            "account": "account_form.html",
            "atm": "atm_card.html",
            "pan": "pan_card.html"
        }

        template_name = templates.get(form_type)

        if not template_name:
            return "<h2>Invalid Form Type</h2>"

        rendered_html = render_template(
            template_name,
            data=data
        )

        temp_html = os.path.join(
            GENERATED_FOLDER,
            f"{uuid.uuid4()}.html"
        )

        with open(temp_html, "w", encoding="utf-8") as file:
            file.write(rendered_html)

        output_pdf = os.path.join(
            GENERATED_FOLDER,
            f"{uuid.uuid4()}.pdf"
        )

        generate_pdf(
            temp_html,
            output_pdf
        )

        return send_file(
            output_pdf,
            as_attachment=True
        )

    except Exception as e:

        print("\nPDF ERROR:\n")
        traceback.print_exc()

        return f"""
        <h2>PDF Generation Failed</h2>
        <p>{str(e)}</p>
        """

# =========================================================
# RUN APP
# =========================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        threaded=True
    )