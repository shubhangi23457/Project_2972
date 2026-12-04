"""
Student Record Management System (Streamlit edition)
----------------------------------------------------
A single-file CRUD dashboard built with Streamlit and Python's built-in sqlite3.
Uses no desktop GUI libraries, so it runs on Streamlit Cloud.

Run locally with:  streamlit run app.py
"""

import csv
import io
import os
import re
import sqlite3
from collections import Counter

import streamlit as st

# ----------------------------------------------------------------------------
# PAGE CONFIG (must be the first Streamlit command)
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="Student Record Management System",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------------------------------------------------------
# DATABASE SECTION
# ----------------------------------------------------------------------------

# Store the database in the same folder as this script.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "student_records.db")

COLUMNS = ["Student ID", "Full Name", "Roll Number", "Email", "Phone", "Course / Department", "Semester"]
SELECT_SQL = (
    "SELECT student_id, full_name, roll_number, email, phone, course, semester FROM students"
)


def get_connection():
    """Open a new connection. A fresh one per call is safe with Streamlit's threads."""
    return sqlite3.connect(DB_PATH, timeout=10)


def init_db():
    """Create the database file and students table automatically if missing."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    student_id  INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name   TEXT NOT NULL,
                    roll_number TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    email       TEXT NOT NULL,
                    phone       TEXT,
                    course      TEXT NOT NULL,
                    semester    TEXT NOT NULL
                )
                """
            )
    finally:
        conn.close()


def db_add_student(name, roll, email, phone, course, semester):
    """CREATE: insert a new student (parameterized query). Returns new ID."""
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO students (full_name, roll_number, email, phone, course, semester) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (name, roll, email, phone, course, semester),
            )
            return cur.lastrowid
    finally:
        conn.close()


def db_get_all_students():
    """READ: all students ordered by ID."""
    conn = get_connection()
    try:
        return conn.execute(SELECT_SQL + " ORDER BY student_id").fetchall()
    finally:
        conn.close()


def db_get_student(student_id):
    """READ: a single student by ID (or None)."""
    conn = get_connection()
    try:
        return conn.execute(SELECT_SQL + " WHERE student_id = ?", (student_id,)).fetchone()
    finally:
        conn.close()


def db_search_students(term):
    """READ: search by name (partial), roll number (partial) or student ID (exact)."""
    like = f"%{term}%"
    conn = get_connection()
    try:
        return conn.execute(
            SELECT_SQL + " WHERE full_name LIKE ? OR roll_number LIKE ? "
            "OR CAST(student_id AS TEXT) = ? ORDER BY student_id",
            (like, like, term),
        ).fetchall()
    finally:
        conn.close()


def db_update_student(student_id, name, roll, email, phone, course, semester):
    """UPDATE: modify an existing student. Returns rows changed."""
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "UPDATE students SET full_name = ?, roll_number = ?, email = ?, "
                "phone = ?, course = ?, semester = ? WHERE student_id = ?",
                (name, roll, email, phone, course, semester, student_id),
            )
            return cur.rowcount
    finally:
        conn.close()


def db_delete_student(student_id):
    """DELETE: remove a student. Returns rows deleted."""
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
            return cur.rowcount
    finally:
        conn.close()


def db_roll_exists(roll, exclude_id=None):
    """True if the roll number is already used by another student (case-insensitive)."""
    conn = get_connection()
    try:
        if exclude_id is None:
            cur = conn.execute(
                "SELECT 1 FROM students WHERE roll_number = ? COLLATE NOCASE", (roll,)
            )
        else:
            cur = conn.execute(
                "SELECT 1 FROM students WHERE roll_number = ? COLLATE NOCASE "
                "AND student_id != ?",
                (roll, exclude_id),
            )
        return cur.fetchone() is not None
    finally:
        conn.close()


# ----------------------------------------------------------------------------
# VALIDATION SECTION
# ----------------------------------------------------------------------------

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s-]{6,17}$")
SEMESTERS = [str(i) for i in range(1, 13)]


def validate_student(name, roll, email, phone, course, semester):
    """Return an error message if the input is invalid, otherwise None."""
    if not name:
        return "Full Name is required."
    if not roll:
        return "Roll Number is required."
    if not email:
        return "Email Address is required."
    if not EMAIL_PATTERN.match(email):
        return "Please enter a valid email address (e.g. name@example.com)."
    if phone and not PHONE_PATTERN.match(phone):
        return "Phone Number is invalid. Use 7-15 digits (optional leading +)."
    if not course:
        return "Course / Department is required."
    if not semester:
        return "Semester is required."
    return None


# ----------------------------------------------------------------------------
# UI HELPERS
# ----------------------------------------------------------------------------

def inject_css():
    """Small style tweaks for a cleaner dashboard look."""
    st.markdown(
        """
        <style>
        .block-container {padding-top: 2rem; padding-bottom: 2rem;}
        div[data-testid="stMetric"] {
            background: rgba(59, 91, 219, 0.08);
            border: 1px solid rgba(59, 91, 219, 0.25);
            border-radius: 12px;
            padding: 14px 18px;
        }
        .app-title {font-size: 1.9rem; font-weight: 700; margin-bottom: 0;}
        .app-sub {color: #868e96; margin-top: 0; margin-bottom: 1rem;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title, subtitle):
    st.markdown(f'<p class="app-title">{title}</p>', unsafe_allow_html=True)
    st.markdown(f'<p class="app-sub">{subtitle}</p>', unsafe_allow_html=True)


def flash(kind, message):
    """Store a message that survives st.rerun() so it shows after the refresh."""
    st.session_state["flash"] = (kind, message)


def show_flash():
    """Display and clear any stored success/error message."""
    item = st.session_state.pop("flash", None)
    if item:
        kind, message = item
        {"success": st.success, "error": st.error, "warning": st.warning}.get(kind, st.info)(message)


def changed():
    """Bump a counter after any data change.
    It is part of every widget key, so forms/selectors reset (cleared fields)
    and tables reload automatically."""
    st.session_state["ver"] = st.session_state.get("ver", 0) + 1


def rows_to_dicts(rows):
    return [dict(zip(COLUMNS, [("" if v is None else v) for v in row])) for row in rows]


def show_table(rows):
    """Show records in a full-width dataframe (works across Streamlit versions)."""
    data = rows_to_dicts(rows)
    try:
        st.dataframe(data, hide_index=True, width="stretch")
    except Exception:
        st.dataframe(data, hide_index=True, use_container_width=True)


def rows_to_csv(rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return buffer.getvalue()


def student_label(row):
    return f"{row[0]} - {row[1]} ({row[2]})"


# ----------------------------------------------------------------------------
# PAGES
# ----------------------------------------------------------------------------

def page_dashboard():
    page_header("📊 Dashboard", "Overview of your student records")
    rows = db_get_all_students()

    total = len(rows)
    courses = {r[5].strip().lower() for r in rows}
    sem_counts = Counter(r[6] for r in rows)
    top_sem = max(sem_counts, key=sem_counts.get) if sem_counts else "-"

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Students", total)
    c2.metric("Courses / Departments", len(courses))
    c3.metric("Most Populated Semester", top_sem)

    st.write("")
    left, right = st.columns(2)
    with left:
        st.subheader("Students per Semester")
        if sem_counts:
            ordered = {f"Sem {k}": sem_counts[k] for k in sorted(sem_counts, key=int)}
            st.bar_chart(ordered)
        else:
            st.info("No data yet. Add a student to see statistics.")
    with right:
        st.subheader("Recently Added")
        if rows:
            show_table(list(reversed(rows))[:5])
        else:
            st.info("No students yet.")


def page_add():
    page_header("➕ Add Student", "Create a new student record. Fields marked * are required.")
    ver = st.session_state.get("ver", 0)

    with st.form(f"add_form_{ver}"):
        col1, col2 = st.columns(2)
        name = col1.text_input("Full Name *", key=f"add_name_{ver}")
        roll = col2.text_input("Roll Number *", key=f"add_roll_{ver}")
        email = col1.text_input("Email Address *", key=f"add_email_{ver}")
        phone = col2.text_input("Phone Number", key=f"add_phone_{ver}")
        course = col1.text_input("Course / Department *", key=f"add_course_{ver}")
        semester = col2.selectbox("Semester *", SEMESTERS, key=f"add_sem_{ver}")
        submitted = st.form_submit_button("Add Student", type="primary")

    if submitted:
        name, roll, email = name.strip(), roll.strip(), email.strip()
        phone, course = phone.strip(), course.strip()

        error = validate_student(name, roll, email, phone, course, semester)
        if error:
            st.error(error)
            return
        try:
            if db_roll_exists(roll):
                st.error(f"Roll number '{roll}' already exists.")
                return
            new_id = db_add_student(name, roll, email, phone, course, semester)
        except sqlite3.IntegrityError:
            st.error(f"Roll number '{roll}' already exists.")
            return
        except sqlite3.Error as err:
            st.error(f"Database error: could not add student. {err}")
            return

        flash("success", f"Student '{name}' added successfully (ID: {new_id}).")
        changed()          # clears the form and refreshes data
        st.rerun()


def page_view():
    page_header("📋 View Students", "Browse and search all student records")
    ver = st.session_state.get("ver", 0)

    term = st.text_input(
        "🔍 Search by name, roll number or student ID",
        placeholder="e.g. Asha, R001 or 3",
        key=f"search_{ver}",
    ).strip()

    try:
        rows = db_search_students(term) if term else db_get_all_students()
    except sqlite3.Error as err:
        st.error(f"Database error: {err}")
        return

    st.caption(f"{len(rows)} record(s) found" + (f" for '{term}'" if term else ""))
    if rows:
        show_table(rows)
        st.download_button(
            "⬇️ Download as CSV",
            data=rows_to_csv(rows),
            file_name="students.csv",
            mime="text/csv",
        )
    else:
        st.info("No matching students found." if term else "No students yet. Use 'Add Student' first.")


def page_update():
    page_header("✏️ Update Student", "Select a student, edit the details and save")
    ver = st.session_state.get("ver", 0)

    rows = db_get_all_students()
    if not rows:
        st.info("No students available to update.")
        return

    labels = {r[0]: student_label(r) for r in rows}
    sid = st.selectbox(
        "Select a student (type to search)",
        list(labels.keys()),
        format_func=lambda i: labels[i],
        key=f"upd_select_{ver}",
    )
    record = db_get_student(sid)
    if record is None:
        st.error("That student no longer exists.")
        return

    _, r_name, r_roll, r_email, r_phone, r_course, r_sem = record
    sem_options = SEMESTERS if r_sem in SEMESTERS else SEMESTERS + [r_sem]

    # Keys include the student ID so the form pre-fills again when selection changes.
    with st.form(f"update_form_{sid}_{ver}"):
        st.caption(f"Student ID: {sid} (cannot be changed)")
        col1, col2 = st.columns(2)
        name = col1.text_input("Full Name *", value=r_name, key=f"upd_name_{sid}_{ver}")
        roll = col2.text_input("Roll Number *", value=r_roll, key=f"upd_roll_{sid}_{ver}")
        email = col1.text_input("Email Address *", value=r_email, key=f"upd_email_{sid}_{ver}")
        phone = col2.text_input("Phone Number", value=r_phone or "", key=f"upd_phone_{sid}_{ver}")
        course = col1.text_input("Course / Department *", value=r_course, key=f"upd_course_{sid}_{ver}")
        semester = col2.selectbox(
            "Semester *", sem_options, index=sem_options.index(r_sem), key=f"upd_sem_{sid}_{ver}"
        )
        submitted = st.form_submit_button("Update Student", type="primary")

    if submitted:
        name, roll, email = name.strip(), roll.strip(), email.strip()
        phone, course = phone.strip(), course.strip()

        error = validate_student(name, roll, email, phone, course, semester)
        if error:
            st.error(error)
            return
        try:
            if db_roll_exists(roll, exclude_id=sid):
                st.error(f"Roll number '{roll}' is already used by another student.")
                return
            count = db_update_student(sid, name, roll, email, phone, course, semester)
        except sqlite3.IntegrityError:
            st.error(f"Roll number '{roll}' is already used by another student.")
            return
        except sqlite3.Error as err:
            st.error(f"Database error: could not update student. {err}")
            return

        if count:
            flash("success", f"Student ID {sid} updated successfully.")
        else:
            flash("error", "The selected student no longer exists.")
        changed()
        st.rerun()


def page_delete():
    page_header("🗑️ Delete Student", "Permanently remove a student record")
    ver = st.session_state.get("ver", 0)

    rows = db_get_all_students()
    if not rows:
        st.info("No students available to delete.")
        return

    labels = {r[0]: student_label(r) for r in rows}
    sid = st.selectbox(
        "Select a student (type to search)",
        list(labels.keys()),
        format_func=lambda i: labels[i],
        key=f"del_select_{ver}",
    )
    record = db_get_student(sid)
    if record is None:
        st.error("That student no longer exists.")
        return

    show_table([record])
    st.warning(f"You are about to delete **{record[1]}** (Roll No: {record[2]}). This cannot be undone.")

    # Confirmation step: the delete button stays disabled until the box is ticked.
    confirm = st.checkbox("Yes, I am sure I want to delete this student", key=f"del_confirm_{sid}_{ver}")
    if st.button("Delete Student", type="primary", disabled=not confirm, key=f"del_btn_{sid}_{ver}"):
        try:
            count = db_delete_student(sid)
        except sqlite3.Error as err:
            st.error(f"Database error: could not delete student. {err}")
            return
        if count:
            flash("success", f"Student '{record[1]}' deleted successfully.")
        else:
            flash("error", "The selected student no longer exists.")
        changed()
        st.rerun()


# ----------------------------------------------------------------------------
# MAIN APP
# ----------------------------------------------------------------------------

PAGES = {
    "📊 Dashboard": page_dashboard,
    "➕ Add Student": page_add,
    "📋 View Students": page_view,
    "✏️ Update Student": page_update,
    "🗑️ Delete Student": page_delete,
}


def main():
    inject_css()

    try:
        init_db()  # create database + table automatically
    except sqlite3.Error as err:
        st.error(f"Could not initialize the database: {err}")
        st.stop()

    # Sidebar navigation
    st.sidebar.title("🎓 Student Records")
    choice = st.sidebar.radio("Navigation", list(PAGES.keys()), key="nav")
    st.sidebar.divider()
    try:
        st.sidebar.metric("Total Students", len(db_get_all_students()))
    except sqlite3.Error:
        pass
    st.sidebar.caption("Student Record Management System")

    show_flash()
    PAGES[choice]()


main()
