"""Application entry point: one Tk root, swapped screens, in-memory session."""

import tkinter as tk

import pyodbc

from GUI import theme
from GUI.Login import login_form
from GUI.Shell import dispatcher

session = None


def show_login(root):
    _clear(root)
    login_form.show(
        root, on_login=lambda new_session: _open_role_window(root, new_session)
    )


def _open_role_window(root, new_session):
    global session
    session = new_session
    _clear(root)
    dispatcher.open_window(root, session, on_logout=lambda: logout(root))


def logout(root):
    global session
    if session is not None:
        try:
            session["conn"].close()
        except pyodbc.Error:
            pass
        session = None
    show_login(root)


def _clear(root):
    for widget in root.winfo_children():
        widget.destroy()


def run():
    root = tk.Tk()
    root.configure(bg=theme.BG)
    theme.apply(root)
    root.minsize(380, 220)
    show_login(root)
    root.mainloop()


if __name__ == "__main__":
    run()
