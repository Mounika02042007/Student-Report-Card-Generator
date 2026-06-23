import os
import datetime as dt

import bcrypt
import mysql.connector
import streamlit as st
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm

# -----------------------------
# Config
# -----------------------------

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(PROJECT_DIR, "generated_reports")
os.makedirs(GENERATED_DIR, exist_ok=True)


def env(name: str, default=None):
    return os.environ.get(name, default)


DB_CONFIG = {
    "host": env("MYSQL_HOST", "localhost"),
    "port": int(env("MYSQL_PORT", "3306")),
    "user": env("MYSQL_USER", "root"),
    "password": env("MYSQL_PASSWORD", "Mounika@02"),
    "database": env("MYSQL_DATABASE", "report_card_db"),
    "autocommit": True,
}

# School identity shown on the web app and printed on every report card.
# Override any of these with environment variables, or just edit the
# defaults below. Drop a file named "logo.png" in the project folder to
# have it appear automatically on the report card header.
SCHOOL_NAME = env("SCHOOL_NAME", "Sunrise Public School")
SCHOOL_ADDRESS = env("SCHOOL_ADDRESS", "123 Education Lane, Hyderabad, Telangana - 500081")
SCHOOL_TAGLINE = env("SCHOOL_TAGLINE", "Affiliated to CBSE  |  Estd. 1998")

# Name printed under the Principal's signature on every report card.
PRINCIPAL_NAME = env("PRINCIPAL_NAME", "R. Sharma")


def get_conn():
    return mysql.connector.connect(**DB_CONFIG)


# -----------------------------
# DB helpers
# -----------------------------

def fetch_one(query, params=()):
    with get_conn() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params)
        return cur.fetchone()


def fetch_all(query, params=()):
    with get_conn() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params)
        return cur.fetchall()


def exec_query(query, params=()):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(query, params)
        return cur.lastrowid


# -----------------------------
# Auth + RBAC
# -----------------------------

def hash_password(pw: str) -> bytes:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw.encode("utf-8"), salt)


def verify_password(pw: str, pw_hash) -> bool:
    if not pw_hash:
        return False
    return bcrypt.checkpw(pw.encode("utf-8"), pw_hash)


def ensure_streamlit_session():
    if "auth" not in st.session_state:
        st.session_state.auth = None


def login_user(identifier: str, role: str, password: str | None = None, dob: str | None = None):
    if role == "admin":
        user = fetch_one(
            "SELECT * FROM users WHERE role='admin' AND username=%s LIMIT 1",
            (identifier,),
        )
        if not user:
            return None

        if not verify_password(password or "", user.get("password_hash")):
            return None

        return user

    if role == "teacher":
        user = fetch_one(
            "SELECT * FROM users WHERE role='teacher' AND teacher_id=%s LIMIT 1",
            (identifier,),
        )

        if not user:
            return None

        # SIMPLE PASSWORD CHECK (hardcoded)
        if password != "1234":
            return None

        return user

    if role == "student":
        student = fetch_one(
            "SELECT * FROM students WHERE roll_no=%s AND date_of_birth=%s LIMIT 1",
            (identifier, dob),
        )

        if not student:
            return None

        user = fetch_one(
            "SELECT * FROM users WHERE role='student' AND student_id=%s LIMIT 1",
            (student["student_id"],),
        )

        return user

    return None

def logout():
    st.session_state.auth = None


def require_auth():
    if not st.session_state.auth:
        st.error("Please log in.")
        st.stop()


def require_role(*roles: str):
    require_auth()
    if st.session_state.auth.get("role") not in roles:
        st.error("Access denied.")
        st.stop()


# -----------------------------
# Report logic
# -----------------------------

def compute_term_totals(student_id: int, term_id: int):
    rows = fetch_all(
        """
        SELECT m.subject_id, s.name AS subject_name, m.marks_obtained, m.max_marks
        FROM marks m
        JOIN subjects s ON s.subject_id = m.subject_id
        WHERE m.student_id=%s AND m.term_id=%s
        ORDER BY s.name
        """,
        (student_id, term_id),
    )

    total_obtained = 0.0
    total_max = 0.0
    details = []

    for r in rows:
        mo = float(r["marks_obtained"])
        mx = float(r["max_marks"])
        total_obtained += mo
        total_max += mx
        details.append(r)

    percentage = (total_obtained / total_max * 100.0) if total_max else 0.0
    return details, total_obtained, total_max, percentage


def draw_signature_r_sharma(c, x, y, scale=1.0, color=None):
    """
    Draws a stylized elegant cursive signature reading 'R. Sharma'
    using bezier curves directly on the ReportLab canvas. This is a
    generated vector graphic (not a scanned/real handwritten signature
    or any kind of cryptographic/legal signing) — it's purely a visual
    flourish placed above the "Principal" line on the printed report.

    (x, y) is the baseline starting point (left edge). scale resizes
    the whole signature uniformly.
    """
    from reportlab.lib import colors as _colors

    if color is None:
        color = _colors.HexColor("#1a1a2e")

    c.saveState()
    c.translate(x, y)
    c.scale(scale, scale)

    c.setStrokeColor(color)
    c.setLineWidth(1.4)
    c.setLineCap(1)  # round caps for an ink-like flow
    c.setLineJoin(1)

    p = c.beginPath()

    # ---- Capital "R" (looping cursive form) ----
    p.moveTo(0, 0)
    p.curveTo(-2, 14, 2, 26, 10, 28)
    p.curveTo(20, 30, 20, 18, 10, 16)
    p.curveTo(4, 15, 2, 13, 6, 11)
    p.curveTo(14, 7, 24, 2, 30, -4)

    # ---- period after "R" ----
    p.moveTo(34, 2)
    p.curveTo(35, 4, 37, 4, 38, 2)
    p.curveTo(37, 0, 35, 0, 34, 2)

    # ---- connecting flourish into "Sharma" ----
    p.moveTo(40, 4)
    p.curveTo(46, 12, 50, 16, 56, 14)

    # ---- "S" (cursive) ----
    p.curveTo(62, 12, 58, 4, 50, 4)
    p.curveTo(44, 4, 44, 12, 50, 14)
    p.curveTo(58, 17, 64, 10, 60, 2)
    p.curveTo(58, -2, 52, -2, 48, 0)

    # ---- "h" ----
    p.moveTo(64, 0)
    p.curveTo(64, 16, 64, 24, 66, 28)
    p.curveTo(67, 20, 68, 10, 70, 6)
    p.curveTo(73, -1, 78, 0, 78, 6)
    p.curveTo(78, 10, 76, 10, 75, 6)

    # ---- "a" ----
    p.moveTo(80, 6)
    p.curveTo(78, 10, 78, 0, 84, 0)
    p.curveTo(90, 0, 90, 10, 84, 10)
    p.curveTo(80, 10, 80, 4, 86, 2)
    p.lineTo(92, 0)
    p.curveTo(94, -1, 95, 2, 95, 6)

    # ---- "r" ----
    p.moveTo(98, 0)
    p.curveTo(98, 8, 99, 12, 101, 14)
    p.curveTo(102, 10, 104, 6, 108, 6)

    # ---- "m" (two humps) ----
    p.moveTo(110, 0)
    p.curveTo(110, 8, 111, 12, 113, 14)
    p.curveTo(114, 9, 116, 5, 119, 5)
    p.curveTo(122, 5, 122, 9, 121, 14)
    p.curveTo(123, 9, 125, 5, 128, 5)
    p.curveTo(131, 5, 131, 9, 130, 14)

    # ---- "a" (final letter) ----
    p.moveTo(133, 6)
    p.curveTo(131, 10, 131, 0, 137, 0)
    p.curveTo(143, 0, 143, 10, 137, 10)
    p.curveTo(133, 10, 133, 4, 139, 2)
    p.lineTo(145, 0)
    p.curveTo(148, -1, 150, 4, 150, 8)

    # ---- closing flourish / underline swash ----
    p.moveTo(0, -10)
    p.curveTo(30, -16, 90, -16, 152, -9)

    c.drawPath(p, stroke=1, fill=0)
    c.restoreState()


def generate_pdf_report(student, term, details, total_obtained, total_max, percentage, out_path: str):
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle

    # ---- Palette ----
    NAVY = colors.HexColor("#0d1b2a")
    ROYAL_BLUE = colors.HexColor("#2d6cdf")
    GOLD = colors.HexColor("#d4a017")
    LIGHT_BG = colors.HexColor("#eef3ff")
    CARD_BG = colors.HexColor("#f5f7fb")
    GREEN = colors.HexColor("#1e8e3e")
    RED = colors.HexColor("#c5221f")
    ORANGE = colors.HexColor("#e8710a")
    TEAL = colors.HexColor("#0b8793")

    def grade_for(percent: float):
        if percent >= 90:
            return "A+", GREEN
        elif percent >= 80:
            return "A", TEAL
        elif percent >= 70:
            return "B", ROYAL_BLUE
        elif percent >= 60:
            return "C", ORANGE
        else:
            return "D", RED

    c = canvas.Canvas(out_path, pagesize=A4)
    width, height = A4
    margin = 15 * mm
    content_width = width - 2 * margin
    cursor = height  # vertical "pen" position, moves top -> bottom

    # ================= TOP ACCENT STRIP =================
    strip_h = 4 * mm
    c.setFillColor(GOLD)
    c.rect(0, cursor - strip_h, width, strip_h, fill=1, stroke=0)
    cursor -= strip_h

    # ================= SCHOOL HEADER BAND =================
    header_h = 50 * mm
    c.setFillColor(NAVY)
    c.rect(0, cursor - header_h, width, header_h, fill=1, stroke=0)

    logo_path = os.path.join(PROJECT_DIR, "logo.png")
    has_logo = os.path.exists(logo_path)
    text_left = margin

    if has_logo:
        logo_size = 32 * mm
        logo_y = cursor - header_h + (header_h - logo_size) / 2
        c.drawImage(
            logo_path, margin, logo_y,
            width=logo_size, height=logo_size,
            mask="auto", preserveAspectRatio=True,
        )
        text_left = margin + logo_size + 8 * mm

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(text_left, cursor - 20 * mm, SCHOOL_NAME)

    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#cfe0ff"))
    c.drawString(text_left, cursor - 28 * mm, SCHOOL_ADDRESS)
    c.drawString(text_left, cursor - 35 * mm, SCHOOL_TAGLINE)

    cursor -= header_h

    # ================= TITLE / TERM BAND =================
    title_h = 13 * mm
    c.setFillColor(GOLD)
    c.rect(0, cursor - title_h, width, title_h, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(margin, cursor - title_h + 4.5 * mm, "STUDENT REPORT CARD")
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(
        width - margin, cursor - title_h + 4.5 * mm,
        f"{term['term_name']}  \u2022  {term['academic_year']}",
    )
    cursor -= title_h
    cursor -= 8 * mm  # gap

    # ================= STUDENT INFO CARD =================
    card_h = 28 * mm
    c.setFillColor(CARD_BG)
    c.roundRect(margin, cursor - card_h, content_width, card_h, 8, fill=1, stroke=0)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin + 8 * mm, cursor - 11 * mm, f"{student['first_name']} {student['last_name']}")
    c.setFont("Helvetica", 10)
    c.drawString(margin + 8 * mm, cursor - 19 * mm, f"Roll No: {student['roll_no']}")

    c.setFont("Helvetica", 10)
    c.drawRightString(width - margin - 8 * mm, cursor - 11 * mm, f"Term: {term['term_name']}")
    c.drawRightString(width - margin - 8 * mm, cursor - 19 * mm, f"Academic Year: {term['academic_year']}")

    cursor -= card_h
    cursor -= 10 * mm  # gap

    # ================= MARKS TABLE =================
    data = [["Subject", "Marks", "Percentage", "Grade"]]
    row_grade_colors = []

    for row in details:
        mo = float(row["marks_obtained"])
        mx = float(row["max_marks"])
        percent = (mo / mx) * 100 if mx else 0
        grade, grade_color = grade_for(percent)
        row_grade_colors.append(grade_color)
        data.append([row["subject_name"], f"{mo:g}/{mx:g}", f"{percent:.1f}%", grade])

    table = Table(data, colWidths=[70 * mm, 35 * mm, 40 * mm, 35 * mm])

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 11),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),

        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 10),
        ("TOPPADDING", (0, 1), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#d0d8e8")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ALIGN", (0, 1), (0, -1), "LEFT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
    ]

    for i, grade_color in enumerate(row_grade_colors, start=1):
        style_cmds.append(("TEXTCOLOR", (3, i), (3, i), grade_color))
        style_cmds.append(("FONTNAME", (3, i), (3, i), "Helvetica-Bold"))

    table.setStyle(TableStyle(style_cmds))

    _, table_height = table.wrapOn(c, content_width, cursor)
    table.drawOn(c, margin, cursor - table_height)
    cursor -= table_height
    cursor -= 10 * mm  # gap

    # ================= SUMMARY BAND =================
    summary_h = 26 * mm
    passed = percentage >= 35  # adjust pass mark threshold here if needed
    overall_grade, _ = grade_for(percentage)
    band_color = colors.HexColor("#e6f4ea") if passed else colors.HexColor("#fce8e6")
    result_color = GREEN if passed else RED

    c.setFillColor(band_color)
    c.roundRect(margin, cursor - summary_h, content_width, summary_h, 8, fill=1, stroke=0)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(margin + 8 * mm, cursor - 11 * mm, f"Total: {total_obtained:.2f} / {total_max:.2f}")
    c.drawString(margin + 8 * mm, cursor - 19 * mm,
                 f"Percentage: {percentage:.2f}%   Overall Grade: {overall_grade}")

    c.setFillColor(result_color)
    c.setFont("Helvetica-Bold", 14)
    c.drawRightString(width - margin - 8 * mm, cursor - 16 * mm, "PASS" if passed else "FAIL")

    cursor -= summary_h
    cursor -= 16 * mm  # gap

    # ================= SIGNATURES =================
    c.setStrokeColor(colors.HexColor("#9aa5b1"))
    c.setFillColor(NAVY)
    c.setFont("Helvetica", 10)

    # --- Class Teacher line (left) ---
    teacher_line_x1 = margin + 10 * mm
    teacher_line_x2 = margin + 60 * mm
    c.line(teacher_line_x1, cursor, teacher_line_x2, cursor)
    c.drawString(margin + 18 * mm, cursor - 5 * mm, "Class Teacher")

    # --- Principal line (right) ---
    principal_line_x1 = width - margin - 60 * mm
    principal_line_x2 = width - margin - 10 * mm
    c.line(principal_line_x1, cursor, principal_line_x2, cursor)
    c.drawString(width - margin - 50 * mm, cursor - 5 * mm, "Principal")

    # --- Principal signature (image-based for a more realistic look) ---
    # Place a file named `principal_signature.png` inside the project folder
    # (same folder as this app.py). If not present, fall back to the vector signature.
    sig_x = principal_line_x1 + 4 * mm
    sig_y = cursor + 3 * mm  # baseline-ish reference
    sig_img_path = os.path.join(PROJECT_DIR, "principal_signature.png")
    sig_w = 48 * mm
    sig_h = 12 * mm

    if os.path.exists(sig_img_path):
        c.drawImage(
            sig_img_path,
            sig_x,
            sig_y,
            width=sig_w,
            height=sig_h,
            mask="auto",
            preserveAspectRatio=True,
        )
    else:
        draw_signature_r_sharma(c, sig_x, sig_y, scale=0.42, color=NAVY)


    # ================= FOOTER =================
    c.setFillColor(GOLD)
    c.rect(0, 0, width, 4 * mm, fill=1, stroke=0)

    c.setFont("Helvetica-Oblique", 9)
    c.setFillColor(colors.grey)
    c.drawCentredString(
        width / 2, 10 * mm,
        f"This report card is system generated by {SCHOOL_NAME} \u2022 Powered by EduTrack",
    )

    c.save()


def ensure_admin_exists():
    admin = fetch_one("SELECT id FROM users WHERE role='admin' LIMIT 1")
    return bool(admin)


def create_initial_admin(username: str, password: str):
    if not username or not password:
        return
    pw_hash = hash_password(password)
    exec_query(
        "INSERT INTO users(role, username, password_hash) VALUES('admin', %s, %s)",
        (username, pw_hash),
    )


# -----------------------------
# Common queries
# -----------------------------

def get_terms():
    return fetch_all("SELECT * FROM terms ORDER BY academic_year DESC, term_name")


def get_students():
    return fetch_all("SELECT * FROM students ORDER BY roll_no")


def get_student_by_id(student_id: int):
    return fetch_one("SELECT * FROM students WHERE student_id=%s", (student_id,))


def get_student_marks(student_id: int, term_id: int | None = None):
    if term_id is None:
        q = """
        SELECT m.*, s.name AS subject_name, t.term_name, t.academic_year
        FROM marks m
        JOIN subjects s ON s.subject_id=m.subject_id
        JOIN terms t ON t.term_id=m.term_id
        WHERE m.student_id=%s
        ORDER BY t.academic_year DESC, t.term_name, s.name
        """
        return fetch_all(q, (student_id,))

    q = """
    SELECT m.*, s.name AS subject_name
    FROM marks m
    JOIN subjects s ON s.subject_id=m.subject_id
    WHERE m.student_id=%s AND m.term_id=%s
    ORDER BY s.name
    """
    return fetch_all(q, (student_id, term_id))


def get_student_report(student_id: int, term_id: int):
    return fetch_one(
        """
        SELECT * FROM report_cards
        WHERE student_id=%s AND term_id=%s
        LIMIT 1
        """,
        (student_id, term_id),
    )


def get_subjects():
    return fetch_all("SELECT * FROM subjects ORDER BY name")


# -----------------------------
# Admin / Teacher operations
# -----------------------------

def create_student(roll_no, first_name, last_name, dob: dt.date):
    return exec_query(
        "INSERT INTO students(roll_no, first_name, last_name, date_of_birth) VALUES(%s,%s,%s,%s)",
        (roll_no, first_name, last_name, dob),
    )


def create_student_user_account(student_id: int, roll_no: str, first_name: str, dob: dt.date):
    exec_query(
        "INSERT INTO users(role, username, password_hash, student_id) VALUES('student', %s, NULL, %s)",
        (roll_no, student_id),
    )


def upsert_mark(
    student_id: int,
    subject_id: int,
    term_id: int,
    marks_obtained: float,
    max_marks: float,
    teacher_remark: str | None,
    updated_by_user: int,
):
    exec_query(
        """
        INSERT INTO marks(student_id, subject_id, term_id, marks_obtained, max_marks, teacher_remark, updated_by_user)
        VALUES(%s,%s,%s,%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE
          marks_obtained=VALUES(marks_obtained),
          max_marks=VALUES(max_marks),
          teacher_remark=VALUES(teacher_remark),
          updated_by_user=VALUES(updated_by_user),
          updated_at=CURRENT_TIMESTAMP
        """,
        (student_id, subject_id, term_id, marks_obtained, max_marks, teacher_remark, updated_by_user),
    )


def generate_and_store_report_card(student_id: int, term_id: int, generated_by_user: int):
    student = get_student_by_id(student_id)
    if not student:
        raise ValueError("Student not found")

    term = fetch_one("SELECT * FROM terms WHERE term_id=%s LIMIT 1", (term_id,))
    if not term:
        raise ValueError("Term not found")

    details, total_obtained, total_max, percentage = compute_term_totals(student_id, term_id)
    if not details:
        raise ValueError("No marks found for this student/term. Add marks first.")

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_name = f"report_student_{student_id}_term_{term_id}_{stamp}.pdf"
    out_path = os.path.join(GENERATED_DIR, out_name)

    generate_pdf_report(student, term, details, total_obtained, total_max, percentage, out_path)

    exec_query(
        """
        INSERT INTO report_cards(student_id, term_id, generated_by_user, pdf_path, total_obtained, total_max, percentage)
        VALUES(%s,%s,%s,%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE
          generated_by_user=VALUES(generated_by_user),
          pdf_path=VALUES(pdf_path),
          total_obtained=VALUES(total_obtained),
          total_max=VALUES(total_max),
          percentage=VALUES(percentage),
          generated_at=CURRENT_TIMESTAMP
        """,
        (student_id, term_id, generated_by_user, out_path, float(total_obtained), float(total_max), float(percentage)),
    )


# -----------------------------
# Streamlit UI
# -----------------------------

st.set_page_config(
    page_title=f"{SCHOOL_NAME} — Report Card Generator",
    layout="wide",
    menu_items={},  # removes "Report a bug" / "About" entries from the menu
)
ensure_streamlit_session()

st.markdown(
    """
    <style>
      .header-banner {
          background: linear-gradient(90deg, #0d1b2a 0%, #2d6cdf 100%);
          padding: 18px 26px;
          border-radius: 12px;
          margin-bottom: 14px;
      }
      .brand {
          font-size: 30px;
          font-weight: 900;
          letter-spacing: 0.3px;
          color: #ffffff !important;
          margin: 0;
      }
      .subbrand {
          color: #cfe0ff !important;
          font-size: 14px;
          margin-top: 2px;
      }

      /* ---- Hide Streamlit's built-in "Deploy" button and the
             top-right "⋮" menu (Rerun / Auto rerun / Clear cache /
             Print / Record screen / "Made with Streamlit"). These
             are rendered by Streamlit's own frontend, not by this
             script, so the only supported way to change them is to
             hide them outright via their stable test-id selectors. ---- */
      [data-testid="stToolbar"] {
          visibility: hidden;
          height: 0;
      }
      [data-testid="stDecoration"] {
          visibility: hidden;
          height: 0;
      }
      #MainMenu {
          visibility: hidden;
      }
      header [data-testid="stHeader"] {
          background: transparent;
      }
    </style>
    <div class="header-banner">
      <p class="brand">🎓 EduTrack</p>
      <p class="subbrand">Automatic Report Card Generator · Role-based access</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.title("Session")
    if st.session_state.auth:
        user = st.session_state.auth
        st.success(f"Logged in as: {user['role'].title()}")
        if user.get("role") == "admin":
            st.write(f"Username: {user.get('username')}")
        elif user.get("role") == "teacher":
            st.write(f"Teacher ID: {user.get('teacher_id')}")
        elif user.get("role") == "student":
            st.write("Student")

        if st.button("Logout", type="secondary"):
            logout()
            st.rerun()
    else:
        st.info("Please log in.")

if not st.session_state.auth:
    role = st.radio(
        "Select role",
        ["admin", "teacher", "student"],
        format_func=lambda x: x.title(),
        horizontal=True,
    )

    if role == "admin":
        username = st.text_input("Admin username")
        password = st.text_input("Password", type="password")
        if st.button("Login as Admin"):
            user = login_user(username, "admin", password=password)
            if user:
                st.session_state.auth = user
                st.rerun()
            st.error("Invalid admin credentials")

    elif role == "teacher":
        teacher_id = st.text_input("Teacher ID")
        password = st.text_input("Password", type="password")
        if st.button("Login as Teacher"):
            user = login_user(teacher_id, "teacher", password=password)
            if user:
                st.session_state.auth = user
                st.rerun()
            st.error("Invalid teacher credentials")

    else:
        roll_no = st.text_input("Student Roll No.")
        dob = st.date_input("Date of Birth", value=dt.date(2000, 1, 1))
        if st.button("View My Report Card"):
            user = login_user(str(roll_no), "student", dob=str(dob))
            if user:
                st.session_state.auth = user
                st.rerun()
            st.error("Invalid student credentials")

    with st.expander("Setup admin account (only if you haven't created one)"):
        st.write("If your DB has no admin user yet, you can create one here.")
        if not ensure_admin_exists():
            su = st.text_input("New Admin Username")
            sp = st.text_input("New Admin Password", type="password")
            if st.button("Create Admin"):
                try:
                    create_initial_admin(su, sp)
                    st.success("Admin created. Log in to continue.")
                except Exception as e:
                    st.error(f"Failed to create admin: {e}")
        else:
            st.info("Admin already exists.")

    st.stop()

# Logged in
role = st.session_state.auth.get("role")

if role in ("admin", "teacher"):
    st.header("Dashboard")

    terms = get_terms()
    if not terms:
        st.warning("No terms found in `terms`. Insert terms in MySQL first.")

    current_term_id = None
    if terms:
        current_term_id = st.selectbox(
            "Select Term",
            options=[t["term_id"] for t in terms],
            format_func=lambda tid: next(x for x in terms if x["term_id"] == tid)["academic_year"]
            + " · "
            + next(x for x in terms if x["term_id"] == tid)["term_name"],
        )

    tabs = st.tabs(["Students & Marks", "Generate Report Cards", "Reports"])

    with tabs[0]:
        require_role("admin", "teacher")

        colA, colB = st.columns(2)

        with colA:
            st.subheader("Students")
            selected_student_id = None

            if role == "admin":
                with st.expander("Add new student"):
                    roll_no = st.text_input("Roll No")
                    first_name = st.text_input("First Name")
                    last_name = st.text_input("Last Name")
                    dob = st.date_input("Date of Birth", value=dt.date(2000, 1, 1))
                    if st.button("Add Student"):
                        try:
                            student_id = create_student(roll_no, first_name, last_name, dob)
                            create_student_user_account(student_id, roll_no, first_name, dob)
                            st.success("Student added.")
                        except Exception as e:
                            st.error(f"Failed: {e}")

            students = get_students()
            if not students:
                st.info("No students found.")
            else:
                selected_student_id = st.selectbox(
                    "Select Student",
                    options=[s["student_id"] for s in students],
                    format_func=lambda sid: next(s for s in students if s["student_id"] == sid)["roll_no"]
                    + " — "
                    + next(s for s in students if s["student_id"] == sid)["first_name"]
                    + " "
                    + next(s for s in students if s["student_id"] == sid)["last_name"],
                )

        with colB:
            st.subheader("Enter / Update Marks")
            if current_term_id is None or selected_student_id is None:
                st.warning("Select a term and student first.")
            else:
                subjects = get_subjects()
                if not subjects:
                    st.warning("No subjects found in `subjects`. Insert subjects first.")
                else:
                    for subj in subjects:
                        sid = subj["subject_id"]
                        m = fetch_one(
                            "SELECT marks_obtained, max_marks, teacher_remark FROM marks WHERE student_id=%s AND subject_id=%s AND term_id=%s LIMIT 1",
                            (selected_student_id, sid, current_term_id),
                        )
                        marks_obtained = st.number_input(
                            f"Marks obtained — {subj['name']}",
                            min_value=0.0,
                            value=float(m["marks_obtained"]) if m else 0.0,
                            step=0.5,
                            format="%.2f",
                        )
                        max_marks = st.number_input(
                            f"Max marks — {subj['name']}",
                            min_value=1.0,
                            value=float(m["max_marks"]) if m else 100.0,
                            step=1.0,
                            format="%.2f",
                            key=f"max_{sid}",
                        )
                        remark = st.text_input(
                            f"Remark (optional) — {subj['name']}",
                            value=m.get("teacher_remark") if m else "",
                            key=f"rem_{sid}",
                        )

                        upsert_mark(
                            student_id=selected_student_id,
                            subject_id=sid,
                            term_id=current_term_id,
                            marks_obtained=float(marks_obtained),
                            max_marks=float(max_marks),
                            teacher_remark=(remark.strip() if remark else None),
                            updated_by_user=st.session_state.auth["id"],
                        )

                    st.success("Marks saved/updated.")

    with tabs[1]:
        require_role("admin", "teacher")
        st.subheader("Generate Report Card PDF")

        if current_term_id is None:
            st.warning("Select a term first.")
        else:
            students = get_students()
            if not students:
                st.info("No students found.")
            else:
                student_id = st.selectbox(
                    "Select Student",
                    options=[s["student_id"] for s in students],
                    format_func=lambda sid: next(s for s in students if s["student_id"] == sid)["roll_no"],
                )
                if st.button("Generate PDF"):
                    try:
                        generate_and_store_report_card(student_id, current_term_id, st.session_state.auth["id"])
                        st.success("Report card generated and stored.")
                    except Exception as e:
                        st.error(str(e))

    with tabs[2]:
        require_role("admin", "teacher")
        st.subheader("Existing Report Cards")

        if current_term_id is None:
            st.warning("Select a term first.")
        else:
            students = get_students()
            if not students:
                st.info("No students found.")
            else:
                for s in students:
                    rc = get_student_report(s["student_id"], current_term_id)
                    if not rc:
                        continue
                    with st.expander(f"{s['roll_no']} — {s['first_name']} {s['last_name']}"):
                        st.write(f"Generated at: {rc['generated_at']}")
                        pdf_path = rc["pdf_path"]
                        if os.path.exists(pdf_path):
                            with open(pdf_path, "rb") as f:
                                st.download_button(
                                    label="Download PDF",
                                    data=f,
                                    file_name=os.path.basename(pdf_path),
                                    mime="application/pdf",
                                )
                        else:
                            st.error("PDF file not found on server disk.")

else:  # student
    st.header("Student Dashboard")

    student_id = st.session_state.auth["student_id"]
    student = get_student_by_id(student_id)
    if not student:
        st.error("Student profile not found.")
        st.stop()

    st.subheader(f"Welcome, {student['first_name']} {student['last_name']}")
    st.write(f"Roll No: {student['roll_no']}")

    terms = get_terms()
    if not terms:
        st.warning("No terms found. Ask teacher/admin to add terms and marks.")
    else:
        selected_term = st.selectbox(
            "Select Term",
            options=[t["term_id"] for t in terms],
            format_func=lambda tid: next(x for x in terms if x["term_id"] == tid)["academic_year"]
            + " · "
            + next(x for x in terms if x["term_id"] == tid)["term_name"],
        )

        marks = get_student_marks(student_id, selected_term)

        # ---- "Your Marks" (left) + marks-by-subject chart (right) ----
        marks_col, chart_col = st.columns([1, 1])

        with marks_col:
            st.subheader("Your Marks")
            if not marks:
                st.info("No marks available yet for this term.")
            else:
                for m in marks:
                    st.write(f"{m['subject_name']}: {float(m['marks_obtained']):.2f} / {float(m['max_marks']):.2f}")

        with chart_col:
            st.subheader("Marks by Subject")
            if not marks:
                st.info("Chart will appear once marks are added.")
            else:
                import plotly.graph_objects as go

                subjects = [m["subject_name"] for m in marks]
                obtained = [float(m["marks_obtained"]) for m in marks]
                max_marks = [float(m["max_marks"]) for m in marks]

                fig = go.Figure(
                    data=[
                        go.Bar(
                            name="Marks Obtained",
                            x=subjects,
                            y=obtained,
                            marker_color="#2d6cdf",
                            text=[f"{v:g}" for v in obtained],
                            textposition="outside",
                        ),
                        go.Bar(
                            name="Max Marks",
                            x=subjects,
                            y=max_marks,
                            marker_color="#d4a017",
                            text=[f"{v:g}" for v in max_marks],
                            textposition="outside",
                        ),
                    ]
                )
                fig.update_layout(
                    barmode="group",  # side-by-side bars, not stacked
                    yaxis_title="Marks",
                    xaxis_title=None,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    margin=dict(l=10, r=10, t=40, b=10),
                    height=380,
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                )
                fig.update_yaxes(rangemode="tozero")

                st.plotly_chart(fig, use_container_width=True)

        st.subheader("Your Report Card")
        rc = get_student_report(student_id, selected_term)
        if not rc:
            st.info("Report card not generated yet for this term.")
        else:
            st.write(f"Generated at: {rc['generated_at']}")
            pdf_path = rc["pdf_path"]
            if os.path.exists(pdf_path):
                with open(pdf_path, "rb") as f:
                    st.download_button(
                        label="Download PDF",
                        data=f,
                        file_name=os.path.basename(pdf_path),
                        mime="application/pdf",
                    )
            else:
                st.error("Report card PDF file not found on server disk.")