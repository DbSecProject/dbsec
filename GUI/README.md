# SRMS desktop app — Login + Admin screens

Tkinter front end for the `SRMS` database. It only calls the four stored
procedures from the project contract, always with `?` placeholders:

- `dbo.usp_Core_GetLogin`
- `dbo.usp_User_List`
- `dbo.usp_User_Create`
- `dbo.usp_User_SetRole`

Instructor, TA, Student and Guest screens are placeholders; other team members
replace their entry in `GUI/Shell/dispatcher.py`.

## Requirements

- Windows with Python 3.10+
- Microsoft ODBC Driver 18 for SQL Server (x64) installed
- SQL Server with the `SRMS` database (Schema.sql and rbac.sql applied)

Run the commands below from the repository root in PowerShell or Command Prompt.

Install the Python package:

```powershell
pip install -r requirements.txt
```

Install ODBC Driver 18 for SQL Server with Microsoft's Windows installer. If
SQL Server is a named instance, use it in the server part of the connection
string, for example `SERVER=localhost\SQLEXPRESS`.

## Create config.ini

`config.ini` holds credentials and is gitignored. Start from the template:

```powershell
copy config.example.ini config.ini
```

Then fill in both values under `[database]`:

| Key | Used by | Account |
|---|---|---|
| `connection_string` | the app (login screen) | `app_login` / `AppUser`, low privilege |
| `dev_connection_string` | `set_dev_passwords.py` only | sysadmin or Windows login |

Keep `TrustServerCertificate=yes` for a local server with a self-signed cert.

## One-off database setup

Run once as sysadmin in SSMS (after Schema.sql and rbac.sql):

```sql
CREATE LOGIN app_login WITH PASSWORD = 'CHANGE_ME', DEFAULT_DATABASE = SRMS;
USE SRMS;
ALTER USER AppUser WITH LOGIN = app_login;
```

Use a real password instead of `CHANGE_ME` and put the same value in
`config.ini`.

## Set the seed passwords

The seeded password values are placeholders, so nobody can log in yet. Run:

```powershell
python -m Core.Authentication.set_dev_passwords
```

It updates the five seed users (`admin01`, `instructor01`, `ta01`,
`student01`, `guest01`) and prints the demo password when done.

## Start the app

```powershell
python -m GUI.main
```

If `python` is not on PATH, use `py -3 -m GUI.main`. Run it from the repository
root. On successful login the login form is replaced by the window for the
user's role; **Logout** closes the database connection and returns to the login
form.

- Admin: header shows `Logged in as <username> (Admin, clearance <n>)`, with a
  **Users** tab for listing users, creating users and changing roles. The
  Create User and Change Role dialogs auto-fill clearance by role (`Guest 0`,
  `Student`/`TA 1`, `Instructor 2`, `Admin 3`). Student/TA users pick an
  existing Student ID (`1001`–`1010` in the demo data), Instructor users pick
  an existing Instructor ID (`2001`–`2005`), and Admin/Guest need neither.
- TA (`GUI/TA/ta_form.py`, needs `database/02_InferenceControl.sql`): course
  picker limited to assigned courses, then tabs for **Attendance** (record,
  mark present/absent), **Students** (restricted roster: no phone, DOB or
  grades), **Statistics** (inference control: groups under 3 are blocked),
  **My Profile** (view/edit name and email) and **Course Catalog**.
- Student (`GUI/Student/student_form.py`): **My Profile**, **Attendance** and
  **Published Grades** (own data only).
- Guest (`GUI/Guest/guest_form.py`): available public courses.

Login failures (unknown username or wrong password) show the same message:
`Invalid username or password.` Database errors show the SQL Server message in
an error box; no stack traces are shown.

## Manual test checklist

- [ ] `admin01` logs in with the demo password and opens the admin screen
      (header shows Admin and clearance 3).
- [ ] `instructor01`, `ta01`, `student01`, `guest01` each log in and open the
      placeholder with the correct role and clearance (2, 1, 1, 0).
- [ ] Wrong password shows `Invalid username or password.`
- [ ] Unknown username shows the same `Invalid username or password.` message.
- [ ] Admin creates a user, the new user appears after Refresh, and can log in.
- [ ] Admin changes a user's role, and after logging in again that user lands on
      the new role's window.
- [ ] Non-admin users never reach the admin screen (they only see the
      placeholder). The database also blocks them, even if the GUI is bypassed.

## Instructor screen and multilevel security

Run `database/03_MultilevelSecurity.sql` after 01 and 02, then test with `mlstest.sql`.

| Data | Level |
|---|---|
| Public course info | 0 Unclassified |
| Student profile, attendance | 1 Confidential |
| Grades | 2 Secret |

Admin (clearance 3) can read but cannot write grades or attendance (no write down),
so the admin grade-save line in `rbactest.sql` now fails as expected.
