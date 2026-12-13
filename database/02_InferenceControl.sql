USE SRMS;
GO
/* =====================================================================
   02 - Inference Control + TA module
   Run after createDatabase.sql and 01_RBAC.sql. Safe to run again.


   1. ENROLLMENT and TA_COURSE: which students are in which course and
      which TA is assigned to which course (the base schema has neither).
   2. Restricted views for TA / Student (fewer columns, fewer rows).
   3. Query Set Size Control (minimum group size = 3) on statistics, plus
      a complement check and cell suppression so an aggregate cannot be
      used to single out one student.
   4. An audit table of every statistics query (allowed or blocked).
   5. TA procedures limited to the TA's assigned courses.
   ===================================================================== */

/* ---------- new tables ---------- */

IF OBJECT_ID(N'dbo.ENROLLMENT', N'U') IS NULL
CREATE TABLE dbo.ENROLLMENT
(
    Student_ID INT NOT NULL REFERENCES dbo.STUDENT(Student_ID),
    Course_ID  INT NOT NULL REFERENCES dbo.COURSE(Course_ID),
    CONSTRAINT PK_ENROLLMENT PRIMARY KEY (Student_ID, Course_ID)
);
GO

IF OBJECT_ID(N'dbo.TA_COURSE', N'U') IS NULL
CREATE TABLE dbo.TA_COURSE
(
    Username  NVARCHAR(50) NOT NULL REFERENCES dbo.USERS(Username),
    Course_ID INT          NOT NULL REFERENCES dbo.COURSE(Course_ID),
    CONSTRAINT PK_TA_COURSE PRIMARY KEY (Username, Course_ID)
);
GO

IF OBJECT_ID(N'dbo.INFERENCE_AUDIT', N'U') IS NULL
CREATE TABLE dbo.INFERENCE_AUDIT
(
    Audit_ID   INT IDENTITY(1,1) PRIMARY KEY,
    Username   NVARCHAR(50)  NOT NULL,
    Course_ID  INT           NOT NULL,
    Department NVARCHAR(50)  NULL,
    Group_Size INT           NOT NULL,
    Allowed    BIT           NOT NULL,
    Reason     NVARCHAR(200) NULL,
    Logged_At  DATETIME      NOT NULL DEFAULT GETDATE()
);
GO

/* ---------- sample data (needed so groups of 3+ exist) ---------- */

INSERT INTO dbo.STUDENT (Student_ID, Full_Name, Email, Phone, DOB, Department, Clearance_Level)
SELECT v.Student_ID, v.Full_Name, v.Email, v.Phone, v.DOB, v.Department, 1
FROM (VALUES
    (1006, N'Hana Khaled',    N'hana@example.test',    N'01000000006', CAST('2004-01-25' AS DATE), N'Computer Science'),
    (1007, N'Ziad Mahmoud',   N'ziad@example.test',    N'01000000007', CAST('2003-03-30' AS DATE), N'Information Technology'),
    (1008, N'Laila Hassan',   N'laila@example.test',   N'01000000008', CAST('2004-06-12' AS DATE), N'Computer Science'),
    (1009, N'Mostafa Ibrahim',N'mostafa@example.test', N'01000000009', CAST('2003-10-05' AS DATE), N'Information Systems'),
    (1010, N'Salma Youssef',  N'salma.y@example.test', N'01000000010', CAST('2004-12-19' AS DATE), N'Information Technology')
) v (Student_ID, Full_Name, Email, Phone, DOB, Department)
WHERE NOT EXISTS (SELECT 1 FROM dbo.STUDENT s WHERE s.Student_ID = v.Student_ID);
GO

-- 3001: 8 students (CS 4, IT 2, IS 2)   3003: 4 students (CS 2, IS 1, IT 1)   3002: only 2 students
INSERT INTO dbo.ENROLLMENT (Student_ID, Course_ID)
SELECT v.Student_ID, v.Course_ID
FROM (VALUES
    (1001, 3001), (1003, 3001), (1004, 3001), (1005, 3001),
    (1006, 3001), (1007, 3001), (1008, 3001), (1009, 3001),
    (1002, 3002), (1004, 3002),
    (1001, 3003), (1003, 3003), (1005, 3003), (1010, 3003),
    (1001, 3004), (1004, 3004), (1009, 3004),
    (1003, 3005), (1005, 3005), (1010, 3005)
) v (Student_ID, Course_ID)
WHERE NOT EXISTS (SELECT 1 FROM dbo.ENROLLMENT e
                  WHERE e.Student_ID = v.Student_ID AND e.Course_ID = v.Course_ID);
GO

-- ta01 is student 1002, so it is assigned to courses it is NOT enrolled in
INSERT INTO dbo.TA_COURSE (Username, Course_ID)
SELECT v.Username, v.Course_ID
FROM (VALUES (N'ta01', 3001), (N'ta01', 3003)) v (Username, Course_ID)
WHERE EXISTS (SELECT 1 FROM dbo.USERS u WHERE u.Username = v.Username)
  AND NOT EXISTS (SELECT 1 FROM dbo.TA_COURSE t
                  WHERE t.Username = v.Username AND t.Course_ID = v.Course_ID);
GO

DECLARE @LastGrade INT = (SELECT ISNULL(MAX(Grade_ID), 4000) FROM dbo.GRADES);
INSERT INTO dbo.GRADES (Grade_ID, Student_ID, Course_ID, Grade_Value, Date_Entered)
SELECT @LastGrade + ROW_NUMBER() OVER (ORDER BY v.Course_ID, v.Student_ID),
       v.Student_ID, v.Course_ID, v.Grade, '2026-12-10 10:00:00'
FROM (VALUES
    (1003, 3001, 79.00), (1004, 3001, 85.50), (1005, 3001, 92.00), (1006, 3001, 68.75),
    (1007, 3001, 74.00), (1008, 3001, 88.00), (1009, 3001, 81.25),
    (1001, 3003, 83.00), (1005, 3003, 90.50), (1010, 3003, 71.00)
) v (Student_ID, Course_ID, Grade)
WHERE NOT EXISTS (SELECT 1 FROM dbo.GRADES g
                  WHERE g.Student_ID = v.Student_ID AND g.Course_ID = v.Course_ID);
GO

-- one attendance record for every enrolled student in 3001 and 3003 that has none yet
DECLARE @LastAttendance INT = (SELECT ISNULL(MAX(Attendance_ID), 5000) FROM dbo.ATTENDANCE);
INSERT INTO dbo.ATTENDANCE (Attendance_ID, Student_ID, Course_ID, Status, Date_Recorded)
SELECT @LastAttendance + ROW_NUMBER() OVER (ORDER BY e.Course_ID, e.Student_ID),
       e.Student_ID, e.Course_ID,
       CASE WHEN e.Student_ID % 3 = 0 THEN 0 ELSE 1 END,
       '2026-12-10 09:00:00'
FROM dbo.ENROLLMENT e
WHERE e.Course_ID IN (3001, 3003)
  AND NOT EXISTS (SELECT 1 FROM dbo.ATTENDANCE a
                  WHERE a.Student_ID = e.Student_ID AND a.Course_ID = e.Course_ID);
GO

/* ---------- restricted views ---------- */

-- TA: only students registered in the TA's courses; no phone, DOB, clearance or grades
CREATE OR ALTER VIEW dbo.vw_TA_Roster
AS
SELECT t.Username AS TA_Username,
       c.Course_ID, c.Course_Name,
       s.Student_ID, s.Full_Name, s.Email, s.Department
FROM dbo.TA_COURSE t
JOIN dbo.ENROLLMENT e ON e.Course_ID = t.Course_ID
JOIN dbo.STUDENT s    ON s.Student_ID = e.Student_ID
JOIN dbo.COURSE c     ON c.Course_ID = t.Course_ID;
GO

-- TA: attendance of registered students in the TA's courses only
CREATE OR ALTER VIEW dbo.vw_TA_Attendance
AS
SELECT t.Username AS TA_Username,
       a.Attendance_ID, a.Course_ID, a.Student_ID, s.Full_Name,
       a.Status, a.Date_Recorded
FROM dbo.TA_COURSE t
JOIN dbo.ATTENDANCE a ON a.Course_ID = t.Course_ID
JOIN dbo.ENROLLMENT e ON e.Student_ID = a.Student_ID AND e.Course_ID = a.Course_ID
JOIN dbo.STUDENT s    ON s.Student_ID = a.Student_ID;
GO

-- Student: own attendance only, no other student's ID appears
CREATE OR ALTER VIEW dbo.vw_Student_Attendance
AS
SELECT u.Username, a.Course_ID, c.Course_Name, a.Status, a.Date_Recorded
FROM dbo.USERS u
JOIN dbo.ATTENDANCE a ON a.Student_ID = u.Student_ID
JOIN dbo.COURSE c     ON c.Course_ID = a.Course_ID
WHERE u.[Role] = N'Student';
GO

-- internal: one row per enrolled student per course; never granted to any role
CREATE OR ALTER VIEW dbo.vw_Inference_StatsBase
AS
SELECT e.Course_ID, e.Student_ID, s.Department,
       DATEDIFF(DAY, s.DOB, GETDATE()) / 365.25 AS Age_Years,
       (SELECT AVG(g.Grade_Value) FROM dbo.GRADES g
        WHERE g.Student_ID = e.Student_ID AND g.Course_ID = e.Course_ID) AS Grade_Value,
       (SELECT AVG(CAST(a.Status AS DECIMAL(5,2))) * 100 FROM dbo.ATTENDANCE a
        WHERE a.Student_ID = e.Student_ID AND a.Course_ID = e.Course_ID) AS Attendance_Pct
FROM dbo.ENROLLMENT e
JOIN dbo.STUDENT s ON s.Student_ID = e.Student_ID;
GO

/* ---------- query set size control ---------- */

-- NULL = allowed, otherwise the reason it is blocked
--   rule 1: the query set must hold at least 3 students
--   rule 2: the rest of the course must be empty or also at least 3 students,
--           otherwise (whole course) - (this group) reveals 1 or 2 students
CREATE OR ALTER FUNCTION dbo.fn_Inference_Check (@SetSize INT, @CourseSize INT)
RETURNS NVARCHAR(200)
AS
BEGIN
    DECLARE @MinGroup INT = 3;
    IF @SetSize < @MinGroup
        RETURN N'the group has fewer than 3 students';
    IF @CourseSize - @SetSize > 0 AND @CourseSize - @SetSize < @MinGroup
        RETURN N'the rest of the course is fewer than 3 students, so the result could be subtracted from the course total';
    RETURN NULL;
END
GO

/* ---------- course statistics (aggregates only, never single rows) ---------- */
-- Admin / Instructor: any course. TA: assigned courses. Student: enrolled courses.
-- No MIN / MAX (they are one person's value). Each figure is also checked on its own
-- (cell suppression) because not every student has a grade or attendance record.
-- TA never receives the grade average (TA has no grade access).
CREATE OR ALTER PROCEDURE dbo.usp_Inference_CourseStats
    @Username NVARCHAR(50),
    @CourseID INT,
    @Department NVARCHAR(50) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Role NVARCHAR(20) = dbo.fn_GetRole(@Username);

    IF @Role NOT IN (N'Admin', N'Instructor', N'TA', N'Student')
        THROW 50001, 'Not allowed.', 1;

    IF @Role = N'TA' AND NOT EXISTS
        (SELECT 1 FROM dbo.TA_COURSE WHERE Username = @Username AND Course_ID = @CourseID)
        THROW 50002, 'This course is not assigned to you.', 1;

    IF @Role = N'Student' AND NOT EXISTS
        (SELECT 1 FROM dbo.ENROLLMENT e JOIN dbo.USERS u ON u.Student_ID = e.Student_ID
         WHERE u.Username = @Username AND e.Course_ID = @CourseID)
        THROW 50002, 'You are not enrolled in this course.', 1;

    IF @Department = N'' SET @Department = NULL;

    DECLARE @CourseSize INT, @SetSize INT,
            @GradedCourse INT, @GradedSet INT,
            @AttCourse INT, @AttSet INT;

    SELECT @CourseSize   = COUNT(*),
           @GradedCourse = COUNT(Grade_Value),
           @AttCourse    = COUNT(Attendance_Pct)
    FROM dbo.vw_Inference_StatsBase
    WHERE Course_ID = @CourseID;

    SELECT @SetSize   = COUNT(*),
           @GradedSet = COUNT(Grade_Value),
           @AttSet    = COUNT(Attendance_Pct)
    FROM dbo.vw_Inference_StatsBase
    WHERE Course_ID = @CourseID
      AND (@Department IS NULL OR Department = @Department);

    DECLARE @Reason NVARCHAR(200) = dbo.fn_Inference_Check(@SetSize, @CourseSize);

    INSERT INTO dbo.INFERENCE_AUDIT (Username, Course_ID, Department, Group_Size, Allowed, Reason)
    VALUES (@Username, @CourseID, @Department, @SetSize,
            CASE WHEN @Reason IS NULL THEN 1 ELSE 0 END, @Reason);

    IF @Reason IS NOT NULL
    BEGIN
        DECLARE @Message NVARCHAR(300) = N'Blocked by inference control: ' + @Reason + N'.';
        THROW 50010, @Message, 1;
    END

    SELECT @CourseID AS Course_ID,
           ISNULL(@Department, N'All departments') AS Department,
           @SetSize AS Students,
           CASE WHEN dbo.fn_Inference_Check(@AttSet, @AttCourse) IS NULL
                THEN CAST(ROUND(AVG(Attendance_Pct), 1) AS DECIMAL(5,1)) END AS Attendance_Rate,
           CAST(ROUND(AVG(Age_Years), 1) AS DECIMAL(4,1)) AS Average_Age,
           CASE WHEN @Role <> N'TA' AND dbo.fn_Inference_Check(@GradedSet, @GradedCourse) IS NULL
                THEN CAST(ROUND(AVG(Grade_Value), 2) AS DECIMAL(5,2)) END AS Average_Grade
    FROM dbo.vw_Inference_StatsBase
    WHERE Course_ID = @CourseID
      AND (@Department IS NULL OR Department = @Department);
END
GO

-- admin only: see what statistics were asked for and which were blocked
CREATE OR ALTER PROCEDURE dbo.usp_Inference_AuditList
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Admin' THROW 50001, 'Not allowed.', 1;

    SELECT Audit_ID, Username, Course_ID, Department, Group_Size, Allowed, Reason, Logged_At
    FROM dbo.INFERENCE_AUDIT
    ORDER BY Audit_ID DESC;
END
GO

/* ---------- TA procedures (assigned courses only) ---------- */

CREATE OR ALTER PROCEDURE dbo.usp_TA_Courses
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'TA' THROW 50001, 'Not allowed.', 1;

    SELECT c.Course_ID, c.Course_Name,
           (SELECT COUNT(*) FROM dbo.ENROLLMENT e WHERE e.Course_ID = c.Course_ID) AS Students
    FROM dbo.TA_COURSE t
    JOIN dbo.COURSE c ON c.Course_ID = t.Course_ID
    WHERE t.Username = @Username
    ORDER BY c.Course_ID;
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_TA_Roster
    @Username NVARCHAR(50),
    @CourseID INT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'TA' THROW 50001, 'Not allowed.', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.TA_COURSE WHERE Username = @Username AND Course_ID = @CourseID)
        THROW 50002, 'This course is not assigned to you.', 1;

    SELECT Student_ID, Full_Name, Email, Department
    FROM dbo.vw_TA_Roster
    WHERE TA_Username = @Username AND Course_ID = @CourseID
    ORDER BY Full_Name;
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_TA_Attendance_View
    @Username NVARCHAR(50),
    @CourseID INT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'TA' THROW 50001, 'Not allowed.', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.TA_COURSE WHERE Username = @Username AND Course_ID = @CourseID)
        THROW 50002, 'This course is not assigned to you.', 1;

    SELECT Attendance_ID, Student_ID, Full_Name, Status, Date_Recorded
    FROM dbo.vw_TA_Attendance
    WHERE TA_Username = @Username AND Course_ID = @CourseID
    ORDER BY Date_Recorded DESC, Full_Name;
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_TA_Attendance_Save
    @Username NVARCHAR(50),
    @StudentID INT,
    @CourseID INT,
    @Status BIT,
    @DateRecorded DATETIME = NULL
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'TA' THROW 50001, 'Not allowed.', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.TA_COURSE WHERE Username = @Username AND Course_ID = @CourseID)
        THROW 50002, 'This course is not assigned to you.', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.ENROLLMENT WHERE Student_ID = @StudentID AND Course_ID = @CourseID)
        THROW 50003, 'This student is not registered in the course.', 1;
    IF EXISTS (SELECT 1 FROM dbo.USERS WHERE Username = @Username AND Student_ID = @StudentID)
        THROW 50004, 'You cannot record your own attendance.', 1;
    IF @DateRecorded > GETDATE()
        THROW 50005, 'Attendance cannot be recorded for a future date.', 1;

    INSERT INTO dbo.ATTENDANCE (Attendance_ID, Student_ID, Course_ID, Status, Date_Recorded)
    SELECT ISNULL(MAX(Attendance_ID), 5000) + 1, @StudentID, @CourseID, @Status,
           ISNULL(@DateRecorded, GETDATE())
    FROM dbo.ATTENDANCE WITH (UPDLOCK, HOLDLOCK);
END
GO

CREATE OR ALTER PROCEDURE dbo.usp_TA_Attendance_Update
    @Username NVARCHAR(50),
    @AttendanceID INT,
    @Status BIT
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'TA' THROW 50001, 'Not allowed.', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.vw_TA_Attendance
                   WHERE TA_Username = @Username AND Attendance_ID = @AttendanceID)
        THROW 50002, 'This record is not in one of your courses.', 1;
    IF EXISTS (SELECT 1 FROM dbo.ATTENDANCE a
               JOIN dbo.USERS u ON u.Student_ID = a.Student_ID
               WHERE a.Attendance_ID = @AttendanceID AND u.Username = @Username)
        THROW 50004, 'You cannot change your own attendance.', 1;

    UPDATE dbo.ATTENDANCE SET Status = @Status WHERE Attendance_ID = @AttendanceID;
END
GO

/* ---------- Student: own attendance through the restricted view ---------- */

CREATE OR ALTER PROCEDURE dbo.usp_Student_Attendance_View
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;
    IF dbo.fn_GetRole(@Username) <> N'Student' THROW 50001, 'Not allowed.', 1;

    SELECT Course_ID, Course_Name, Status, Date_Recorded
    FROM dbo.vw_Student_Attendance
    WHERE Username = @Username
    ORDER BY Date_Recorded DESC;
END
GO

/* ---------- permissions ---------- */

DENY SELECT, INSERT, UPDATE, DELETE ON dbo.ENROLLMENT      TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.TA_COURSE       TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.INFERENCE_AUDIT TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT ON dbo.vw_TA_Roster           TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT ON dbo.vw_TA_Attendance       TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT ON dbo.vw_Student_Attendance  TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT ON dbo.vw_Inference_StatsBase TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO

GRANT EXECUTE ON dbo.usp_Inference_CourseStats TO AppAdmin, AppInstructor, AppTA, AppStudent;
GRANT EXECUTE ON dbo.usp_Inference_AuditList   TO AppAdmin;

GRANT EXECUTE ON dbo.usp_TA_Courses           TO AppTA;
GRANT EXECUTE ON dbo.usp_TA_Roster            TO AppTA;
GRANT EXECUTE ON dbo.usp_TA_Attendance_View   TO AppTA;
GRANT EXECUTE ON dbo.usp_TA_Attendance_Save   TO AppTA;
GRANT EXECUTE ON dbo.usp_TA_Attendance_Update TO AppTA;

GRANT EXECUTE ON dbo.usp_Student_Attendance_View TO AppStudent;

-- the generic attendance procedures let a TA reach ANY course;
-- the TA must use the course-scoped procedures above instead
REVOKE EXECUTE ON dbo.usp_Attendance_View FROM AppTA;
REVOKE EXECUTE ON dbo.usp_Attendance_Save FROM AppTA;
GO
