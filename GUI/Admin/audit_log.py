"""Admin audit-log viewer backed by read-only SQL procedures."""

import datetime
import tkinter as tk
from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from GUI import theme

SOURCE_FILTERS = (
    "All",
    "Inference control",
    "Grade publication",
    "Client actions",
)
SOURCE_PROCEDURES = {
    "Inference control": ("inference", "usp_Inference_AuditList"),
    "Grade publication": (
        "grade_publication",
        "usp_AuditLog_GradePublicationList",
    ),
    "Client actions": ("client_actions", "usp_AuditLog_ClientActionList"),
}


def _text(value):
    return "" if value is None else str(value)


def _timestamp_text(value):
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return _text(value)


def _short_text(value, limit):
    text = " ".join(_text(value).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


class AdminAuditLogTab(ttk.Frame):
    """Read-only view of inference-control and flow-control audit events."""

    def __init__(self, parent, session):
        super().__init__(parent, style="Card.TFrame", padding=14)
        self.session = session
        self.events = {}
        self._build()
        self.refresh()

    def _build(self):
        ttk.Label(self, text="Audit log", style="CardTitle.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            self,
            text=(
                "Read-only activity recorded by inference control and flow "
                "control. Timestamps use the SQL Server clock."
            ),
            style="CardSubtitle.TLabel",
            wraplength=850,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))

        toolbar = ttk.Frame(self, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Label(toolbar, text="Source", style="CardMuted.TLabel").pack(
            side="left"
        )
        self.source_box = ttk.Combobox(
            toolbar, values=SOURCE_FILTERS, state="readonly", width=18
        )
        self.source_box.set("All")
        self.source_box.pack(side="left", padx=(8, 0))
        self.source_box.bind(
            "<<ComboboxSelected>>", lambda event: self.refresh()
        )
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
            ("time", "Time", 155),
            ("source", "Source", 140),
            ("username", "Username", 105),
            ("details", "Details", 385),
            ("outcome", "Outcome", 95),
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

        scrollbar = ttk.Scrollbar(
            area, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=(10, 8))
        self.detail_label = ttk.Label(
            self,
            text="Select an event to view its full details.",
            style="CardMuted.TLabel",
            wraplength=860,
            justify="left",
        )
        self.detail_label.pack(anchor="w")

    def _toplevel(self):
        return self.winfo_toplevel()

    def _load_source(self, source):
        key, procedure = SOURCE_PROCEDURES[source]
        rows = db.call_proc(
            self.session["conn"], procedure, self.session["username"]
        )
        if key == "inference":
            return [self._inference_event(row, key, source) for row in rows]
        if key == "grade_publication":
            return [self._grade_event(row, key, source) for row in rows]
        return [self._client_event(row, key, source) for row in rows]

    @staticmethod
    def _event(key, source, audit_id, username, created_at, details, outcome, lines):
        return {
            "iid": f"{key}:{audit_id}",
            "audit_id": audit_id,
            "time": created_at,
            "source": source,
            "username": username,
            "details": details,
            "outcome": outcome,
            "lines": lines,
        }

    def _inference_event(self, row, key, source):
        (
            audit_id,
            username,
            course_id,
            department,
            group_size,
            allowed,
            reason,
            logged_at,
        ) = row
        outcome = "ALLOWED" if allowed else "BLOCKED"
        department_text = _text(department) or "All departments"
        reason_text = _text(reason)
        details = (
            f"Course {course_id} · {department_text} · "
            f"group size {group_size}"
        )
        lines = [
            f"{_timestamp_text(logged_at)} — {username} — "
            f"{source} ({outcome})",
            f"Course {course_id} · {department_text} · group size {group_size}",
        ]
        if reason_text:
            details += f" · {_short_text(reason_text, 90)}"
            lines.append(f"Reason: {reason_text}")
        return self._event(
            key,
            source,
            audit_id,
            username,
            logged_at,
            details,
            outcome,
            lines,
        )

    def _grade_event(self, row, key, source):
        audit_id, username, grade_id, action_name, created_at = row
        action = _text(action_name)
        lines = [
            f"{_timestamp_text(created_at)} — {username} — "
            f"{source} ({action})",
            f"Grade ID {grade_id} · action {action}",
        ]
        return self._event(
            key,
            source,
            audit_id,
            username,
            created_at,
            f"Grade ID {grade_id}",
            action,
            lines,
        )

    def _client_event(self, row, key, source):
        (
            audit_id,
            username,
            action_name,
            classification_level,
            decision,
            created_at,
        ) = row
        action = _text(action_name)
        decision_text = _text(decision)
        details = (
            f"{action} · classification level {classification_level}"
        )
        lines = [
            f"{_timestamp_text(created_at)} — {username} — "
            f"{source} ({decision_text})",
            f"Action: {action} · classification level {classification_level}",
        ]
        return self._event(
            key,
            source,
            audit_id,
            username,
            created_at,
            details,
            decision_text,
            lines,
        )

    def refresh(self):
        selected = self._selected_iid()
        source_filter = self.source_box.get()
        sources = (
            SOURCE_FILTERS[1:] if source_filter == "All" else (source_filter,)
        )
        events = []
        try:
            for source in sources:
                events.extend(self._load_source(source))
        except pyodbc.Error as error:
            self.events = {}
            for item in self.tree.get_children():
                self.tree.delete(item)
            self.count_label.configure(text="")
            self._clear_detail()
            messagebox.showerror(
                "Audit Log", db.friendly_error(error), parent=self._toplevel()
            )
            return

        events.sort(
            key=lambda event: (
                event["time"] or datetime.datetime.min,
                event["source"],
                event["audit_id"],
            ),
            reverse=True,
        )
        self.events = {event["iid"]: event for event in events}
        for item in self.tree.get_children():
            self.tree.delete(item)

        for index, event in enumerate(events):
            self.tree.insert(
                "",
                "end",
                iid=event["iid"],
                tags=("odd" if index % 2 else "even",),
                values=(
                    _timestamp_text(event["time"]),
                    event["source"],
                    _text(event["username"]),
                    _short_text(event["details"], 68),
                    event["outcome"],
                ),
            )

        count = len(events)
        self.count_label.configure(
            text=f"{count} event{'s' if count != 1 else ''} shown"
        )
        if selected in self.events and self.tree.exists(selected):
            self.tree.selection_set(selected)
            self.tree.focus(selected)
            self._update_detail()
        else:
            self._clear_detail()

    def _selected_iid(self):
        selection = self.tree.selection()
        return selection[0] if selection else None

    def _on_select(self, event=None):
        self._update_detail()

    def _clear_detail(self):
        self.detail_label.configure(
            text="Select an event to view its full details.",
            style="CardMuted.TLabel",
        )

    def _update_detail(self):
        iid = self._selected_iid()
        event = self.events.get(iid) if iid is not None else None
        if event is None:
            self._clear_detail()
            return
        self.detail_label.configure(
            text="\n".join(event["lines"]), style="Card.TLabel"
        )
