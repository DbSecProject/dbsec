"""TA screen: assigned courses, restricted roster, attendance, statistics, profile.

Every action calls a stored procedure. The TA only ever sees courses from
usp_TA_Courses; the database refuses any other course even if the GUI is bypassed.
"""

import datetime
import tkinter as tk
from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from GUI import theme
from GUI.RoleRequests import UserRoleRequestPanel

ALL_DEPARTMENTS = "All departments"
STATUSES = ("Present", "Absent")


def show(root, session, on_logout):
    _TAScreen(root, session, on_logout)


class _TAScreen:
    def __init__(self, root, session, on_logout):
        self.root = root
        self.session = session
        self.courses = {}  # combobox label -> course id
        self.roster = []  # rows of the selected course

        root.title("SRMS - TA")
        root.geometry("1000x620")

        outer = ttk.Frame(root)
        outer.pack(fill="both", expand=True)
        self._build_header(outer, on_logout)

        content = ttk.Frame(outer, padding=16)
        content.pack(fill="both", expand=True)

        bar = ttk.Frame(content)
        bar.pack(fill="x", pady=(0, 12))
        ttk.Label(bar, text="Course", style="Muted.TLabel").pack(side="left")
        self.course_box = ttk.Combobox(bar, state="readonly", width=42)
        self.course_box.pack(side="left", padx=(8, 0))
        self.course_box.bind("<<ComboboxSelected>>", lambda event: self.load_course())
        ttk.Label(
            bar, text="Only courses assigned to you are listed.", style="Muted.TLabel"
        ).pack(side="right")

        notebook = ttk.Notebook(content)
        notebook.pack(fill="both", expand=True)

        self._build_attendance_tab(notebook)
        self._build_students_tab(notebook)
        self._build_stats_tab(notebook)
        self._build_profile_tab(notebook)
        self._build_public_tab(notebook)
        self._build_role_request_tab(notebook)

        self.load_courses()
        self.load_profile()
        self.load_public()

    # ---------- helpers ----------

    def call(self, title, proc, *params, parent=None):
        """Run a procedure as this TA; show the SQL message and return None on error."""
        try:
            return db.call_proc(
                self.session["conn"], proc, self.session["username"], *params
            )
        except pyodbc.Error as error:
            messagebox.showerror(title, db.friendly_error(error), parent=parent or self.root)
            return None

    def course_id(self):
        return self.courses.get(self.course_box.get())

    def _build_header(self, outer, on_logout):
        header = ttk.Frame(outer, style="Header.TFrame", padding=(18, 12))
        header.pack(fill="x")

        brand = ttk.Frame(header, style="Header.TFrame")
        brand.pack(side="left")
        ttk.Label(brand, text="SRMS", style="HeaderTitle.TLabel").pack(side="left")
        ttk.Label(brand, text="TA workspace", style="HeaderMuted.TLabel").pack(
            side="left", padx=(10, 0)
        )

        ttk.Button(
            header, text="Logout", style="Header.TButton", command=on_logout
        ).pack(side="right")
        ttk.Label(
            header,
            text=(
                f"Logged in as {self.session['username']} "
                f"({self.session['role']}, clearance {self.session['clearance']})"
            ),
            style="HeaderMuted.TLabel",
        ).pack(side="right", padx=(0, 14))

    # ---------- courses ----------

    def load_courses(self):
        rows = self.call("Courses", "usp_TA_Courses")
        if rows is None:
            return

        self.courses = {f"{row[0]} - {row[1]} ({row[2]} students)": row[0] for row in rows}
        labels = list(self.courses)
        self.course_box.configure(values=labels)
        if labels:
            self.course_box.set(labels[0])
            self.load_course()
        else:
            self.course_box.set("")
            messagebox.showinfo(
                "Courses", "No courses are assigned to you yet.", parent=self.root
            )

    def load_course(self):
        self.load_roster()
        self.load_attendance()
        self.reset_stats()

    # ---------- attendance tab ----------

    def _build_attendance_tab(self, notebook):
        tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
        notebook.add(tab, text="Attendance")

        toolbar = ttk.Frame(tab, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 12))
        ttk.Button(toolbar, text="Refresh", command=self.load_attendance).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(
            toolbar, text="Mark Present", command=lambda: self.set_status(True)
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar, text="Mark Absent", command=lambda: self.set_status(False)
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Record Attendance",
            style="Primary.TButton",
            command=self.record_attendance,
        ).pack(side="right")

        self.attendance_tree = _make_tree(
            tab,
            (
                ("id", "Record", 90),
                ("student_id", "Student ID", 110),
                ("name", "Full name", 220),
                ("status", "Status", 110),
                ("date", "Date recorded", 180),
            ),
        )

    def load_attendance(self):
        course = self.course_id()
        if course is None:
            _fill(self.attendance_tree, [])
            return
        rows = self.call("Attendance", "usp_TA_Attendance_View", course)
        if rows is None:
            return
        _fill(
            self.attendance_tree,
            [
                (row[0], row[1], row[2], _status_text(row[3]), _date_text(row[4]))
                for row in rows
            ],
        )

    def set_status(self, present):
        selection = self.attendance_tree.selection()
        if not selection:
            messagebox.showinfo(
                "Attendance", "Select an attendance record first.", parent=self.root
            )
            return

        record_id = int(self.attendance_tree.item(selection[0], "values")[0])
        if self.call("Attendance", "usp_TA_Attendance_Update", record_id, present) is None:
            return
        self.load_attendance()

    def record_attendance(self):
        course = self.course_id()
        if course is None:
            messagebox.showinfo("Attendance", "Select a course first.", parent=self.root)
            return
        if not self.roster:
            messagebox.showinfo(
                "Attendance", "No students are registered in this course.", parent=self.root
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Record Attendance")
        dialog.configure(bg=theme.BG)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        body = ttk.Frame(dialog, style="Card.TFrame", padding=24)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)

        ttk.Label(body, text="Record attendance", style="DialogTitle.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        ttk.Label(body, text=self.course_box.get(), style="CardMuted.TLabel").grid(
            row=1, column=0, sticky="w", pady=(0, 14)
        )

        students = {f"{row[0]} - {row[1]}": row[0] for row in self.roster}

        ttk.Label(body, text="Student", style="CardMuted.TLabel").grid(
            row=2, column=0, sticky="w", pady=(0, 4)
        )
        student_box = ttk.Combobox(
            body, values=list(students), state="readonly", width=36
        )
        student_box.set(next(iter(students)))
        student_box.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(body, text="Status", style="CardMuted.TLabel").grid(
            row=4, column=0, sticky="w", pady=(0, 4)
        )
        status_box = ttk.Combobox(body, values=STATUSES, state="readonly")
        status_box.set(STATUSES[0])
        status_box.grid(row=5, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(body, text="Date (YYYY-MM-DD)", style="CardMuted.TLabel").grid(
            row=6, column=0, sticky="w", pady=(0, 4)
        )
        date_entry = ttk.Entry(body)
        date_entry.insert(0, datetime.date.today().isoformat())
        date_entry.grid(row=7, column=0, sticky="ew")

        def save(event=None):
            try:
                day = datetime.datetime.strptime(date_entry.get().strip(), "%Y-%m-%d")
            except ValueError:
                messagebox.showerror(
                    "Record Attendance", "Enter the date as YYYY-MM-DD.", parent=dialog
                )
                return
            # today keeps the current time, older days are recorded at 09:00
            if day.date() == datetime.date.today():
                recorded = datetime.datetime.now().replace(microsecond=0)
            else:
                recorded = day.replace(hour=9)

            result = self.call(
                "Record Attendance",
                "usp_TA_Attendance_Save",
                students[student_box.get()],
                course,
                status_box.get() == "Present",
                recorded,
                parent=dialog,
            )
            if result is None:
                return
            dialog.destroy()
            self.load_attendance()

        buttons = ttk.Frame(body, style="Card.TFrame")
        buttons.grid(row=8, column=0, sticky="e", pady=(20, 0))
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Save", style="Primary.TButton", command=save).pack(
            side="right", padx=(0, 8)
        )

        dialog.bind("<Return>", save)
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()
        student_box.focus_set()

    # ---------- students tab (restricted view) ----------

    def _build_students_tab(self, notebook):
        tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
        notebook.add(tab, text="Students")

        toolbar = ttk.Frame(tab, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 12))
        ttk.Button(toolbar, text="Refresh", command=self.load_roster).pack(side="left")
        ttk.Label(
            toolbar,
            text="Restricted view: phone, date of birth and grades are not shown to TAs.",
            style="CardMuted.TLabel",
        ).pack(side="right")

        self.roster_tree = _make_tree(
            tab,
            (
                ("student_id", "Student ID", 110),
                ("name", "Full name", 220),
                ("email", "Email", 240),
                ("department", "Department", 200),
            ),
        )

    def load_roster(self):
        course = self.course_id()
        if course is None:
            self.roster = []
            _fill(self.roster_tree, [])
            return
        rows = self.call("Students", "usp_TA_Roster", course)
        if rows is None:
            return
        self.roster = [tuple(row) for row in rows]
        _fill(self.roster_tree, self.roster)

    # ---------- statistics tab (inference control) ----------

    def _build_stats_tab(self, notebook):
        tab = ttk.Frame(notebook, style="Card.TFrame", padding=20)
        notebook.add(tab, text="Statistics")

        ttk.Label(tab, text="Course statistics", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            tab,
            text=(
                "Inference control: results are only shown for groups of at least 3 "
                "students, and only when the rest of the course is empty or also at "
                "least 3 students."
            ),
            style="CardSubtitle.TLabel",
            wraplength=820,
            justify="left",
        ).pack(anchor="w", pady=(4, 16))

        controls = ttk.Frame(tab, style="Card.TFrame")
        controls.pack(fill="x", pady=(0, 18))
        ttk.Label(controls, text="Department", style="CardMuted.TLabel").pack(side="left")
        self.department_box = ttk.Combobox(controls, state="readonly", width=30)
        self.department_box.pack(side="left", padx=(8, 12))
        ttk.Button(
            controls, text="Run", style="Primary.TButton", command=self.run_stats
        ).pack(side="left")

        tiles = ttk.Frame(tab, style="Card.TFrame")
        tiles.pack(fill="x")
        self.tile_values = {}
        for key, title in (
            ("students", "Students in group"),
            ("attendance", "Attendance rate"),
            ("age", "Average age"),
        ):
            tile = ttk.Frame(tiles, style="Tile.TFrame", padding=(18, 14))
            tile.pack(side="left", fill="x", expand=True, padx=(0, 12))
            ttk.Label(tile, text=title, style="TileLabel.TLabel").pack(anchor="w")
            value = ttk.Label(tile, text="-", style="TileValue.TLabel")
            value.pack(anchor="w", pady=(6, 0))
            self.tile_values[key] = value

        self.stats_message = ttk.Label(
            tab, text="", style="CardMuted.TLabel", wraplength=820, justify="left"
        )
        self.stats_message.pack(anchor="w", pady=(18, 0))

    def reset_stats(self):
        departments = sorted({row[3] for row in self.roster})
        self.department_box.configure(values=[ALL_DEPARTMENTS, *departments])
        self.department_box.set(ALL_DEPARTMENTS)
        for value in self.tile_values.values():
            value.configure(text="-")
        self.stats_message.configure(
            text="Pick a department and press Run.", style="CardMuted.TLabel"
        )

    def run_stats(self):
        course = self.course_id()
        if course is None:
            return
        department = self.department_box.get()
        department = None if department == ALL_DEPARTMENTS else department

        for value in self.tile_values.values():
            value.configure(text="-")

        try:
            rows = db.call_proc(
                self.session["conn"],
                "usp_Inference_CourseStats",
                self.session["username"],
                course,
                department,
            )
        except pyodbc.Error as error:
            message = db.friendly_error(error)
            if "inference control" in message.lower():
                self.stats_message.configure(text=message, style="CardDanger.TLabel")
            else:
                messagebox.showerror("Statistics", message, parent=self.root)
            return

        if not rows:
            return
        row = rows[0]
        self.tile_values["students"].configure(text=str(row[2]))
        self.tile_values["attendance"].configure(
            text="Hidden" if row[3] is None else f"{row[3]}%"
        )
        self.tile_values["age"].configure(
            text="Hidden" if row[4] is None else f"{row[4]} yrs"
        )
        note = f"Allowed: {row[1]}, group of {row[2]} students."
        if row[3] is None:
            note += " Attendance rate hidden: too few students have records."
        self.stats_message.configure(text=note, style="CardSuccess.TLabel")

    # ---------- profile tab ----------

    def _build_profile_tab(self, notebook):
        tab = ttk.Frame(notebook, style="Card.TFrame", padding=24)
        notebook.add(tab, text="My Profile")
        tab.columnconfigure(1, weight=1)

        ttk.Label(tab, text="My profile", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 16)
        )

        self.profile_labels = {}
        for index, (key, title) in enumerate(
            (
                ("student_id", "Student ID"),
                ("phone", "Phone"),
                ("dob", "Date of birth"),
                ("department", "Department"),
            ),
            start=1,
        ):
            ttk.Label(tab, text=title, style="CardMuted.TLabel").grid(
                row=index, column=0, sticky="w", pady=4, padx=(0, 24)
            )
            label = ttk.Label(tab, text="", style="Card.TLabel")
            label.grid(row=index, column=1, sticky="w", pady=4)
            self.profile_labels[key] = label

        ttk.Label(tab, text="Full name", style="CardMuted.TLabel").grid(
            row=5, column=0, sticky="w", pady=(16, 4), padx=(0, 24)
        )
        self.name_entry = ttk.Entry(tab, width=40)
        self.name_entry.grid(row=5, column=1, sticky="w", pady=(16, 4))

        ttk.Label(tab, text="Email", style="CardMuted.TLabel").grid(
            row=6, column=0, sticky="w", pady=4, padx=(0, 24)
        )
        self.email_entry = ttk.Entry(tab, width=40)
        self.email_entry.grid(row=6, column=1, sticky="w", pady=4)

        buttons = ttk.Frame(tab, style="Card.TFrame")
        buttons.grid(row=7, column=1, sticky="w", pady=(16, 0))
        ttk.Button(
            buttons, text="Save Changes", style="Primary.TButton", command=self.save_profile
        ).pack(side="left")
        ttk.Button(buttons, text="Reload", command=self.load_profile).pack(
            side="left", padx=(8, 0)
        )

    def load_profile(self):
        rows = self.call("My Profile", "usp_Profile_View")
        if not rows:
            return
        row = rows[0]  # Student_ID, Full_Name, Email, Phone, DOB, Department
        self.profile_labels["student_id"].configure(text=str(row[0]))
        self.profile_labels["phone"].configure(text=_text(row[3]))
        self.profile_labels["dob"].configure(text=_text(row[4]))
        self.profile_labels["department"].configure(text=_text(row[5]))
        for entry, value in ((self.name_entry, row[1]), (self.email_entry, row[2])):
            entry.delete(0, "end")
            entry.insert(0, _text(value))

    def save_profile(self):
        name = self.name_entry.get().strip()
        email = self.email_entry.get().strip()
        if not name or not email:
            messagebox.showerror(
                "My Profile", "Full name and email are required.", parent=self.root
            )
            return
        if "@" not in email:
            messagebox.showerror("My Profile", "Enter a valid email.", parent=self.root)
            return
        if self.call("My Profile", "usp_Profile_Edit", name, email) is None:
            return
        self.load_profile()
        self.load_roster()
        messagebox.showinfo("My Profile", "Profile saved.", parent=self.root)

    # ---------- public course info tab ----------

    def _build_public_tab(self, notebook):
        tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
        notebook.add(tab, text="Course Catalog")
        self.public_tree = _make_tree(
            tab,
            (
                ("course_id", "Course ID", 100),
                ("name", "Course name", 220),
                ("info", "Public information", 460),
            ),
        )

    def load_public(self):
        rows = self.call("Course Catalog", "usp_Course_ViewPublic")
        if rows is None:
            return
        _fill(self.public_tree, [(row[0], row[1], _text(row[2])) for row in rows])

    # ---------- role request tab ----------

    def _build_role_request_tab(self, notebook):
        notebook.add(
            UserRoleRequestPanel(notebook, self.session), text="Role Request"
        )


# ---------- module helpers ----------


def _make_tree(parent, columns):
    area = ttk.Frame(parent, style="Card.TFrame")
    area.pack(fill="both", expand=True)

    tree = ttk.Treeview(
        area,
        columns=[name for name, _, _ in columns],
        show="headings",
        selectmode="browse",
    )
    for name, title, width in columns:
        tree.heading(name, text=title, anchor="w")
        tree.column(name, width=width, anchor="w")
    tree.tag_configure("odd", background=theme.STRIPE)
    tree.tag_configure("even", background=theme.SURFACE)

    scrollbar = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    return tree


def _fill(tree, rows):
    for item in tree.get_children():
        tree.delete(item)
    for index, row in enumerate(rows):
        tree.insert(
            "",
            "end",
            tags=("odd" if index % 2 else "even",),
            values=[_text(value) for value in row],
        )


def _text(value):
    return "" if value is None else str(value)


def _status_text(value):
    return "Present" if value else "Absent"


def _date_text(value):
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return _text(value)
