"""Instructor dashboard: course summary, grades (view and enter), attendance (view).

Every action calls a stored procedure; clearance is checked by the database.
"""

from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from GUI.RoleRequests import UserRoleRequestPanel
from GUI.TA.ta_form import _date_text, _fill, _make_tree, _status_text, _text
from GUI.Security.flow_control import protect_widget

def show(root, session, on_logout):
    root.title("SRMS - Instructor")
    root.geometry("1000x700")
    courses = {}  # combobox label -> course id

    outer = ttk.Frame(root)
    outer.pack(fill="both", expand=True)

    header = ttk.Frame(outer, style="Header.TFrame", padding=(18, 12))
    header.pack(fill="x")
    ttk.Label(header, text="SRMS", style="HeaderTitle.TLabel").pack(side="left")
    ttk.Label(header, text="Instructor dashboard", style="HeaderMuted.TLabel").pack(
        side="left", padx=(10, 0)
    )
    ttk.Button(header, text="Logout", style="Header.TButton", command=on_logout).pack(
        side="right"
    )
    ttk.Label(
        header,
        text=f"Logged in as {session['username']} (clearance {session['clearance']})",
        style="HeaderMuted.TLabel",
    ).pack(side="right", padx=(0, 14))

    content = ttk.Frame(outer, padding=16)
    content.pack(fill="both", expand=True)

    bar = ttk.Frame(content)
    bar.pack(fill="x", pady=(0, 12))
    ttk.Label(bar, text="Course", style="Muted.TLabel").pack(side="left")
    course_box = ttk.Combobox(bar, state="readonly", width=42)
    course_box.pack(side="left", padx=(8, 0))

    tiles = ttk.Frame(content)
    tiles.pack(fill="x", pady=(0, 12))
    values = {}
    for key, title in (
        ("students", "Enrolled students"),
        ("graded", "Graded"),
        ("average", "Average grade"),
        ("attendance", "Attendance rate"),
    ):
        tile = ttk.Frame(tiles, style="Tile.TFrame", padding=(18, 10))
        tile.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ttk.Label(tile, text=title, style="TileLabel.TLabel").pack(anchor="w")
        values[key] = ttk.Label(tile, text="-", style="TileValue.TLabel")
        values[key].pack(anchor="w")

    notebook = ttk.Notebook(content)
    notebook.pack(fill="both", expand=True)

    grades_tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
    notebook.add(grades_tab, text="Grades")
    entry_bar = ttk.Frame(grades_tab, style="Card.TFrame")
    entry_bar.pack(fill="x", pady=(0, 12))
    ttk.Label(entry_bar, text="Grade (0 to 100)", style="CardMuted.TLabel").pack(
        side="left"
    )
    grade_entry = ttk.Entry(entry_bar, width=10)
    grade_entry.pack(side="left", padx=8)
    grades = _make_tree(
        grades_tab,
        (
            ("id", "Student ID", 110),
            ("name", "Full name", 220),
            ("dept", "Department", 200),
            ("grade", "Grade", 90),
            ("date", "Date entered", 180),
        ),
    )

    attendance_tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
    notebook.add(attendance_tab, text="Attendance")
    attendance = _make_tree(
        attendance_tab,
        (
            ("id", "Student ID", 110),
            ("name", "Full name", 260),
            ("status", "Status", 120),
            ("date", "Date recorded", 200),
        ),
    )

    notebook.add(UserRoleRequestPanel(notebook, session), text="Role Request")

    def call(title, proc, *params):
        """Run a procedure as this instructor; None means it was refused or failed."""
        try:
            return db.call_proc(session["conn"], proc, session["username"], *params)
        except pyodbc.Error as error:
            messagebox.showerror(title, db.friendly_error(error), parent=root)
            return None

    def load(event=None):
        course = courses.get(course_box.get())
        if course is None:
            return
        _fill(grades, [])
        _fill(attendance, [])
        for label in values.values():
            label.configure(text="-")

        rows = call("Grades", "usp_Instructor_Gradebook", course)
        if rows is not None:
            _fill(
                grades,
                [(r[0], r[1], r[2], _text(r[3]), _date_text(r[4])) for r in rows],
            )
            marks = [r[3] for r in rows if r[3] is not None]
            values["students"].configure(text=str(len(rows)))
            values["graded"].configure(text=str(len(marks)))
            if marks:
                values["average"].configure(text=f"{sum(marks) / len(marks):.2f}")

        rows = call("Attendance", "usp_Attendance_View", course)
        if rows is not None:
            _fill(
                attendance,
                [(r[1], r[5], _status_text(r[3]), _date_text(r[4])) for r in rows],
            )
            if rows:
                rate = 100 * sum(bool(r[3]) for r in rows) / len(rows)
                values["attendance"].configure(text=f"{rate:.0f}%")

    def pick(event=None):
        selection = grades.selection()
        if selection:
            grade_entry.delete(0, "end")
            grade_entry.insert(0, grades.set(selection[0], "grade"))

    def save(event=None):
        selection = grades.selection()
        if not selection:
            messagebox.showinfo("Save grade", "Select a student first.", parent=root)
            return
        try:
            mark = round(float(grade_entry.get().strip()), 2)
        except ValueError:
            mark = -1
        if not 0 <= mark <= 100:
            messagebox.showerror(
                "Save grade", "Enter a number from 0 to 100.", parent=root
            )
            return
        student = int(grades.set(selection[0], "id"))
        course = courses[course_box.get()]
        if call("Save grade", "usp_Grades_Save", student, course, mark) is not None:
            grade_entry.delete(0, "end")
            load()

    ttk.Button(
        entry_bar, text="Save grade", style="Primary.TButton", command=save
    ).pack(side="left")
    ttk.Button(bar, text="Refresh", command=load).pack(side="left", padx=8)
    grades.bind("<<TreeviewSelect>>", pick)
    grade_entry.bind("<Return>", save)
    course_box.bind("<<ComboboxSelected>>", load)

    rows = call("Courses", "usp_Instructor_Courses")
    if rows:
        courses.update({f"{r[0]} - {r[1]}": r[0] for r in rows})
        course_box.configure(values=list(courses))
        course_box.set(next(iter(courses)))
        load()



    def audit_blocked_clipboard():
        try:
            db.call_proc(
                session["conn"],
                "usp_FlowControl_ClientAction",
                session["username"],
                "COPY_PASTE",
                2,
            )
        except pyodbc.Error:
            pass


    protect_widget(
        grades,
        2,
        on_block=audit_blocked_clipboard,
    )