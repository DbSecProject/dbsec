"""Role-request screens backed by the sec procedures in module 05.

Users submit and track upgrade requests from their role dashboard. Administrators
review pending requests from the Admin console. Approval updates dbo.USERS through
the checked stored procedure; the GUI never edits roles directly.
"""

import datetime
import tkinter as tk
from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from GUI import theme

MAX_REASON = 500
MAX_COMMENT = 500
STATUS_FILTERS = ("Pending", "All", "Approved", "Rejected")
CLEARANCE_BY_ROLE = {
    "Guest": 0,
    "Student": 1,
    "TA": 1,
    "Instructor": 2,
    "Admin": 3,
}


def _text(value):
    return "" if value is None else str(value)


def _date_text(value):
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return _text(value)


class UserRoleRequestPanel(ttk.Frame):
    """Submit a role-upgrade request and track the user's own request history."""

    def __init__(self, parent, session):
        super().__init__(parent, style="Card.TFrame", padding=14)
        self.session = session
        self.roles = []
        self._build()
        self._load_roles()
        self.refresh_requests()

    def _build(self):
        ttk.Label(self, text="Request role upgrade", style="CardTitle.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            self,
            text="Requests are reviewed by an Administrator; sign in again after approval.",
            style="CardSubtitle.TLabel",
            wraplength=850,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))

        form = ttk.Frame(self, style="Card.TFrame")
        form.pack(fill="x")
        form.columnconfigure(3, weight=1)

        ttk.Label(form, text="Current role", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", pady=3, padx=(0, 12)
        )
        ttk.Label(form, text=self.session["role"], style="Card.TLabel").grid(
            row=0, column=1, sticky="w", pady=3
        )

        ttk.Label(form, text="Requested role", style="CardMuted.TLabel").grid(
            row=0, column=2, sticky="w", pady=3, padx=(28, 10)
        )
        self.role_box = ttk.Combobox(form, state="readonly", width=26)
        self.role_box.grid(row=0, column=3, sticky="w", pady=3)

        ttk.Label(form, text="Reason", style="CardMuted.TLabel").grid(
            row=1, column=0, sticky="nw", pady=(8, 3), padx=(0, 12)
        )
        self.reason_text = tk.Text(
            form,
            height=3,
            width=64,
            wrap="word",
            relief="solid",
            borderwidth=1,
            highlightthickness=0,
            padx=6,
            pady=4,
        )
        self.reason_text.grid(
            row=1, column=1, columnspan=3, sticky="ew", pady=(8, 3)
        )

        actions = ttk.Frame(self, style="Card.TFrame")
        actions.pack(fill="x", pady=(8, 10))
        self.submit_button = ttk.Button(
            actions,
            text="Submit request",
            style="Primary.TButton",
            command=self.submit,
        )
        self.submit_button.pack(side="left")
        ttk.Button(actions, text="Refresh", command=self.refresh_requests).pack(
            side="left", padx=(8, 0)
        )
        self.status_label = ttk.Label(
            actions, text="", style="CardMuted.TLabel"
        )
        self.status_label.pack(side="left", padx=(14, 0))

        ttk.Label(self, text="My requests", style="CardTitle.TLabel").pack(
            anchor="w", pady=(0, 6)
        )

        area = ttk.Frame(self, style="Card.TFrame")
        area.pack(fill="both", expand=True)
        columns = (
            ("id", "Request", 70),
            ("role", "Requested Role", 125),
            ("status", "Status", 90),
            ("submitted", "Submitted (UTC)", 145),
            ("reviewer", "Reviewed By", 105),
            ("comment", "Reviewer Comment", 300),
        )
        self.tree = ttk.Treeview(
            area,
            columns=[name for name, _, _ in columns],
            show="headings",
            selectmode="browse",
        )
        for name, title, width in columns:
            self.tree.heading(name, text=title, anchor="w")
            self.tree.column(name, width=width, anchor="w")
        self.tree.tag_configure("odd", background=theme.STRIPE)
        self.tree.tag_configure("even", background=theme.SURFACE)

        scrollbar = ttk.Scrollbar(area, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _toplevel(self):
        return self.winfo_toplevel()

    def _set_status(self, message, kind="muted"):
        style = {
            "muted": "CardMuted.TLabel",
            "success": "CardSuccess.TLabel",
            "danger": "CardDanger.TLabel",
        }[kind]
        self.status_label.configure(text=message, style=style)

    def _load_roles(self):
        try:
            rows = db.call_proc(
                self.session["conn"],
                "usp_ListRequestableRoles",
                self.session["username"],
                schema="sec",
            )
        except pyodbc.Error as error:
            self.roles = []
            self.role_box.configure(values=[], state="disabled")
            self.role_box.set("")
            self.submit_button.state(["disabled"])
            self._set_status(db.friendly_error(error), "danger")
            return

        self.roles = [row[0] for row in rows]
        if self.roles:
            self.role_box.configure(values=self.roles, state="readonly")
            self.role_box.set(self.roles[0])
            self.submit_button.state(["!disabled"])
        else:
            self.role_box.configure(values=[], state="disabled")
            self.role_box.set("")
            self.submit_button.state(["disabled"])
            self._set_status("No role upgrades are available.", "muted")

    def refresh_requests(self):
        try:
            rows = db.call_proc(
                self.session["conn"],
                "usp_ListMyRoleRequests",
                self.session["username"],
                schema="sec",
            )
        except pyodbc.Error as error:
            self._set_status(db.friendly_error(error), "danger")
            return

        for item in self.tree.get_children():
            self.tree.delete(item)
        for index, row in enumerate(rows):
            (
                request_id,
                requested_role,
                _reason,
                status,
                requested_at,
                _reviewed_at,
                reviewed_by,
                comment,
            ) = row
            self.tree.insert(
                "",
                "end",
                tags=("odd" if index % 2 else "even",),
                values=(
                    request_id,
                    requested_role,
                    status,
                    _date_text(requested_at),
                    _text(reviewed_by),
                    _text(comment),
                ),
            )

    def submit(self, event=None):
        role = self.role_box.get() if self.roles else ""
        if not role:
            messagebox.showerror(
                "Role Request",
                "No role upgrade is available for your account.",
                parent=self._toplevel(),
            )
            return

        reason = self.reason_text.get("1.0", "end").strip()
        if not reason:
            messagebox.showerror(
                "Role Request",
                "Enter a reason for the role request.",
                parent=self._toplevel(),
            )
            self.reason_text.focus_set()
            return
        if len(reason) > MAX_REASON:
            messagebox.showerror(
                "Role Request",
                f"Reason must be {MAX_REASON} characters or fewer.",
                parent=self._toplevel(),
            )
            return

        try:
            rows = db.call_proc(
                self.session["conn"],
                "usp_RequestRoleUpgradeForUser",
                self.session["username"],
                role,
                reason,
                schema="sec",
            )
        except pyodbc.Error as error:
            message = db.friendly_error(error)
            self._set_status(message, "danger")
            messagebox.showerror("Role Request", message, parent=self._toplevel())
            return

        request_id = rows[0][0] if rows else "?"
        self.reason_text.delete("1.0", "end")
        self._set_status(
            f"Request #{request_id} submitted with status Pending.", "success"
        )
        messagebox.showinfo(
            "Role Request",
            f"Request #{request_id} submitted for {role}.\n"
            "An Administrator will review it.",
            parent=self._toplevel(),
        )
        self.refresh_requests()


class AdminRoleRequestsTab(ttk.Frame):
    """Admin dashboard for reviewing role requests and applying approvals."""

    def __init__(self, parent, session, on_users_changed=None):
        super().__init__(parent, style="Card.TFrame", padding=14)
        self.session = session
        self.on_users_changed = on_users_changed
        self.requests = {}
        self._build()
        self.refresh()

    def _build(self):
        ttk.Label(self, text="Pending role requests", style="CardTitle.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            self,
            text=(
                "Approve or reject requests submitted from user dashboards. "
                "Approval updates the user's role and clearance in the database."
            ),
            style="CardSubtitle.TLabel",
            wraplength=850,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))

        toolbar = ttk.Frame(self, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Label(toolbar, text="Status", style="CardMuted.TLabel").pack(side="left")
        self.filter_box = ttk.Combobox(
            toolbar, values=STATUS_FILTERS, state="readonly", width=12
        )
        self.filter_box.set("Pending")
        self.filter_box.pack(side="left", padx=(8, 0))
        self.filter_box.bind("<<ComboboxSelected>>", lambda event: self.refresh())
        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(
            side="left", padx=(8, 0)
        )
        self.count_label = ttk.Label(
            toolbar, text="", style="CardMuted.TLabel"
        )
        self.count_label.pack(side="right")

        area = ttk.Frame(self, style="Card.TFrame")
        area.pack(fill="both", expand=True)
        columns = (
            ("id", "ID", 55),
            ("username", "Username", 110),
            ("current", "Current Role", 95),
            ("requested", "Requested Role", 105),
            ("status", "Status", 80),
            ("submitted", "Submitted (UTC)", 140),
            ("reviewer", "Reviewed By", 100),
            ("comment", "Reviewer Comment", 240),
        )
        self.tree = ttk.Treeview(
            area,
            columns=[name for name, _, _ in columns],
            show="headings",
            selectmode="browse",
        )
        for name, title, width in columns:
            self.tree.heading(name, text=title, anchor="w")
            self.tree.column(name, width=width, anchor="w")
        self.tree.tag_configure("odd", background=theme.STRIPE)
        self.tree.tag_configure("even", background=theme.SURFACE)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        scrollbar = ttk.Scrollbar(area, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=(10, 8))
        detail = ttk.Frame(self, style="Card.TFrame")
        detail.pack(fill="x")
        detail.columnconfigure(0, weight=1)

        self.detail_label = ttk.Label(
            detail,
            text="Select a request to view its reason and review details.",
            style="CardMuted.TLabel",
            wraplength=630,
            justify="left",
        )
        self.detail_label.grid(row=0, column=0, sticky="w")

        actions = ttk.Frame(detail, style="Card.TFrame")
        actions.grid(row=0, column=1, sticky="e", padx=(12, 0))
        self.approve_button = ttk.Button(
            actions,
            text="Approve...",
            style="Primary.TButton",
            command=lambda: self._review_selected("Approved"),
        )
        self.approve_button.pack(side="left", padx=(0, 8))
        self.reject_button = ttk.Button(
            actions,
            text="Reject...",
            style="Danger.TButton",
            command=lambda: self._review_selected("Rejected"),
        )
        self.reject_button.pack(side="left")
        self.approve_button.state(["disabled"])
        self.reject_button.state(["disabled"])

    def _toplevel(self):
        return self.winfo_toplevel()

    def refresh(self):
        selected = self._selected_request_id()
        status = self.filter_box.get()
        status_param = None if status == "All" else status

        try:
            rows = db.call_proc(
                self.session["conn"],
                "usp_AdminRoleRequests",
                self.session["username"],
                status_param,
                schema="sec",
            )
        except pyodbc.Error as error:
            self.requests = {}
            for item in self.tree.get_children():
                self.tree.delete(item)
            self._clear_detail()
            messagebox.showerror(
                "Role Requests", db.friendly_error(error), parent=self._toplevel()
            )
            return

        self.requests = {int(row[0]): row for row in rows}
        for item in self.tree.get_children():
            self.tree.delete(item)

        for index, row in enumerate(rows):
            (
                request_id,
                username,
                current_role,
                requested_role,
                _reason,
                req_status,
                requested_at,
                _reviewed_at,
                reviewed_by,
                comment,
                _student_id,
                _instructor_id,
            ) = row
            self.tree.insert(
                "",
                "end",
                iid=str(request_id),
                tags=("odd" if index % 2 else "even",),
                values=(
                    request_id,
                    username,
                    _text(current_role),
                    requested_role,
                    req_status,
                    _date_text(requested_at),
                    _text(reviewed_by),
                    _short_text(comment, 42),
                ),
            )

        count = len(rows)
        self.count_label.configure(
            text=f"{count} request{'s' if count != 1 else ''} shown"
        )

        if selected is not None and selected in self.requests:
            iid = str(selected)
            if self.tree.exists(iid):
                self.tree.selection_set(iid)
                self.tree.focus(iid)
                self._update_detail()
                return
        self._clear_detail()

    def _selected_request_id(self):
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            return int(selection[0])
        except (TypeError, ValueError):
            return None

    def _on_select(self, event=None):
        self._update_detail()

    def _clear_detail(self):
        self.detail_label.configure(
            text="Select a request to view its reason and review details.",
            style="CardMuted.TLabel",
        )
        self.approve_button.state(["disabled"])
        self.reject_button.state(["disabled"])

    def _update_detail(self):
        request_id = self._selected_request_id()
        row = self.requests.get(request_id) if request_id is not None else None
        if row is None:
            self._clear_detail()
            return

        (
            _request_id,
            username,
            current_role,
            requested_role,
            reason,
            status,
            requested_at,
            reviewed_at,
            reviewed_by,
            comment,
            _student_id,
            _instructor_id,
        ) = row

        lines = [
            f"Request #{_request_id} — {username} "
            f"({current_role or 'Unknown'} -> {requested_role}) • {status}",
            f"Reason: {reason or '—'}",
            f"Submitted: {_date_text(requested_at)} UTC",
        ]
        if reviewed_at is not None or reviewed_by or comment:
            lines.append(
                f"Reviewed: {_date_text(reviewed_at) or '—'} by "
                f"{reviewed_by or '—'}"
            )
        if comment:
            lines.append(f"Comment: {comment}")

        self.detail_label.configure(text="\n".join(lines), style="Card.TLabel")
        if status == "Pending":
            self.approve_button.state(["!disabled"])
            self.reject_button.state(["!disabled"])
        else:
            self.approve_button.state(["disabled"])
            self.reject_button.state(["disabled"])

    def _review_selected(self, decision):
        request_id = self._selected_request_id()
        row = self.requests.get(request_id) if request_id is not None else None
        if row is None:
            messagebox.showinfo(
                "Role Requests",
                "Select a pending request first.",
                parent=self._toplevel(),
            )
            return
        if row[5] != "Pending":
            messagebox.showinfo(
                "Role Requests",
                "This request has already been reviewed.",
                parent=self._toplevel(),
            )
            self.refresh()
            return
        self._open_review_dialog(row, decision)

    def _open_review_dialog(self, row, decision):
        (
            request_id,
            username,
            current_role,
            requested_role,
            reason,
            _status,
            _requested_at,
            _reviewed_at,
            _reviewed_by,
            _comment,
            existing_student_id,
            existing_instructor_id,
        ) = row

        title = "Approve role request" if decision == "Approved" else "Reject role request"
        student_map = {}
        instructor_map = {}
        if decision == "Approved" and requested_role in ("Student", "TA", "Instructor"):
            student_map, instructor_map = _load_id_options(
                self.session, self._toplevel(), title
            )
            if requested_role in ("Student", "TA"):
                if student_map is None:
                    return
            elif instructor_map is None:
                return

        dialog = tk.Toplevel(self._toplevel())
        dialog.title(title)
        dialog.configure(bg=theme.BG)
        dialog.transient(self._toplevel())
        dialog.resizable(False, False)

        body = ttk.Frame(dialog, style="Card.TFrame", padding=24)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)

        ttk.Label(body, text=title, style="DialogTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )

        def add_detail(row_index, label, value):
            ttk.Label(body, text=label, style="CardMuted.TLabel").grid(
                row=row_index, column=0, sticky="nw", pady=3, padx=(0, 12)
            )
            ttk.Label(
                body,
                text=value or "—",
                style="Card.TLabel",
                wraplength=420,
                justify="left",
            ).grid(row=row_index, column=1, sticky="w", pady=3)

        add_detail(1, "Requester", username)
        add_detail(
            2,
            "Requested change",
            f"{current_role or 'Unknown'} -> {requested_role}",
        )
        add_detail(3, "Reason", reason or "—")

        row_index = 4
        student_box = None
        instructor_box = None

        if decision == "Approved":
            if requested_role in ("Student", "TA"):
                ttk.Label(body, text="Student ID", style="CardMuted.TLabel").grid(
                    row=row_index,
                    column=0,
                    sticky="w",
                    pady=(10, 3),
                    padx=(0, 12),
                )
                student_box = ttk.Combobox(
                    body,
                    values=[""] + list(student_map),
                    state="readonly",
                    width=36,
                )
                student_box.set(
                    _display_for_id(student_map, existing_student_id)
                )
                student_box.grid(
                    row=row_index, column=1, sticky="w", pady=(10, 3)
                )
                row_index += 1
            elif requested_role == "Instructor":
                ttk.Label(body, text="Instructor ID", style="CardMuted.TLabel").grid(
                    row=row_index,
                    column=0,
                    sticky="w",
                    pady=(10, 3),
                    padx=(0, 12),
                )
                instructor_box = ttk.Combobox(
                    body,
                    values=[""] + list(instructor_map),
                    state="readonly",
                    width=36,
                )
                instructor_box.set(
                    _display_for_id(instructor_map, existing_instructor_id)
                )
                instructor_box.grid(
                    row=row_index, column=1, sticky="w", pady=(10, 3)
                )
                row_index += 1

            level = CLEARANCE_BY_ROLE.get(requested_role)
            add_detail(
                row_index,
                "New clearance",
                _text(level) if level is not None else "—",
            )
            row_index += 1

        ttk.Label(
            body, text="Reviewer comment (optional)", style="CardMuted.TLabel"
        ).grid(
            row=row_index,
            column=0,
            sticky="nw",
            pady=(12, 3),
            padx=(0, 12),
        )
        comment_text = tk.Text(
            body,
            height=3,
            width=44,
            wrap="word",
            relief="solid",
            borderwidth=1,
            highlightthickness=0,
            padx=6,
            pady=4,
        )
        comment_text.grid(row=row_index, column=1, sticky="ew", pady=(12, 3))
        row_index += 1

        note = (
            "Approval updates the user's role and clearance immediately. "
            "The user must sign in again to use the new role."
            if decision == "Approved"
            else "Rejection closes the request without changing the user's role."
        )
        ttk.Label(
            body,
            text=note,
            style="CardMuted.TLabel",
            wraplength=440,
            justify="left",
        ).grid(row=row_index, column=0, columnspan=2, sticky="w", pady=(8, 0))
        row_index += 1

        def save(event=None):
            comment = comment_text.get("1.0", "end").strip()
            if len(comment) > MAX_COMMENT:
                messagebox.showerror(
                    title,
                    f"Comment must be {MAX_COMMENT} characters or fewer.",
                    parent=dialog,
                )
                return

            student_id = None
            instructor_id = None
            if decision == "Approved":
                if requested_role in ("Student", "TA"):
                    student_id = student_map.get(student_box.get())
                    if student_id is None:
                        messagebox.showerror(
                            title,
                            "Select an existing Student ID for this role.",
                            parent=dialog,
                        )
                        return
                elif requested_role == "Instructor":
                    instructor_id = instructor_map.get(instructor_box.get())
                    if instructor_id is None:
                        messagebox.showerror(
                            title,
                            "Select an existing Instructor ID for this role.",
                            parent=dialog,
                        )
                        return

            try:
                db.call_proc(
                    self.session["conn"],
                    "usp_ReviewRoleRequestForAdmin",
                    self.session["username"],
                    request_id,
                    decision,
                    comment or None,
                    student_id,
                    instructor_id,
                    schema="sec",
                )
            except pyodbc.Error as error:
                messagebox.showerror(
                    title, db.friendly_error(error), parent=dialog
                )
                return

            dialog.destroy()
            messagebox.showinfo(
                title,
                f"Request #{request_id} {decision.lower()}.",
                parent=self._toplevel(),
            )
            self.refresh()
            if decision == "Approved" and self.on_users_changed is not None:
                self.on_users_changed()

        buttons = ttk.Frame(body, style="Card.TFrame")
        buttons.grid(
            row=row_index,
            column=0,
            columnspan=2,
            sticky="e",
            pady=(16, 0),
        )
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(
            side="right"
        )
        ttk.Button(
            buttons,
            text="Approve" if decision == "Approved" else "Reject",
            style=(
                "Primary.TButton" if decision == "Approved" else "Danger.TButton"
            ),
            command=save,
        ).pack(side="right", padx=(0, 8))

        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()
        comment_text.focus_set()


def _short_text(value, limit):
    text = " ".join(_text(value).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _display_for_id(mapping, value):
    if value is None or value == "":
        return ""
    for display, ident in mapping.items():
        if str(ident) == str(value):
            return display
    return ""


def _load_id_options(session, parent, title):
    try:
        student_rows = db.call_proc(
            session["conn"], "usp_User_ListStudentIDs", session["username"]
        )
        instructor_rows = db.call_proc(
            session["conn"], "usp_User_ListInstructorIDs", session["username"]
        )
    except pyodbc.Error as error:
        messagebox.showerror(title, db.friendly_error(error), parent=parent)
        return None, None

    student_map = {f"{row[0]} - {row[1]}": row[0] for row in student_rows}
    instructor_map = {
        f"{row[0]} - {row[1]}": row[0] for row in instructor_rows
    }
    return student_map, instructor_map
