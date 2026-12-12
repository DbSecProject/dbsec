"""Admin screen: list users, create a user, change a role."""

import tkinter as tk
from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from Core.Authentication.password_hasher import hash_password
from GUI import theme

ROLES = ("Admin", "Instructor", "TA", "Student", "Guest")


def show(root, session, on_logout):
    root.title("SRMS - Admin")
    root.geometry("900x540")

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


def _text(value):
    return "" if value is None else value


def _optional_int(value):
    value = value.strip()
    if not value:
        return None
    return int(value)


def _create_user(root, session, refresh):
    dialog = tk.Toplevel(root)
    dialog.title("Create User")
    dialog.configure(bg=theme.BG)
    dialog.transient(root)
    dialog.resizable(False, False)

    body = ttk.Frame(dialog, style="Card.TFrame", padding=24)
    body.pack(fill="both", expand=True)
    body.columnconfigure(0, weight=1)

    fields = {}
    rows = (
        ("Username", "username", False),
        ("Password", "password", True),
        ("Clearance level", "clearance", False),
        ("Student ID (optional)", "student_id", False),
        ("Instructor ID (optional)", "instructor_id", False),
    )

    ttk.Label(body, text="Create user", style="DialogTitle.TLabel").grid(
        row=0, column=0, sticky="w", pady=(0, 14)
    )

    grid_row = 1
    for label, key, masked in rows:
        ttk.Label(body, text=label, style="CardMuted.TLabel").grid(
            row=grid_row, column=0, sticky="w", pady=(0, 4)
        )
        entry = ttk.Entry(body, width=34, show="*" if masked else "")
        entry.grid(row=grid_row + 1, column=0, sticky="ew", pady=(0, 10))
        fields[key] = entry
        grid_row += 2

    ttk.Label(body, text="Role", style="CardMuted.TLabel").grid(
        row=grid_row, column=0, sticky="w", pady=(0, 4)
    )
    role_box = ttk.Combobox(body, values=ROLES, state="readonly")
    role_box.set("Student")
    role_box.grid(row=grid_row + 1, column=0, sticky="ew")
    grid_row += 2

    def save(event=None):
        username = fields["username"].get().strip()
        password = fields["password"].get()
        level_text = fields["clearance"].get().strip()

        if not username or not password or not level_text:
            messagebox.showerror(
                "Create User",
                "Username, password and clearance level are required.",
                parent=dialog,
            )
            return

        try:
            level = int(level_text)
            student_id = _optional_int(fields["student_id"].get())
            instructor_id = _optional_int(fields["instructor_id"].get())
        except ValueError:
            messagebox.showerror(
                "Create User",
                "Clearance level, Student ID and Instructor ID must be whole numbers.",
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
                role_box.get(),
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
    buttons.grid(row=grid_row, column=0, sticky="e", pady=(8, 0))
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

    def save(event=None):
        try:
            db.call_proc(
                session["conn"],
                "usp_User_SetRole",
                session["username"],
                target,
                role_box.get(),
            )
        except pyodbc.Error as error:
            messagebox.showerror("Change Role", db.friendly_error(error), parent=dialog)
            return

        dialog.destroy()
        refresh()

    buttons = ttk.Frame(body, style="Card.TFrame")
    buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(20, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(
        buttons, text="Save", style="Primary.TButton", command=save
    ).pack(side="right", padx=(0, 8))

    dialog.bind("<Return>", save)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.grab_set()
    role_box.focus_set()
