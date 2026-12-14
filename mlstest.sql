USE SRMS;
GO
-- run after 03, one block at a time. Everything is inside a transaction that is rolled back.
-- 1. Instructor (clearance 2)
EXECUTE AS USER = 'InstructorUser';
GO
EXEC dbo.usp_Grades_View 'instructor01', 3001;               -- works (2 reads 2)
GO
BEGIN TRAN;
EXEC dbo.usp_Grades_Save 'instructor01', 1001, 3001, 90;     -- works (2 writes 2)
ROLLBACK;
GO
EXEC dbo.usp_Attendance_Save 'instructor01', 1001, 3001, 1;  -- should FAIL, no write down
GO
REVERT;
GO
-- 2. TA (clearance 1)
EXECUTE AS USER = 'TAUser';
GO
EXEC dbo.usp_Grades_View 'ta01', 3001;                       -- should FAIL
GO
EXEC dbo.usp_Grades_View 'instructor01', 3001;               -- should FAIL, spoofed name
GO
SELECT * FROM dbo.vw_MLS_Secret;                             -- should FAIL
GO
REVERT;
GO
-- 3. No read up: lower the instructor to 1
UPDATE dbo.USERS SET Clearance_Level = 1 WHERE Username = 'instructor01';
EXECUTE AS USER = 'InstructorUser';
GO
EXEC dbo.usp_Grades_View 'instructor01', 3001;               -- should FAIL, no read up
GO
REVERT;
UPDATE dbo.USERS SET Clearance_Level = 2 WHERE Username = 'instructor01';
GO
-- 4. Guest (clearance 0)
EXECUTE AS USER = 'GuestUser';
GO
SELECT * FROM dbo.vw_MLS_Unclassified;                       -- works
GO
SELECT * FROM dbo.vw_MLS_Confidential;                       -- should FAIL
GO
REVERT;
GO
