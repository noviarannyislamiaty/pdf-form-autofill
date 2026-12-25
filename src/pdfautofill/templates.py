"""Create the fillable AcroForm templates (and one non-fillable PDF) with reportlab.

Everything here is generated locally so the project needs no third-party PDFs.
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from . import CLIENT_NAME

COURSES = [
    "Python Foundations",
    "Data Visualisation",
    "SQL for Analysts",
    "Spreadsheet Automation",
    "Intro to Machine Learning",
]
DELIVERY_MODES = ["online", "onsite", "hybrid"]
GRADES = ["Pass", "Merit", "Distinction"]

INK = colors.HexColor("#191919")
MUTED = colors.HexColor("#666666")
ACCENT = colors.HexColor("#1b64be")


def _header(c: canvas.Canvas, width: float, height: float, title: str) -> None:
    c.setFillColor(ACCENT)
    c.rect(0, height - 70, width, 70, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(40, height - 38, CLIENT_NAME)
    c.setFont("Helvetica", 11)
    c.drawString(40, height - 56, title)


def _label(c: canvas.Canvas, x: float, y: float, text: str) -> None:
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8.5)
    c.drawString(x, y, text)


def build_enrollment_form(path: str | Path) -> Path:
    """Single-page enrollment form with every common AcroForm widget type."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = A4
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("Course Enrollment Form")
    c.setAuthor(CLIENT_NAME)
    _header(c, width, height, "Course Enrollment Form  -  please complete all required (*) fields")
    f = c.acroForm
    common = dict(borderColor=MUTED, fillColor=colors.HexColor("#f5f8fc"), textColor=INK,
                  borderWidth=0.8, forceBorder=True)

    y = height - 110
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "1. Student details")

    _label(c, 40, y - 18, "Student ID")
    f.textfield(name="student_id", x=40, y=y - 40, width=110, height=18, maxlen=10, fontSize=10, **common)
    _label(c, 165, y - 18, "Full name *")
    f.textfield(name="full_name", x=165, y=y - 40, width=230, height=18, maxlen=40, fontSize=10, **common)
    _label(c, 410, y - 18, "Date of birth (DD/MM/YYYY) *")
    f.textfield(name="date_of_birth", x=410, y=y - 40, width=140, height=18, maxlen=10, fontSize=10, **common)

    _label(c, 40, y - 58, "Email *")
    f.textfield(name="email", x=40, y=y - 80, width=270, height=18, maxlen=60, fontSize=10, **common)
    _label(c, 325, y - 58, "Phone")
    f.textfield(name="phone", x=325, y=y - 80, width=225, height=18, maxlen=20, fontSize=10, **common)

    _label(c, 40, y - 98, "Postal address")
    f.textfield(name="address", x=40, y=y - 150, width=510, height=44, maxlen=200, fontSize=9,
                fieldFlags="multiline", **common)

    y = y - 185
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "2. Course selection")
    _label(c, 40, y - 18, "Course *")
    f.choice(name="course", options=COURSES, value=COURSES[0], x=40, y=y - 40, width=230, height=18,
             fieldFlags="combo", fontSize=10, **common)
    _label(c, 285, y - 18, "Start date (DD/MM/YYYY) *")
    f.textfield(name="start_date", x=285, y=y - 40, width=130, height=18, maxlen=10, fontSize=10, **common)
    _label(c, 430, y - 18, "Fee due")
    f.textfield(name="fee_due", x=430, y=y - 40, width=120, height=18, maxlen=14, fontSize=10, **common)

    _label(c, 40, y - 58, "Delivery mode *")
    for i, mode in enumerate(DELIVERY_MODES):
        x = 40 + i * 110
        f.radio(name="delivery_mode", value=mode, x=x, y=y - 78, size=12, selected=False,
                buttonStyle="circle", borderColor=MUTED, fillColor=colors.white, textColor=ACCENT)
        c.setFillColor(INK)
        c.setFont("Helvetica", 10)
        c.drawString(x + 17, y - 75, mode.capitalize())

    y = y - 110
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "3. Consent and support")
    boxes = [
        ("consent_terms", "I accept the terms of enrollment *"),
        ("consent_marketing", "Send me news about future courses"),
        ("needs_accessibility", "I would like to discuss accessibility support"),
        ("is_adult", "I am 18 or older (computed from date of birth)"),
    ]
    for i, (name, text) in enumerate(boxes):
        yy = y - 24 - i * 20
        f.checkbox(name=name, x=40, y=yy, size=12, checked=False, buttonStyle="check",
                   borderColor=MUTED, fillColor=colors.white, textColor=ACCENT)
        c.setFillColor(INK)
        c.setFont("Helvetica", 10)
        c.drawString(58, yy + 2, text)

    y = y - 115
    _label(c, 40, y, "Notes for the course team")
    f.textfield(name="notes", x=40, y=y - 70, width=510, height=62, maxlen=400, fontSize=9,
                fieldFlags="multiline", **common)

    c.setFillColor(MUTED)
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(40, 40, f"{CLIENT_NAME} is a fictional organisation used for a software demo.")
    c.showPage()
    c.save()
    return path


def build_certificate(path: str | Path) -> Path:
    """Landscape completion certificate with text fields and a grade dropdown."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = landscape(A4)
    c = canvas.Canvas(str(path), pagesize=(width, height))
    c.setTitle("Certificate of Completion")
    c.setStrokeColor(ACCENT)
    c.setLineWidth(6)
    c.rect(24, 24, width - 48, height - 48)
    c.setLineWidth(1)
    c.rect(36, 36, width - 72, height - 72)
    c.setFillColor(ACCENT)
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(width / 2, height - 110, "Certificate of Completion")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 13)
    c.drawCentredString(width / 2, height - 140, f"{CLIENT_NAME} certifies that")
    f = c.acroForm
    plain = dict(borderWidth=0, fillColor=colors.white, textColor=INK, forceBorder=False)
    f.textfield(name="recipient_name", x=width / 2 - 250, y=height - 200, width=500, height=36,
                maxlen=40, fontSize=24, **plain)
    c.setStrokeColor(MUTED)
    c.line(width / 2 - 250, height - 203, width / 2 + 250, height - 203)
    c.drawCentredString(width / 2, height - 230, "has successfully completed the course")
    f.textfield(name="course_title", x=width / 2 - 220, y=height - 280, width=440, height=28,
                maxlen=40, fontSize=18, **plain)
    labels = [("Completion date", "completion_date", 120), ("Hours", "hours", 60),
              ("Certificate no.", "certificate_no", 130)]
    x = 90
    for text, name, w in labels:
        _label(c, x, 175, text)
        f.textfield(name=name, x=x, y=150, width=w, height=20, maxlen=16, fontSize=11,
                    borderColor=MUTED, borderWidth=0.6, fillColor=colors.white, textColor=INK, forceBorder=True)
        x += w + 24
    _label(c, x, 175, "Grade")
    f.choice(name="grade", options=GRADES, value=GRADES[0], x=x, y=150, width=100, height=20,
             fieldFlags="combo", fontSize=11, borderColor=MUTED, borderWidth=0.6,
             fillColor=colors.white, textColor=INK, forceBorder=True)
    _label(c, 600, 175, "Signed on behalf of the training team")
    f.textfield(name="signatory", x=600, y=150, width=190, height=20, maxlen=30, fontSize=11,
                borderColor=MUTED, borderWidth=0.6, fillColor=colors.white, textColor=INK, forceBorder=True)
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Oblique", 8)
    c.drawCentredString(width / 2, 50, "Fictional organisation - generated for a software demo.")
    c.showPage()
    c.save()
    _center_fields(path, ["recipient_name", "course_title"])
    return path


def _center_fields(path: Path, names: list[str]) -> None:
    """reportlab cannot set text alignment, so set /Q 1 (centred) afterwards."""
    import pymupdf

    doc = pymupdf.open(str(path))
    for page in doc:
        for w in page.widgets() or []:
            if w.field_name in names:
                doc.xref_set_key(w.xref, "Q", "1")
    data = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    path.write_bytes(data)


def build_plain_letter(path: str | Path) -> Path:
    """A NON-fillable attendance letter (no AcroForm). Used by overlay mode."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = A4
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("Attendance Confirmation")
    _header(c, width, height, "Attendance Confirmation Letter (scanned-style, no form fields)")
    c.setFillColor(INK)
    c.setFont("Helvetica", 11)
    rows = [("To:", 140), ("Date:", 170), ("Course:", 230), ("Attendance:", 260), ("Reference:", 290)]
    for text, top in rows:
        c.drawString(60, height - top, text)
        c.setStrokeColor(MUTED)
        c.line(140, height - top - 3, 520, height - top - 3)
    c.setFont("Helvetica", 10.5)
    body = [
        "This letter confirms that the person named above attended the course listed",
        "for the attendance rate shown. Please keep it for your records.",
    ]
    for i, line in enumerate(body):
        c.drawString(60, height - 340 - i * 16, line)
    c.drawString(60, height - 420, "Course office")
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(60, 40, f"{CLIENT_NAME} is a fictional organisation used for a software demo.")
    c.showPage()
    c.save()
    return path


def build_all(out_dir: str | Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    return {
        "enrollment": build_enrollment_form(out_dir / "enrollment_form.pdf"),
        "certificate": build_certificate(out_dir / "certificate.pdf"),
        "letter": build_plain_letter(out_dir / "attendance_letter_plain.pdf"),
    }
