"""Guest Dashboard - Person 4."""

from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from GUI.RoleRequests import UserRoleRequestPanel


def show(root, session, on_logout):
    root.title("SRMS - Guest Dashboard")
    root.geometry("1000x620")

    outer = ttk.Frame(root)
    outer.pack(fill="both", expand=True)

    header = ttk.Frame(outer, style="Header.TFrame", padding=(18, 12))
    header.pack(fill="x")

    ttk.Label(header, text="SRMS", style="HeaderTitle.TLabel").pack(side="left")
    ttk.Label(
        header,
        text="Guest Dashboard",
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

    courses_tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
    notebook.add(courses_tab, text="Public Courses")

    ttk.Label(
        courses_tab,
        text="Available Public Courses",
        style="CardTitle.TLabel",
    ).pack(anchor="w", pady=(0, 10))

    table_frame = ttk.Frame(courses_tab, style="Card.TFrame")
    table_frame.pack(fill="both", expand=True)

    courses = ttk.Treeview(
        table_frame,
        columns=("id", "name", "description"),
        show="headings",
    )
    courses.heading("id", text="Course ID")
    courses.heading("name", text="Course Name")
    courses.heading("description", text="Public Information")
    courses.column("id", width=100)
    courses.column("name", width=260)
    courses.column("description", width=480)

    scrollbar = ttk.Scrollbar(
        table_frame,
        orient="vertical",
        command=courses.yview,
    )
    courses.configure(yscrollcommand=scrollbar.set)
    courses.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def refresh_courses():
        courses.delete(*courses.get_children())
        try:
            rows = db.call_proc(
                session["conn"],
                "usp_Course_ViewPublic",
                session["username"],
            )
            for row in rows:
                courses.insert(
                    "",
                    "end",
                    values=(row[0], row[1], row[2]),
                )
        except pyodbc.Error as error:
            messagebox.showerror(
                "Public Courses",
                db.friendly_error(error),
                parent=root,
            )

    ttk.Button(
        courses_tab,
        text="Refresh Courses",
        style="Primary.TButton",
        command=refresh_courses,
    ).pack(anchor="w", pady=(12, 0))

    notebook.add(UserRoleRequestPanel(notebook, session), text="Role Request")

    refresh_courses()
