# SRMS desktop app

Tkinter front end for the `SRMS` database. Every data action goes through a SQL
Server stored procedure with `?` placeholders, and the database remains the
enforcement authority even if the GUI is bypassed.

The app connects with the low-privilege `AppUser` login, verifies the user's
PBKDF2 password hash from `dbo.USERS`, then switches to the fixed database user
for the session role (`AdminUser`, `InstructorUser`, `TAUser`, `StudentUser` or
`GuestUser`) before opening the role dashboard.

## Requirements

- Python 3.10+ with Tkinter
- `pyodbc` (`pip install -r requirements.txt`)
- Microsoft ODBC Driver 18 for SQL Server
- SQL Server 2022 with the `SRMS` database and modules 01–05 applied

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

## Database setup order

Create the database and `AppUser` login, then apply the modules in this order:

| Order | Script | Purpose |
|---|---|---|
| 0 | `database/createDatabase.sql` | Base tables, seed data, master key/certificate. |
| 1 | `database/01_RBAC.sql` | Roles, role users, permissions, base procedures. |
| 2 | `database/02_InferenceControl.sql` | Enrollment, TA scope, restricted views, inference control. |
| 3 | `database/03_MultilevelSecurity.sql` | Classification, MLS checks, MLS-aware procedures. |
| 4 | `database/04_Person4_FlowControl.sql` | Publication flag and flow-control audit. |
| 5 | `database/05_Person5_Encryption_RoleRequest.sql` | AES-256 encryption, secured role-request workflow and GUI bridge procedures. |

Re-running `01_RBAC.sql` overwrites MLS-aware procedures, so re-apply 02–04
afterwards. For a fresh local database, ensure the SQL login `app_login` is
mapped to `AppUser` (see `createDatabase.sql` or run as sysadmin):

```sql
CREATE LOGIN app_login WITH PASSWORD = 'CHANGE_ME', DEFAULT_DATABASE = SRMS;
USE SRMS;
ALTER USER AppUser WITH LOGIN = app_login;
```

Use the same password in `config.ini`.

## Set the seed passwords

The seeded password values are placeholders, so nobody can log in yet. Run:

```powershell
python -m Core.Authentication.set_dev_passwords
```

It updates the five seed users (`admin01`, `instructor01`, `ta01`,
`student01`, `guest01`) and prints the demo password when done (`devpass123`
for local evaluation).

## Start the app

```powershell
python -m GUI.main
```

Run from the repository root. On successful login the login form is replaced by
the window for the user's role; **Logout** closes the database connection and
returns to the login form.

- **Login** (`GUI/Login/login_form.py`): username/password; Enter submits;
  unknown username and wrong password show the same message.
- **Admin** (`GUI/Admin/admin_form.py`):
  - **Users** tab: users table, **Refresh**, **Create User** and **Change Role**.
    The dialogs auto-fill clearance by role (`Guest 0`, `Student`/`TA 1`,
    `Instructor 2`, `Admin 3`), show the relevant Student/Instructor ID dropdown,
    and validate required fields before calling the database.
  - **Role Requests** tab: filter by `Pending`, `All`, `Approved` or `Rejected`;
    view request reason and review details; **Approve...** / **Reject...** dialogs.
    Approval checks role-specific IDs (Student ID for Student/TA, Instructor ID
    for Instructor) and updates the user's role and clearance; rejection leaves
    the role unchanged.
- **Instructor** (`GUI/Instructor/instructor_form.py`): course picker, summary
  tiles, **Grades** and **Attendance** tabs, clipboard-protected Secret grade
  grid, and **Role Request** tab. Needs modules 02–04 for full behavior.
- **TA** (`GUI/TA/ta_form.py`): assigned courses, **Attendance**, **Students**
  restricted roster (no phone/DOB/grades), **Statistics** (inference control),
  **My Profile**, **Course Catalog**, and **Role Request**.
- **Student** (`GUI/Student/student_form.py`): **My Profile**, **Attendance**,
  **Published Grades**, **Refresh All**, and **Role Request**.
- **Guest** (`GUI/Guest/guest_form.py`): **Public Courses** and **Role Request**.

## Role-request workflow (Part B)

The user-facing **Role Request** tab is shared by Student, TA, Instructor and
Guest dashboards (`GUI/RoleRequests/role_requests.py`). It:

1. Loads allowed upgrade roles from `sec.usp_ListRequestableRoles` (server-side
   upgrade checks; for example a Student may request TA, Instructor or Admin).
2. Submits the selected role and a reason through
   `sec.usp_RequestRoleUpgradeForUser`. Duplicate pending requests are blocked
   with error `50022`.
3. Shows the user's own history from `sec.usp_ListMyRoleRequests`, including
   status, timestamps, reviewer and comment.

The Admin **Role Requests** tab lists requests via `sec.usp_AdminRoleRequests`.
Approve/Reject calls `sec.usp_ReviewRoleRequestForAdmin`, which verifies the
caller is an Admin, records the review, and for approvals updates `dbo.USERS`
through the controlled `dbo.usp_User_SetRole` path. The main-app username is
mirrored into `sec.AppUsers` with unusable random credentials on first use;
authentication still uses PBKDF2 hashes in `dbo.USERS`. After approval the user
must log out and sign in again to enter the new role's window.

Least-privilege grants for the `sec` bridge procedures are included in module
05; direct `sec` table access is denied to application roles.

Login failures (unknown username or wrong password) show the same message:
`Invalid username or password.` Database errors show the SQL Server message in
an error box; no stack traces are shown.

## Manual test checklist

- [ ] `admin01` logs in with the demo password and opens the Admin console
      (Users and Role Requests tabs visible).
- [ ] `instructor01`, `ta01`, `student01`, `guest01` each log in and open their
      role dashboard with the correct role and clearance (2, 1, 1, 0).
- [ ] Wrong password shows `Invalid username or password.`
- [ ] Unknown username shows the same `Invalid username or password.` message.
- [ ] Admin creates a user, the new user appears after Refresh, and can log in.
- [ ] Admin changes a user's role, and after logging in again that user lands on
      the new role's window.
- [ ] A non-admin user opens **Role Request**, submits a valid reason, sees the
      new Pending row, and cannot submit a duplicate for the same role.
- [ ] Admin opens **Role Requests**, opens **Approve...**, selects the required
      Student/Instructor ID, and approves; the Users tab refreshes with the new
      role/clearance, and the user gets the new screen after logging in again.
- [ ] Admin rejects another request; the request status becomes Rejected and the
      user's role is unchanged.
- [ ] Non-admin procedures/table access remain blocked by SQL Server even if the
      GUI is bypassed.

## Security notes

- Secret-level Instructor grades are protected by flow-control clipboard
  suppression and MLS checks (module 03/04).
- TA/Student records are restricted by role-scoped views and inference-control
  rules (module 02).
- AES-256 encryption procedures in module 05 (`sec.usp_InsertEncryptedStudentData`
  and `sec.usp_ReadDecryptedStudentData`) are implemented and tested at the SQL
  level, but are not yet exposed as GUI pages.
