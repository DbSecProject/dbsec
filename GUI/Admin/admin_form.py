"""Admin screen: list users, create a user, change a role."""

import tkinter as tk
from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from Core.Authentication.password_hasher import hash_password
from GUI import theme
from GUI.Admin.audit_log import AdminAuditLogTab
from GUI.RoleRequests import AdminRoleRequestsTab

ROLES = ("Admin", "Instructor", "TA", "Student", "Guest")

CLEARANCE_BY_ROLE = {
    "Admin": "3",
    "Instructor": "2",
    "TA": "1",
    "Student": "1",
    "Guest": "0",
}


def show(root, session, on_logout):
    root.title("SRMS - Admin")
    root.geometry("1000x620")

    outer = ttk.Frame(root)
    outer.pack(fill="both", expand=True)

    header = ttk.Frame(outer, style="Header.TFrame", padding=(18, 12))
    header.pack(fill="x")

    brand = ttk.Frame(header, style="Header.TFrame")
    brand.pack(side="left")
    ttk.Label(brand, text="SRMS", style="HeaderTitle.TLabel").pack(side="left")
    ttk.Label(brand, text="Admin console", style="HeaderMuted.TLabel").pack(
        side="left", padx=(10, 0)
    )

    ttk.Button(header, text="Logout", style="Header.TButton", command=on_logout).pack(
        side="right"
    )
    ttk.Label(
        header,
        text=(
            f"Logged in as {session['username']} "
            f"({session['role']}, clearance {session['clearance']})"
        ),
        style="HeaderMuted.TLabel",
    ).pack(side="right", padx=(0, 14))

    content = ttk.Frame(outer, padding=16)
    content.pack(fill="both", expand=True)

    notebook = ttk.Notebook(content)
    notebook.pack(fill="both", expand=True)

    users_tab = ttk.Frame(notebook, style="Card.TFrame", padding=14)
    notebook.add(users_tab, text="Users")

    toolbar = ttk.Frame(users_tab, style="Card.TFrame")
    toolbar.pack(fill="x", pady=(0, 12))

    tree_area = ttk.Frame(users_tab, style="Card.TFrame")
    tree_area.pack(fill="both", expand=True)

    columns = (
        ("username", "Username", 170),
        ("role", "Role", 110),
        ("clearance", "Clearance", 100),
        ("student_id", "Student ID", 120),
        ("instructor_id", "Instructor ID", 140),
    )
    tree = ttk.Treeview(
        tree_area,
        columns=[name for name, _, _ in columns],
        show="headings",
        selectmode="browse",
    )
    for name, title, width in columns:
        tree.heading(name, text=title, anchor="w")
        tree.column(name, width=width, anchor="w")
    tree.tag_configure("odd", background=theme.STRIPE)
    tree.tag_configure("even", background=theme.SURFACE)

    scrollbar = ttk.Scrollbar(tree_area, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def refresh():
        try:
            rows = db.call_proc(
                session["conn"], "usp_User_List", session["username"]
            )
        except pyodbc.Error as error:
            messagebox.showerror("Users", db.friendly_error(error), parent=root)
            return

        for item in tree.get_children():
            tree.delete(item)
        for index, row in enumerate(rows):
            tree.insert(
                "",
                "end",
                tags=("odd" if index % 2 else "even",),
                values=(
                    row[0],
                    row[1],
                    row[2],
                    _text(row[3]),
                    _text(row[4]),
                ),
            )

    ttk.Button(toolbar, text="Refresh", command=refresh).pack(
        side="left", padx=(0, 8)
    )
    ttk.Button(
        toolbar,
        text="Change Role",
        command=lambda: _change_role(root, session, tree, refresh),
    ).pack(side="left", padx=(0, 8))
    ttk.Button(
        toolbar,
        text="Create User",
        style="Primary.TButton",
        command=lambda: _create_user(root, session, refresh),
    ).pack(side="right")

    refresh()
    requests_tab = AdminRoleRequestsTab(
        notebook, session, on_users_changed=refresh
    )
    notebook.add(requests_tab, text="Role Requests")
    audit_tab = AdminAuditLogTab(notebook, session)
    notebook.add(audit_tab, text="Audit Log")


def _text(value):
    return "" if value is None else value


def _load_id_options(session, dialog, title):
    """Return display -> id maps for students and instructors."""
    try:
        student_rows = db.call_proc(
            session["conn"], "usp_User_ListStudentIDs", session["username"]
        )
        instructor_rows = db.call_proc(
            session["conn"], "usp_User_ListInstructorIDs", session["username"]
        )
    except pyodbc.Error as error:
        messagebox.showerror(title, db.friendly_error(error), parent=dialog)
        return {}, {}

    student_map = {f"{row[0]} - {row[1]}": row[0] for row in student_rows}
    instructor_map = {f"{row[0]} - {row[1]}": row[0] for row in instructor_rows}
    return student_map, instructor_map


def _display_for_id(mapping, value):
    if value is None or value == "":
        return ""
    for display, ident in mapping.items():
        if str(ident) == str(value):
            return display
    return ""


def _create_user(root, session, refresh):
    dialog = tk.Toplevel(root)
    dialog.title("Create User")
    dialog.configure(bg=theme.BG)
    dialog.transient(root)
    dialog.resizable(False, False)

    body = ttk.Frame(dialog, style="Card.TFrame", padding=24)
    body.pack(fill="both", expand=True)
    body.columnconfigure(0, weight=1)

    ttk.Label(body, text="Create user", style="DialogTitle.TLabel").grid(
        row=0, column=0, sticky="w", pady=(0, 14)
    )

    fields = {}
    row_index = 1
    for label, key, masked in (
        ("Username", "username", False),
        ("Password", "password", True),
        ("Clearance level", "clearance", False),
    ):
        ttk.Label(body, text=label, style="CardMuted.TLabel").grid(
            row=row_index, column=0, sticky="w", pady=(0, 4)
        )
        entry = ttk.Entry(body, width=34, show="*" if masked else "")
        entry.grid(row=row_index + 1, column=0, sticky="ew", pady=(0, 10))
        fields[key] = entry
        row_index += 2

    ttk.Label(body, text="Role", style="CardMuted.TLabel").grid(
        row=row_index, column=0, sticky="w", pady=(0, 4)
    )
    role_box = ttk.Combobox(body, values=ROLES, state="readonly")
    role_box.set("Student")
    role_box.grid(row=row_index + 1, column=0, sticky="ew")
    row_index += 2

    student_label = ttk.Label(body, text="Student ID", style="CardMuted.TLabel")
    student_box = ttk.Combobox(body, state="readonly")
    student_label.grid(row=row_index, column=0, sticky="w", pady=(0, 4))
    student_box.grid(row=row_index + 1, column=0, sticky="ew", pady=(0, 10))
    row_index += 2

    instructor_label = ttk.Label(body, text="Instructor ID", style="CardMuted.TLabel")
    instructor_box = ttk.Combobox(body, state="readonly")
    instructor_label.grid(row=row_index, column=0, sticky="w", pady=(0, 4))
    instructor_box.grid(row=row_index + 1, column=0, sticky="ew", pady=(0, 10))
    row_index += 2

    student_map, instructor_map = _load_id_options(session, dialog, "Create User")
    student_box["values"] = [""] + list(student_map)
    instructor_box["values"] = [""] + list(instructor_map)
    student_box.set("")
    instructor_box.set("")

    def sync_role_fields(event=None):
        role = role_box.get()
        fields["clearance"].delete(0, "end")
        fields["clearance"].insert(0, CLEARANCE_BY_ROLE.get(role, ""))

        if role in ("Student", "TA"):
            student_label.grid()
            student_box.grid()
            instructor_label.grid_remove()
            instructor_box.grid_remove()
            instructor_box.set("")
        elif role == "Instructor":
            instructor_label.grid()
            instructor_box.grid()
            student_label.grid_remove()
            student_box.grid_remove()
            student_box.set("")
        else:
            student_label.grid_remove()
            student_box.grid_remove()
            instructor_label.grid_remove()
            instructor_box.grid_remove()
            student_box.set("")
            instructor_box.set("")

    role_box.bind("<<ComboboxSelected>>", sync_role_fields)
    sync_role_fields()

    def save(event=None):
        username = fields["username"].get().strip()
        password = fields["password"].get()
        level_text = fields["clearance"].get().strip()
        role = role_box.get()

        if not username or not password or not level_text:
            messagebox.showerror(
                "Create User",
                "Username, password and clearance level are required.",
                parent=dialog,
            )
            return

        try:
            level = int(level_text)
        except ValueError:
            messagebox.showerror(
                "Create User",
                "Clearance level must be a whole number.",
                parent=dialog,
            )
            return

        if not 0 <= level <= 3:
            messagebox.showerror(
                "Create User",
                "Clearance level must be between 0 and 3.",
                parent=dialog,
            )
            return

        student_id = None
        instructor_id = None
        if role in ("Student", "TA"):
            student_id = student_map.get(student_box.get())
            if student_id is None:
                messagebox.showerror(
                    "Create User",
                    "Select an existing Student ID for this role.",
                    parent=dialog,
                )
                return
        elif role == "Instructor":
            instructor_id = instructor_map.get(instructor_box.get())
            if instructor_id is None:
                messagebox.showerror(
                    "Create User",
                    "Select an existing Instructor ID for this role.",
                    parent=dialog,
                )
                return

        try:
            db.call_proc(
                session["conn"],
                "usp_User_Create",
                session["username"],
                username,
                hash_password(password),
                role,
                level,
                student_id,
                instructor_id,
            )
        except pyodbc.Error as error:
            messagebox.showerror("Create User", db.friendly_error(error), parent=dialog)
            return

        dialog.destroy()
        refresh()

    buttons = ttk.Frame(body, style="Card.TFrame")
    buttons.grid(row=row_index, column=0, sticky="e", pady=(8, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(
        buttons, text="Save", style="Primary.TButton", command=save
    ).pack(side="right", padx=(0, 8))

    dialog.bind("<Return>", save)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.grab_set()
    fields["username"].focus_set()


def _change_role(root, session, tree, refresh):
    selection = tree.selection()
    if not selection:
        messagebox.showinfo("Change Role", "Select a user in the list first.", parent=root)
        return

    values = tree.item(selection[0], "values")
    target = values[0]
    current_role = values[1]
    current_clearance = values[2]
    current_student = values[3]
    current_instructor = values[4]

    dialog = tk.Toplevel(root)
    dialog.title("Change Role")
    dialog.configure(bg=theme.BG)
    dialog.transient(root)
    dialog.resizable(False, False)

    body = ttk.Frame(dialog, style="Card.TFrame", padding=24)
    body.pack(fill="both", expand=True)

    ttk.Label(body, text="Change role", style="DialogTitle.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
    )
    ttk.Label(body, text=f"User: {target}", style="CardMuted.TLabel").grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(0, 16)
    )

    ttk.Label(body, text="New role", style="CardMuted.TLabel").grid(
        row=2, column=0, sticky="w", pady=(0, 4)
    )
    role_box = ttk.Combobox(body, values=ROLES, state="readonly", width=24)
    role_box.set(current_role if current_role in ROLES else ROLES[0])
    role_box.grid(row=2, column=1, sticky="w", padx=(10, 0))

    ttk.Label(body, text="Clearance level", style="CardMuted.TLabel").grid(
        row=3, column=0, sticky="w", pady=(10, 4)
    )
    level_entry = ttk.Entry(body, width=26)
    level_entry.grid(row=3, column=1, sticky="w", padx=(10, 0), pady=(10, 4))
    level_entry.insert(
        0, current_clearance or CLEARANCE_BY_ROLE.get(role_box.get(), "")
    )

    student_label = ttk.Label(body, text="Student ID", style="CardMuted.TLabel")
    student_box = ttk.Combobox(body, state="readonly", width=32)
    student_label.grid(row=4, column=0, sticky="w", pady=(0, 4))
    student_box.grid(row=4, column=1, sticky="w", padx=(10, 0), pady=(0, 4))

    instructor_label = ttk.Label(body, text="Instructor ID", style="CardMuted.TLabel")
    instructor_box = ttk.Combobox(body, state="readonly", width=32)
    instructor_label.grid(row=5, column=0, sticky="w", pady=(0, 4))
    instructor_box.grid(row=5, column=1, sticky="w", padx=(10, 0), pady=(0, 4))

    student_map, instructor_map = _load_id_options(session, dialog, "Change Role")
    student_box["values"] = [""] + list(student_map)
    instructor_box["values"] = [""] + list(instructor_map)
    student_box.set(_display_for_id(student_map, current_student))
    instructor_box.set(_display_for_id(instructor_map, current_instructor))

    def sync_id_fields():
        role = role_box.get()
        if role in ("Student", "TA"):
            student_label.grid()
            student_box.grid()
            instructor_label.grid_remove()
            instructor_box.grid_remove()
            instructor_box.set("")
        elif role == "Instructor":
            instructor_label.grid()
            instructor_box.grid()
            student_label.grid_remove()
            student_box.grid_remove()
            student_box.set("")
        else:
            student_label.grid_remove()
            student_box.grid_remove()
            instructor_label.grid_remove()
            instructor_box.grid_remove()
            student_box.set("")
            instructor_box.set("")

    def on_role_change(event=None):
        role = role_box.get()
        level_entry.delete(0, "end")
        level_entry.insert(0, CLEARANCE_BY_ROLE.get(role, ""))
        sync_id_fields()

    role_box.bind("<<ComboboxSelected>>", on_role_change)
    sync_id_fields()

    def save(event=None):
        role = role_box.get()
        level_text = level_entry.get().strip()
        if not level_text:
            messagebox.showerror(
                "Change Role", "Clearance level is required.", parent=dialog
            )
            return
        try:
            level = int(level_text)
        except ValueError:
            messagebox.showerror(
                "Change Role",
                "Clearance level must be a whole number.",
                parent=dialog,
            )
            return
        if not 0 <= level <= 3:
            messagebox.showerror(
                "Change Role",
                "Clearance level must be between 0 and 3.",
                parent=dialog,
            )
            return

        student_id = None
        instructor_id = None
        if role in ("Student", "TA"):
            student_id = student_map.get(student_box.get())
            if student_id is None:
                messagebox.showerror(
                    "Change Role",
                    "Select an existing Student ID for this role.",
                    parent=dialog,
                )
                return
        elif role == "Instructor":
            instructor_id = instructor_map.get(instructor_box.get())
            if instructor_id is None:
                messagebox.showerror(
                    "Change Role",
                    "Select an existing Instructor ID for this role.",
                    parent=dialog,
                )
                return

        try:
            db.call_proc(
                session["conn"],
                "usp_User_SetRole",
                session["username"],
                target,
                role,
                student_id,
                instructor_id,
                level,
            )
        except pyodbc.Error as error:
            messagebox.showerror("Change Role", db.friendly_error(error), parent=dialog)
            return

        dialog.destroy()
        refresh()

    buttons = ttk.Frame(body, style="Card.TFrame")
    buttons.grid(row=6, column=0, columnspan=2, sticky="e", pady=(20, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(
        buttons, text="Save", style="Primary.TButton", command=save
    ).pack(side="right", padx=(0, 8))

    dialog.bind("<Return>", save)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.grab_set()
    role_box.focus_set()
