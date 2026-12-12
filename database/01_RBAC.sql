USE SRMS;
GO

/* ---------- roles ---------- */
-- the App prefix is needed because every database already has a built-in "guest" user
CREATE ROLE AppAdmin;
CREATE ROLE AppInstructor;
CREATE ROLE AppTA;
CREATE ROLE AppStudent;
CREATE ROLE AppGuest;
GO

-- one database user per role, the app switches to it after login (EXECUTE AS)
CREATE USER AdminUser WITHOUT LOGIN;
CREATE USER InstructorUser WITHOUT LOGIN;
CREATE USER TAUser WITHOUT LOGIN;
CREATE USER StudentUser WITHOUT LOGIN;
CREATE USER GuestUser WITHOUT LOGIN;

-- the account the app logs in with before it switches to a role user
CREATE USER AppUser WITHOUT LOGIN;
GO

ALTER ROLE AppAdmin      ADD MEMBER AdminUser;
ALTER ROLE AppInstructor ADD MEMBER InstructorUser;
ALTER ROLE AppTA         ADD MEMBER TAUser;
ALTER ROLE AppStudent    ADD MEMBER StudentUser;
ALTER ROLE AppGuest      ADD MEMBER GuestUser;

GRANT IMPERSONATE ON USER::AdminUser      TO AppUser;
GRANT IMPERSONATE ON USER::InstructorUser TO AppUser;
GRANT IMPERSONATE ON USER::TAUser         TO AppUser;
GRANT IMPERSONATE ON USER::StudentUser    TO AppUser;
GRANT IMPERSONATE ON USER::GuestUser      TO AppUser;
GO

/* ---------- link a login to its own profile ---------- */
-- the schema has no link between USERS and STUDENT / INSTRUCTOR,
-- so "view own profile" and "own attendance" need these two columns
ALTER TABLE dbo.USERS ADD Student_ID INT NULL REFERENCES dbo.STUDENT(Student_ID);
ALTER TABLE dbo.USERS ADD Instructor_ID INT NULL REFERENCES dbo.INSTRUCTOR(Instructor_ID);
GO

UPDATE dbo.USERS SET Student_ID = 1001 WHERE Username = 'student01';
UPDATE dbo.USERS SET Student_ID = 1002 WHERE Username = 'ta01';  
UPDATE dbo.USERS SET Instructor_ID = 2001 WHERE Username = 'instructor01';
GO


DENY SELECT, INSERT, UPDATE, DELETE ON dbo.STUDENT       TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.INSTRUCTOR    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.COURSE        TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.GRADES        TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.ATTENDANCE    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.USERS         TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO

/* ---------- helper: the role of a user, empty text if the user does not exist ---------- */
CREATE OR ALTER FUNCTION dbo.fn_GetRole (@Username NVARCHAR(50))
RETURNS NVARCHAR(20)
AS
BEGIN
    RETURN ISNULL((SELECT [Role] FROM dbo.USERS WHERE Username = @Username), N'');
END
GO

/* ---------- login ---------- */
-- the app checks the password hash itself, then uses the role to switch to the right database user
CREATE OR ALTER PROCEDURE dbo.usp_Core_GetLogin
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    SELECT Username, [Password], [Role], Clearance_Level
    FROM dbo.USERS
    WHERE Username = @Username;
END
GO

/* ---------- manage users (admin) ---------- */

CREATE OR ALTER PROCEDURE dbo.usp_User_Create
    @Username NVARCHAR(50),          -- the admin who is calling
    @NewUsername NVARCHAR(50),
    @PasswordHash VARBINARY(512),
    @NewRole NVARCHAR(20),
    @Level INT,
    @StudentID INT = NULL,
    @InstructorID INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Admin' THROW 50001, 'Not allowed.', 1;

    INSERT INTO dbo.USERS (Username, [Password], [Role], Clearance_Level, Student_ID, Instructor_ID)
    VALUES (@NewUsername, @PasswordHash, @NewRole, @Level, @StudentID, @InstructorID);
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_User_List
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Admin' THROW 50001, 'Not allowed.', 1;

    SELECT Username, [Role], Clearance_Level, Student_ID, Instructor_ID
    FROM dbo.USERS;
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_User_SetRole
    @Username NVARCHAR(50),          -- the admin who is calling
    @TargetUsername NVARCHAR(50),
    @NewRole NVARCHAR(20)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Admin' THROW 50001, 'Not allowed.', 1;

    UPDATE dbo.USERS SET [Role] = @NewRole WHERE Username = @TargetUsername;
END
GO

/* ---------- own profile ---------- */

CREATE OR ALTER PROCEDURE dbo.usp_Profile_View
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Role NVARCHAR(20) = dbo.fn_GetRole(@Username);

    IF @Role = N'Admin'
    BEGIN
        -- there is no admin profile table, so show the account
        SELECT Username, [Role], Clearance_Level FROM dbo.USERS WHERE Username = @Username;
    END
    ELSE IF @Role = N'Instructor'
    BEGIN
        SELECT i.Instructor_ID, i.Full_Name, i.Email, i.Clearance_Level
        FROM dbo.INSTRUCTOR i
        JOIN dbo.USERS u ON u.Instructor_ID = i.Instructor_ID
        WHERE u.Username = @Username;
    END
    ELSE IF @Role IN (N'TA', N'Student')
    BEGIN
        SELECT s.Student_ID, s.Full_Name, s.Email, s.Phone, s.DOB, s.Department
        FROM dbo.STUDENT s
        JOIN dbo.USERS u ON u.Student_ID = s.Student_ID
        WHERE u.Username = @Username;
    END
    ELSE
    BEGIN
        THROW 50001, 'Not allowed.', 1;
    END
END
GO

-- instructor and TA only, as in the matrix
CREATE OR ALTER PROCEDURE dbo.usp_Profile_Edit
    @Username NVARCHAR(50),
    @FullName NVARCHAR(100),
    @Email NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Role NVARCHAR(20) = dbo.fn_GetRole(@Username);

    IF @Role = N'Instructor'
    BEGIN
        UPDATE i
        SET i.Full_Name = @FullName, i.Email = @Email
        FROM dbo.INSTRUCTOR i
        JOIN dbo.USERS u ON u.Instructor_ID = i.Instructor_ID
        WHERE u.Username = @Username;
    END
    ELSE IF @Role = N'TA'
    BEGIN
        UPDATE s
        SET s.Full_Name = @FullName, s.Email = @Email
        FROM dbo.STUDENT s
        JOIN dbo.USERS u ON u.Student_ID = s.Student_ID
        WHERE u.Username = @Username;
    END
    ELSE
    BEGIN
        THROW 50001, 'Not allowed.', 1;
    END
END
GO

/* ---------- grades ---------- */

CREATE OR ALTER PROCEDURE dbo.usp_Grades_View
    @Username NVARCHAR(50),
    @CourseID INT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) NOT IN (N'Admin', N'Instructor') THROW 50001, 'Not allowed.', 1;

    SELECT Grade_ID, Student_ID, Course_ID, Grade_Value, Date_Entered
    FROM dbo.GRADES
    WHERE Course_ID = @CourseID;
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_Grades_Save
    @Username NVARCHAR(50),
    @StudentID INT,
    @CourseID INT,
    @Grade DECIMAL(5,2)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) NOT IN (N'Admin', N'Instructor') THROW 50001, 'Not allowed.', 1;

    IF EXISTS (SELECT 1 FROM dbo.GRADES WHERE Student_ID = @StudentID AND Course_ID = @CourseID)
    BEGIN
        UPDATE dbo.GRADES
        SET Grade_Value = @Grade, Date_Entered = GETDATE()
        WHERE Student_ID = @StudentID AND Course_ID = @CourseID;
    END
    ELSE
    BEGIN
        INSERT INTO dbo.GRADES (Grade_ID, Student_ID, Course_ID, Grade_Value, Date_Entered)
        SELECT ISNULL(MAX(Grade_ID), 4000) + 1, @StudentID, @CourseID, @Grade, GETDATE()
        FROM dbo.GRADES;
    END
END
GO

/* ---------- attendance ---------- */

-- admin, instructor and TA see a course, a student sees only their own rows
CREATE OR ALTER PROCEDURE dbo.usp_Attendance_View
    @Username NVARCHAR(50),
    @CourseID INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Role NVARCHAR(20) = dbo.fn_GetRole(@Username);

    IF @Role IN (N'Admin', N'Instructor', N'TA')
    BEGIN
        SELECT Attendance_ID, Student_ID, Course_ID, Status, Date_Recorded
        FROM dbo.ATTENDANCE
        WHERE Course_ID = @CourseID;
    END
    ELSE IF @Role = N'Student'
    BEGIN
        SELECT a.Attendance_ID, a.Course_ID, a.Status, a.Date_Recorded
        FROM dbo.ATTENDANCE a
        JOIN dbo.USERS u ON u.Student_ID = a.Student_ID
        WHERE u.Username = @Username;
    END
    ELSE
    BEGIN
        THROW 50001, 'Not allowed.', 1;
    END
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_Attendance_Save
    @Username NVARCHAR(50),
    @StudentID INT,
    @CourseID INT,
    @Status BIT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) NOT IN (N'Admin', N'Instructor', N'TA')
        THROW 50001, 'Not allowed.', 1;

    INSERT INTO dbo.ATTENDANCE (Attendance_ID, Student_ID, Course_ID, Status, Date_Recorded)
    SELECT ISNULL(MAX(Attendance_ID), 5000) + 1, @StudentID, @CourseID, @Status, GETDATE()
    FROM dbo.ATTENDANCE;
END
GO

/* ---------- public course info ---------- */

CREATE OR ALTER PROCEDURE dbo.usp_Course_ViewPublic
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) = N'' THROW 50001, 'Not allowed.', 1;

    SELECT Course_ID, Course_Name, Public_Info FROM dbo.COURSE;
END
GO

/* ---------- GRANT: which role may run which procedure ---------- */

GRANT EXECUTE ON dbo.usp_Core_GetLogin TO AppUser;

GRANT EXECUTE ON dbo.usp_User_Create  TO AppAdmin;
GRANT EXECUTE ON dbo.usp_User_List    TO AppAdmin;
GRANT EXECUTE ON dbo.usp_User_SetRole TO AppAdmin;

GRANT EXECUTE ON dbo.usp_Profile_View TO AppAdmin, AppInstructor, AppTA, AppStudent;
GRANT EXECUTE ON dbo.usp_Profile_Edit TO AppInstructor, AppTA;

GRANT EXECUTE ON dbo.usp_Grades_View TO AppAdmin, AppInstructor;
GRANT EXECUTE ON dbo.usp_Grades_Save TO AppAdmin, AppInstructor;

GRANT EXECUTE ON dbo.usp_Attendance_View TO AppAdmin, AppInstructor, AppTA, AppStudent;
GRANT EXECUTE ON dbo.usp_Attendance_Save TO AppAdmin, AppInstructor, AppTA;

GRANT EXECUTE ON dbo.usp_Course_ViewPublic TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO