"""
Student Record Management System
--------------------------------
A single-file CRUD application built with Python, Tkinter and SQLite3.
Uses only the Python standard library.

Run with:  python app.py
"""

import os
import re
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

# ----------------------------------------------------------------------------
# DATABASE SECTION
# ----------------------------------------------------------------------------

# Store the database in the same folder as this script.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "student_records.db")


def get_connection():
    """Open a new connection to the SQLite database."""
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create the students table automatically if it does not exist."""
    with get_connection() as conn:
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
    # 'with' commits but does not close the connection; close explicitly
    # is handled by garbage collection, but we keep helpers below explicit.


def db_add_student(name, roll, email, phone, course, semester):
    """CREATE: insert a new student. Returns the new student_id."""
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
    """READ: return all students ordered by ID."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT student_id, full_name, roll_number, email, phone, course, semester "
            "FROM students ORDER BY student_id"
        )
        return cur.fetchall()
    finally:
        conn.close()


def db_search_students(term):
    """READ: search by name (partial), roll number (partial) or student ID (exact)."""
    like = f"%{term}%"
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT student_id, full_name, roll_number, email, phone, course, semester "
            "FROM students "
            "WHERE full_name LIKE ? OR roll_number LIKE ? OR CAST(student_id AS TEXT) = ? "
            "ORDER BY student_id",
            (like, like, term),
        )
        return cur.fetchall()
    finally:
        conn.close()


def db_update_student(student_id, name, roll, email, phone, course, semester):
    """UPDATE: modify an existing student. Returns number of rows changed."""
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
    """DELETE: remove a student. Returns number of rows deleted."""
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
            return cur.rowcount
    finally:
        conn.close()


def db_roll_exists(roll, exclude_id=None):
    """Return True if the roll number is already used by another student."""
    conn = get_connection()
    try:
        if exclude_id is None:
            cur = conn.execute("SELECT 1 FROM students WHERE roll_number = ? COLLATE NOCASE", (roll,))
        else:
            cur = conn.execute(
                "SELECT 1 FROM students WHERE roll_number = ? COLLATE NOCASE AND student_id != ?",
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


def validate_student(name, roll, email, phone, course, semester):
    """Return an error message string if input is invalid, otherwise None."""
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
# GUI SECTION
# ----------------------------------------------------------------------------

class StudentApp(tk.Tk):
    """Main application window."""

    # Color palette
    BG = "#f4f6fb"
    PRIMARY = "#3b5bdb"
    PRIMARY_DARK = "#2f4ac0"
    SUCCESS = "#2f9e44"
    WARNING = "#f08c00"
    DANGER = "#e03131"
    GREY = "#868e96"

    def __init__(self):
        super().__init__()
        self.title("Student Record Management System")
        self.geometry("1050x680")
        self.minsize(900, 560)
        self.configure(bg=self.BG)

        self.selected_id = None  # ID of the student currently selected for edit/delete

        self._setup_styles()
        self._build_variables()
        self._build_ui()
        self.refresh_table()

    # ---------------------------------------------------------------- styles
    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")  # clean, consistent look on Windows

        style.configure("TFrame", background=self.BG)
        style.configure("TLabel", background=self.BG, font=("Segoe UI", 10))
        style.configure("TLabelframe", background=self.BG, bordercolor="#d0d7e5")
        style.configure("TLabelframe.Label", background=self.BG,
                        foreground=self.PRIMARY, font=("Segoe UI", 11, "bold"))
        style.configure("Header.TLabel", background=self.PRIMARY, foreground="white",
                        font=("Segoe UI", 18, "bold"), padding=(20, 12))
        style.configure("Sub.TLabel", background=self.PRIMARY, foreground="#dbe4ff",
                        font=("Segoe UI", 10), padding=(20, 0, 20, 12))
        style.configure("Status.TLabel", background="#e9ecef", foreground="#495057",
                        font=("Segoe UI", 9), padding=(10, 4))
        style.configure("TEntry", padding=4)
        style.configure("TCombobox", padding=4)

        # Colored buttons
        for name, color, hover in (
            ("Primary", self.PRIMARY, self.PRIMARY_DARK),
            ("Success", self.SUCCESS, "#268038"),
            ("Warning", self.WARNING, "#d17a00"),
            ("Danger", self.DANGER, "#c22727"),
            ("Grey", self.GREY, "#6c757d"),
        ):
            style.configure(f"{name}.TButton", background=color, foreground="white",
                            font=("Segoe UI", 10, "bold"), padding=(12, 7), borderwidth=0)
            style.map(f"{name}.TButton", background=[("active", hover)])

        # Table
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=28,
                        background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#dbe4ff", foreground="#1c2b6b", padding=6)
        style.map("Treeview", background=[("selected", self.PRIMARY)],
                  foreground=[("selected", "white")])

    # ------------------------------------------------------------- variables
    def _build_variables(self):
        self.var_name = tk.StringVar()
        self.var_roll = tk.StringVar()
        self.var_email = tk.StringVar()
        self.var_phone = tk.StringVar()
        self.var_course = tk.StringVar()
        self.var_semester = tk.StringVar()
        self.var_search = tk.StringVar()
        self.var_status = tk.StringVar(value="Ready")

    # ------------------------------------------------------------------- UI
    def _build_ui(self):
        # Make the whole window resizable: only the table row expands.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # ---- Header
        header = tk.Frame(self, bg=self.PRIMARY)
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text="Student Record Management System",
                  style="Header.TLabel").pack(anchor="w")
        ttk.Label(header, text="Add, view, update, delete and search student records",
                  style="Sub.TLabel").pack(anchor="w")

        # ---- Section 1: Student details form
        form = ttk.LabelFrame(self, text="  Student Details  ", padding=12)
        form.grid(row=1, column=0, sticky="ew", padx=15, pady=(12, 6))
        for col in (1, 3):
            form.columnconfigure(col, weight=1)

        def add_field(row, col, label, widget):
            ttk.Label(form, text=label).grid(row=row, column=col * 2, sticky="w",
                                             padx=(8, 6), pady=6)
            widget.grid(row=row, column=col * 2 + 1, sticky="ew", padx=(0, 12), pady=6)

        self.entry_id = ttk.Entry(form, state="readonly")
        self.entry_name = ttk.Entry(form, textvariable=self.var_name)
        self.entry_roll = ttk.Entry(form, textvariable=self.var_roll)
        self.entry_email = ttk.Entry(form, textvariable=self.var_email)
        self.entry_phone = ttk.Entry(form, textvariable=self.var_phone)
        self.entry_course = ttk.Entry(form, textvariable=self.var_course)
        self.combo_semester = ttk.Combobox(
            form, textvariable=self.var_semester, state="readonly",
            values=[str(i) for i in range(1, 13)])

        add_field(0, 0, "Student ID (auto):", self.entry_id)
        add_field(0, 1, "Full Name *", self.entry_name)
        add_field(1, 0, "Roll Number *", self.entry_roll)
        add_field(1, 1, "Email Address *", self.entry_email)
        add_field(2, 0, "Phone Number", self.entry_phone)
        add_field(2, 1, "Course / Department *", self.entry_course)
        add_field(3, 0, "Semester *", self.combo_semester)

        # ---- Section 2: Action buttons
        actions = ttk.LabelFrame(self, text="  Actions  ", padding=10)
        actions.grid(row=2, column=0, sticky="ew", padx=15, pady=6)
        for i in range(5):
            actions.columnconfigure(i, weight=1)

        ttk.Button(actions, text="➕  Add Student", style="Success.TButton",
                   command=self.add_student).grid(row=0, column=0, padx=5, sticky="ew")
        ttk.Button(actions, text="✏️  Update Student", style="Primary.TButton",
                   command=self.update_student).grid(row=0, column=1, padx=5, sticky="ew")
        ttk.Button(actions, text="🗑  Delete Student", style="Danger.TButton",
                   command=self.delete_student).grid(row=0, column=2, padx=5, sticky="ew")
        ttk.Button(actions, text="🧹  Clear Fields", style="Warning.TButton",
                   command=self.clear_form).grid(row=0, column=3, padx=5, sticky="ew")
        ttk.Button(actions, text="🔄  Refresh", style="Grey.TButton",
                   command=self.show_all).grid(row=0, column=4, padx=5, sticky="ew")

        # ---- Section 3: Search + table
        table_frame = ttk.LabelFrame(self, text="  Student Records  ", padding=10)
        table_frame.grid(row=3, column=0, sticky="nsew", padx=15, pady=(6, 6))
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(1, weight=1)

        # Search bar
        search_bar = ttk.Frame(table_frame)
        search_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        search_bar.columnconfigure(1, weight=1)
        ttk.Label(search_bar, text="Search (name / roll no. / ID):").grid(row=0, column=0, padx=(0, 8))
        search_entry = ttk.Entry(search_bar, textvariable=self.var_search)
        search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        search_entry.bind("<Return>", lambda e: self.search_students())
        search_entry.bind("<KeyRelease>", lambda e: self.search_students(silent=True))
        ttk.Button(search_bar, text="🔍 Search", style="Primary.TButton",
                   command=self.search_students).grid(row=0, column=2, padx=(0, 6))
        ttk.Button(search_bar, text="Show All", style="Grey.TButton",
                   command=self.show_all).grid(row=0, column=3)

        # Treeview with scrollbars
        columns = ("id", "name", "roll", "email", "phone", "course", "semester")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 selectmode="browse")
        headings = {
            "id": ("ID", 60, "center"),
            "name": ("Full Name", 180, "w"),
            "roll": ("Roll Number", 110, "w"),
            "email": ("Email", 210, "w"),
            "phone": ("Phone", 120, "w"),
            "course": ("Course / Department", 180, "w"),
            "semester": ("Semester", 80, "center"),
        }
        for key, (text, width, anchor) in headings.items():
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor=anchor, minwidth=50)

        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=1, column=0, sticky="nsew")
        yscroll.grid(row=1, column=1, sticky="ns")
        xscroll.grid(row=2, column=0, sticky="ew")

        # Alternate row colors
        self.tree.tag_configure("odd", background="#f1f4ff")
        self.tree.tag_configure("even", background="white")

        # Select a row -> load it into the form
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)

        # ---- Status bar
        ttk.Label(self, textvariable=self.var_status, style="Status.TLabel",
                  anchor="w").grid(row=4, column=0, sticky="ew")

    # ------------------------------------------------------------- helpers
    def get_form_data(self):
        """Read and trim all form fields."""
        return (
            self.var_name.get().strip(),
            self.var_roll.get().strip(),
            self.var_email.get().strip(),
            self.var_phone.get().strip(),
            self.var_course.get().strip(),
            self.var_semester.get().strip(),
        )

    def set_id_display(self, value):
        """Show the (read-only) Student ID."""
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, tk.END)
        self.entry_id.insert(0, "" if value is None else str(value))
        self.entry_id.configure(state="readonly")

    def clear_form(self):
        """Clear all input fields and deselect any row."""
        self.var_name.set("")
        self.var_roll.set("")
        self.var_email.set("")
        self.var_phone.set("")
        self.var_course.set("")
        self.var_semester.set("")
        self.selected_id = None
        self.set_id_display(None)
        if self.tree.selection():
            self.tree.selection_remove(self.tree.selection())
        self.entry_name.focus_set()

    def populate_table(self, rows):
        """Fill the Treeview with the given rows."""
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(rows):
            tag = "even" if index % 2 == 0 else "odd"
            self.tree.insert("", tk.END, values=row, tags=(tag,))

    def refresh_table(self):
        """Reload all records (used after every CRUD operation)."""
        try:
            rows = db_get_all_students()
        except sqlite3.Error as err:
            messagebox.showerror("Database Error", f"Could not load records:\n{err}")
            return
        self.populate_table(rows)
        self.var_status.set(f"Total students: {len(rows)}")

    def show_all(self):
        """Clear the search box and show all records."""
        self.var_search.set("")
        self.refresh_table()

    # ---------------------------------------------------------------- CRUD
    def add_student(self):
        """CREATE: validate input and insert a new student."""
        name, roll, email, phone, course, semester = self.get_form_data()

        error = validate_student(name, roll, email, phone, course, semester)
        if error:
            messagebox.showerror("Validation Error", error)
            return

        try:
            if db_roll_exists(roll):
                messagebox.showerror("Duplicate Roll Number",
                                     f"Roll number '{roll}' already exists.")
                return
            new_id = db_add_student(name, roll, email, phone, course, semester)
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate Roll Number",
                                 f"Roll number '{roll}' already exists.")
            return
        except sqlite3.Error as err:
            messagebox.showerror("Database Error", f"Could not add student:\n{err}")
            return

        messagebox.showinfo("Success", f"Student added successfully (ID: {new_id}).")
        self.clear_form()
        self.show_all()

    def update_student(self):
        """UPDATE: save changes to the selected student."""
        if self.selected_id is None:
            messagebox.showwarning("No Selection", "Please select a student from the table to update.")
            return

        name, roll, email, phone, course, semester = self.get_form_data()

        error = validate_student(name, roll, email, phone, course, semester)
        if error:
            messagebox.showerror("Validation Error", error)
            return

        try:
            if db_roll_exists(roll, exclude_id=self.selected_id):
                messagebox.showerror("Duplicate Roll Number",
                                     f"Roll number '{roll}' is already used by another student.")
                return
            changed = db_update_student(self.selected_id, name, roll, email, phone, course, semester)
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate Roll Number",
                                 f"Roll number '{roll}' is already used by another student.")
            return
        except sqlite3.Error as err:
            messagebox.showerror("Database Error", f"Could not update student:\n{err}")
            return

        if changed == 0:
            messagebox.showerror("Error", "The selected student no longer exists.")
        else:
            messagebox.showinfo("Success", "Student record updated successfully.")
        self.clear_form()
        self.show_all()

    def delete_student(self):
        """DELETE: remove the selected student after confirmation."""
        if self.selected_id is None:
            messagebox.showwarning("No Selection", "Please select a student from the table to delete.")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete this student?\n\n"
            f"ID: {self.selected_id}\nName: {self.var_name.get()}\n\n"
            f"This action cannot be undone.",
            icon="warning",
        )
        if not confirm:
            return

        try:
            deleted = db_delete_student(self.selected_id)
        except sqlite3.Error as err:
            messagebox.showerror("Database Error", f"Could not delete student:\n{err}")
            return

        if deleted:
            messagebox.showinfo("Success", "Student record deleted successfully.")
        else:
            messagebox.showerror("Error", "The selected student no longer exists.")
        self.clear_form()
        self.show_all()

    def search_students(self, silent=False):
        """READ: filter the table by name, roll number or student ID."""
        term = self.var_search.get().strip()
        if not term:
            if silent:
                self.refresh_table()
            else:
                messagebox.showinfo("Search", "Please enter a name, roll number or ID to search.")
            return
        try:
            rows = db_search_students(term)
        except sqlite3.Error as err:
            messagebox.showerror("Database Error", f"Search failed:\n{err}")
            return
        self.populate_table(rows)
        self.var_status.set(f"Search results for '{term}': {len(rows)} found")
        if not rows and not silent:
            messagebox.showinfo("Search", "No matching students found.")

    # -------------------------------------------------------------- events
    def on_row_select(self, _event=None):
        """Load the selected table row into the input fields."""
        selection = self.tree.selection()
        if not selection:
            return
        values = self.tree.item(selection[0], "values")
        self.selected_id = int(values[0])
        self.set_id_display(values[0])
        self.var_name.set(values[1])
        self.var_roll.set(values[2])
        self.var_email.set(values[3])
        self.var_phone.set(values[4] if values[4] != "None" else "")
        self.var_course.set(values[5])
        self.var_semester.set(values[6])


# ----------------------------------------------------------------------------
# ENTRY POINT
# ----------------------------------------------------------------------------

def main():
    try:
        init_db()  # create database + table automatically
    except sqlite3.Error as err:
        # Show a message box even though the main window is not created yet.
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Database Error", f"Could not initialize the database:\n{err}")
        root.destroy()
        return

    app = StudentApp()
    app.mainloop()


if __name__ == "__main__":
    main()