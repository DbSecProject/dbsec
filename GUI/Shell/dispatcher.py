"""Pick the window for the logged-in role.

Teammates replace only their own dictionary entry when their screen is ready.
"""

from GUI.Admin import admin_form
from GUI.Instructor import instructor_form
from GUI.Shell import placeholder_form
from GUI.TA import ta_form

WINDOWS = {
    "Admin": admin_form.show,
    "Instructor": instructor_form.show,
    "TA": ta_form.show,
    "Student": placeholder_form.show,
    "Guest": placeholder_form.show,
}


def open_window(root, session, on_logout):
    window = WINDOWS.get(session["role"])
    if window is None:
        raise ValueError(f"Unknown role: {session['role']!r}")
    window(root, session, on_logout)
