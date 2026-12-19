"""Student Dashboard - Person 4."""

import tkinter as tk
from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from GUI.RoleRequests import UserRoleRequestPanel


def show(root, session, on_logout):
    root.title("SRMS - Student Dashboard")
    root.geometry("1000x650")

    outer = ttk.Frame(root)
    outer.pack(fill="both", expand=True)

    header = ttk.Frame(outer, style="Header.TFrame", padding=(18, 12))
    header.pack(fill="x")

    ttk.Label(header, text="SRMS", style="HeaderTitle.TLabel").pack(side="left")
    ttk.Label(
        header,
        text="Student Dashboard",
        style="HeaderMuted.TLabel",
    ).pack(side="left", padx=10)
    ttk.Button(
        header,
        text="Logout",
        style="Header.TButton",
        command=on_logout,
    ).pack(side="right")
    ttk.Label(
        header,
        text=f"Welcome, {session['username']}",
        style="HeaderMuted.TLabel",
    ).pack(side="right", padx=15)

    content = ttk.Frame(outer, padding=16)
    content.pack(fill="both", expand=True)

    notebook = ttk.Notebook(content)
    notebook.pack(fill="both", expand=True)

    profile_tab = ttk.Frame(notebook, style="Card.TFrame", padding=20)
    attendance_tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
    grades_tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)

    notebook.add(profile_tab, text="My Profile")
    notebook.add(attendance_tab, text="Attendance")
    notebook.add(grades_tab, text="Published Grades")
    notebook.add(UserRoleRequestPanel(notebook, session), text="Role Request")

    profile_labels = {}
    fields = [
        ("student_id", "Student ID"),
        ("name", "Full Name"),
        ("email", "Email"),
        ("phone", "Phone"),
        ("dob", "Date of Birth"),
        ("department", "Department"),
    ]

    for row, (key, title) in enumerate(fields):
        ttk.Label(
            profile_tab,
            text=title,
            style="CardMuted.TLabel",
        ).grid(row=row, column=0, sticky="w", padx=15, pady=10)

        value = ttk.Label(profile_tab, text="—", style="Card.TLabel")
        value.grid(row=row, column=1, sticky="w", pady=10)
        profile_labels[key] = value

    attendance = ttk.Treeview(
        attendance_tab,
        columns=("course", "status", "date"),
        show="headings",
    )
    attendance.heading("course", text="Course ID")
    attendance.heading("status", text="Attendance Status")
    attendance.heading("date", text="Date Recorded")
    attendance.column("course", width=180)
    attendance.column("status", width=200)
    attendance.column("date", width=250)
    attendance.pack(fill="both", expand=True)

    grades = ttk.Treeview(
        grades_tab,
        columns=("course", "grade", "date"),
        show="headings",
    )
    grades.heading("course", text="Course Name")
    grades.heading("grade", text="Grade")
    grades.heading("date", text="Date Entered")
    grades.column("course", width=300)
    grades.column("grade", width=150)
    grades.column("date", width=250)
    grades.pack(fill="both", expand=True)

    def call_procedure(title, procedure):
        try:
            return db.call_proc(
                session["conn"],
                procedure,
                session["username"],
            )
        except pyodbc.Error as error:
            messagebox.showerror(
                title,
                db.friendly_error(error),
                parent=root,
            )
            return None

    def refresh_profile():
        rows = call_procedure("Student Profile", "usp_Profile_View")
        if not rows:
            return

        row = rows[0]
        values = {
            "student_id": row[0],
            "name": row[1],
            "email": row[2],
            "phone": row[3],
            "dob": row[4],
            "department": row[5],
        }
        for key, value in values.items():
            profile_labels[key].configure(
                text=str(value if value is not None else "—")
            )

    def refresh_attendance():
        attendance.delete(*attendance.get_children())
        rows = call_procedure("Student Attendance", "usp_Attendance_View")
        if rows is None:
            return

        for row in rows:
            attendance.insert(
                "",
                "end",
                values=(
                    row[1],
                    "Present" if bool(row[2]) else "Absent",
                    row[3],
                ),
            )

    def refresh_grades():
        grades.delete(*grades.get_children())
        rows = call_procedure("Published Grades", "usp_Student_PublishedGrades")
        if rows is None:
            return

        for row in rows:
            grades.insert(
                "",
                "end",
                values=(row[1], row[2], row[3]),
            )

    def refresh_all():
        refresh_profile()
        refresh_attendance()
        refresh_grades()

    ttk.Button(
        content,
        text="Refresh All",
        style="Primary.TButton",
        command=refresh_all,
    ).pack(anchor="w", pady=12)

    refresh_all()
