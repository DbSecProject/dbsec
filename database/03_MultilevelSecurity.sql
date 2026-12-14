USE SRMS;
GO
/* 03 - Multilevel Security (Bell-LaPadula) + Instructor procedures.
   Run after createDatabase.sql, 01_RBAC.sql, 02_InferenceControl.sql. Safe to run again.
   Levels: 0 Unclassified, 1 Confidential, 2 Secret, 3 Top Secret.
   Running 01 again overwrites parts of this file, so run 03 after it. */

IF OBJECT_ID(N'dbo.DATA_CLASSIFICATION', N'U') IS NULL
CREATE TABLE dbo.DATA_CLASSIFICATION
(
    Object_Name NVARCHAR(50) PRIMARY KEY,
    [Level]     INT NOT NULL CHECK ([Level] BETWEEN 0 AND 3)
);
GO
INSERT INTO dbo.DATA_CLASSIFICATION (Object_Name, [Level])
SELECT v.n, v.l
FROM (VALUES (N'COURSE_PUBLIC', 0), (N'STUDENT', 1), (N'ATTENDANCE', 1), (N'GRADES', 2)) v(n, l)
WHERE NOT EXISTS (SELECT 1 FROM dbo.DATA_CLASSIFICATION d WHERE d.Object_Name = v.n);
GO
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.DATA_CLASSIFICATION
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO

/* A username counts only if its role matches the current database role.
   This stops e.g. StudentUser passing @Username = 'instructor01' (all procedures use this). */
CREATE OR ALTER FUNCTION dbo.fn_GetRole (@Username NVARCHAR(50))
RETURNS NVARCHAR(20)
AS
BEGIN
    RETURN ISNULL((SELECT [Role] FROM dbo.USERS
                   WHERE Username = @Username AND IS_ROLEMEMBER(N'App' + [Role]) = 1), N'');
END
GO

/* @Action: 'R' = read (no read up), 'W' = write (no write down) */
CREATE OR ALTER PROCEDURE dbo.usp_MLS_Check
    @Username NVARCHAR(50), @Object NVARCHAR(50), @Action CHAR(1)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Subject INT = (SELECT Clearance_Level FROM dbo.USERS
                            WHERE Username = @Username AND dbo.fn_GetRole(@Username) <> N'');
    DECLARE @Level INT = (SELECT [Level] FROM dbo.DATA_CLASSIFICATION WHERE Object_Name = @Object);

    -- fail closed: unknown user or unclassified object is refused
    IF @Subject IS NULL OR @Level IS NULL THROW 50001, 'Not allowed.', 1;
    IF @Action = 'R' AND @Subject < @Level
        THROW 50020, 'MLS: no read up. Your clearance is too low for this data.', 1;
    IF @Action = 'W' AND @Subject > @Level
        THROW 50021, 'MLS: no write down. Your clearance is above this data level.', 1;
END
GO

/* ---------- views by classification level (reached through procedures) ---------- */
CREATE OR ALTER VIEW dbo.vw_MLS_Unclassified AS
    SELECT Course_ID, Course_Name, Public_Info FROM dbo.COURSE;
GO
CREATE OR ALTER VIEW dbo.vw_MLS_Confidential AS
    SELECT a.Attendance_ID, a.Course_ID, a.Student_ID, s.Full_Name, a.Status, a.Date_Recorded
    FROM dbo.ATTENDANCE a JOIN dbo.STUDENT s ON s.Student_ID = a.Student_ID;
GO
CREATE OR ALTER VIEW dbo.vw_MLS_Secret AS
    SELECT Grade_ID, Student_ID, Course_ID, Grade_Value, Date_Entered FROM dbo.GRADES;
GO
GRANT SELECT ON dbo.vw_MLS_Unclassified TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT ON dbo.vw_MLS_Confidential TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT ON dbo.vw_MLS_Secret       TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO

/* ---------- grades and attendance, now with clearance checks ---------- */
CREATE OR ALTER PROCEDURE dbo.usp_Grades_View
    @Username NVARCHAR(50), @CourseID INT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) NOT IN (N'Admin', N'Instructor') THROW 50001, 'Not allowed.', 1;
    EXEC dbo.usp_MLS_Check @Username, N'GRADES', 'R';
    SELECT * FROM dbo.vw_MLS_Secret WHERE Course_ID = @CourseID;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Grades_Save
    @Username NVARCHAR(50), @StudentID INT, @CourseID INT, @Grade DECIMAL(5,2)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF dbo.fn_GetRole(@Username) NOT IN (N'Admin', N'Instructor') THROW 50001, 'Not allowed.', 1;
    EXEC dbo.usp_MLS_Check @Username, N'GRADES', 'W';
    IF @Grade IS NULL OR @Grade < 0 OR @Grade > 100 THROW 50023, 'Grade must be between 0 and 100.', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.ENROLLMENT WHERE Student_ID = @StudentID AND Course_ID = @CourseID)
        THROW 50003, 'This student is not registered in the course.', 1;

    BEGIN TRANSACTION;
    UPDATE dbo.GRADES WITH (UPDLOCK, HOLDLOCK)
    SET Grade_Value = @Grade, Date_Entered = GETDATE()
    WHERE Student_ID = @StudentID AND Course_ID = @CourseID;

    IF @@ROWCOUNT = 0
        INSERT INTO dbo.GRADES (Grade_ID, Student_ID, Course_ID, Grade_Value, Date_Entered)
        SELECT ISNULL(MAX(Grade_ID), 4000) + 1, @StudentID, @CourseID, @Grade, GETDATE()
        FROM dbo.GRADES WITH (UPDLOCK, HOLDLOCK);
    COMMIT;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Attendance_View
    @Username NVARCHAR(50), @CourseID INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Role NVARCHAR(20) = dbo.fn_GetRole(@Username);
    IF @Role NOT IN (N'Admin', N'Instructor', N'TA', N'Student') THROW 50001, 'Not allowed.', 1;
    EXEC dbo.usp_MLS_Check @Username, N'ATTENDANCE', 'R';

    IF @Role = N'Student'
        SELECT a.Attendance_ID, a.Course_ID, a.Status, a.Date_Recorded
        FROM dbo.ATTENDANCE a JOIN dbo.USERS u ON u.Student_ID = a.Student_ID
        WHERE u.Username = @Username;
    ELSE
        SELECT Attendance_ID, Student_ID, Course_ID, Status, Date_Recorded, Full_Name
        FROM dbo.vw_MLS_Confidential WHERE Course_ID = @CourseID
        ORDER BY Date_Recorded DESC, Full_Name;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Attendance_Save
    @Username NVARCHAR(50), @StudentID INT, @CourseID INT, @Status BIT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) NOT IN (N'Admin', N'Instructor', N'TA') THROW 50001, 'Not allowed.', 1;
    EXEC dbo.usp_MLS_Check @Username, N'ATTENDANCE', 'W';
    INSERT INTO dbo.ATTENDANCE (Attendance_ID, Student_ID, Course_ID, Status, Date_Recorded)
    SELECT ISNULL(MAX(Attendance_ID), 5000) + 1, @StudentID, @CourseID, @Status, GETDATE()
    FROM dbo.ATTENDANCE WITH (UPDLOCK, HOLDLOCK);
END
GO

/* ---------- instructor dashboard ---------- */
CREATE OR ALTER PROCEDURE dbo.usp_Instructor_Courses
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Instructor' THROW 50001, 'Not allowed.', 1;
    SELECT Course_ID, Course_Name FROM dbo.vw_MLS_Unclassified ORDER BY Course_ID;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Instructor_Gradebook
    @Username NVARCHAR(50), @CourseID INT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Instructor' THROW 50001, 'Not allowed.', 1;
    EXEC dbo.usp_MLS_Check @Username, N'STUDENT', 'R';
    EXEC dbo.usp_MLS_Check @Username, N'GRADES', 'R';
    SELECT s.Student_ID, s.Full_Name, s.Department, g.Grade_Value, g.Date_Entered
    FROM dbo.ENROLLMENT e
    JOIN dbo.STUDENT s ON s.Student_ID = e.Student_ID
    LEFT JOIN dbo.vw_MLS_Secret g ON g.Student_ID = e.Student_ID AND g.Course_ID = e.Course_ID
    WHERE e.Course_ID = @CourseID
    ORDER BY s.Full_Name;
END
GO
GRANT EXECUTE ON dbo.usp_Instructor_Courses   TO AppInstructor;
GRANT EXECUTE ON dbo.usp_Instructor_Gradebook TO AppInstructor;
GO
