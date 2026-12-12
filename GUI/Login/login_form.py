"""Login screen: username, password, Enter submits."""

from tkinter import messagebox, ttk

import pyodbc

from Core.Authentication import db
from Core.Authentication.password_hasher import verify_password
from GUI import theme


def show(root, on_login):
    root.title("SRMS - Login")
    root.geometry("460x420")

    card = ttk.Frame(root, style="Card.TFrame", padding=36)
    card.place(relx=0.5, rely=0.5, anchor="center")
    card.columnconfigure(0, weight=1)

    ttk.Label(card, text="SRMS", style="Brand.TLabel").grid(
        row=0, column=0, sticky="w"
    )
    ttk.Label(
        card, text="Sign in to continue", style="CardSubtitle.TLabel"
    ).grid(row=1, column=0, sticky="w", pady=(2, 24))

    ttk.Label(card, text="Username", style="CardMuted.TLabel").grid(
        row=2, column=0, sticky="w", pady=(0, 4)
    )
    username_entry = ttk.Entry(card, width=32)
    username_entry.grid(row=3, column=0, sticky="ew")

    ttk.Label(card, text="Password", style="CardMuted.TLabel").grid(
        row=4, column=0, sticky="w", pady=(14, 4)
    )
    password_entry = ttk.Entry(card, width=32, show="*")
    password_entry.grid(row=5, column=0, sticky="ew")

    def submit(event=None):
        _attempt_login(
            root,
            username_entry.get().strip(),
            password_entry.get(),
            password_entry,
            on_login,
        )

    login_button = ttk.Button(
        card, text="Login", style="Primary.TButton", command=submit
    )
    login_button.grid(row=6, column=0, sticky="ew", pady=(24, 0))

    username_entry.bind("<Return>", submit)
    password_entry.bind("<Return>", submit)
    login_button.bind("<Return>", submit)
    username_entry.focus_set()


def _attempt_login(root, username, password, password_entry, on_login):
    conn = None
    session = None

    try:
        conn = db.connect()
        rows = db.call_proc(conn, "usp_Core_GetLogin", username)

        # Same message for unknown user and wrong password.
        if not rows or not verify_password(password, rows[0][1]):
            messagebox.showerror(
                "Login failed", "Invalid username or password.", parent=root
            )
            conn.close()
            conn = None
            return

        row = rows[0]
        db.switch_to_role(conn, row[2])
        session = {
            "username": row[0],
            "role": row[2],
            "clearance": row[3],
            "conn": conn,
        }
    except (pyodbc.Error, RuntimeError, ValueError) as error:
        if conn is not None:
            conn.close()
        message = (
            db.friendly_error(error) if isinstance(error, pyodbc.Error) else str(error)
        )
        messagebox.showerror("Login failed", message, parent=root)
        return
    finally:
        password_entry.delete(0, "end")

    on_login(session)
