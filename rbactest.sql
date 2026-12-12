USE SRMS;
GO
-- run after the schema script and rbac.sql, one block at a time
-- lines marked "should FAIL" are supposed to give an error
-- two layers are tested: the SQL role (EXECUTE / DENY) and the role check inside the procedure

-- 1. student
EXECUTE AS USER = 'StudentUser';
GO
EXEC dbo.usp_Profile_View @Username = 'student01';              -- works, student 1001
GO
EXEC dbo.usp_Attendance_View @Username = 'student01';           -- works, own rows only
GO
EXEC dbo.usp_Course_ViewPublic @Username = 'student01';         -- works
GO
EXEC dbo.usp_Profile_Edit @Username = 'student01', @FullName = N'X', @Email = N'x@x.test';   -- should FAIL
GO
EXEC dbo.usp_Grades_View @Username = 'student01', @CourseID = 3001;   -- should FAIL
GO
SELECT * FROM dbo.GRADES;                                       -- should FAIL, direct access denied
GO
EXEC dbo.usp_User_List @Username = 'student01';                 -- should FAIL, admin only
GO
REVERT;
GO

-- 2. TA
EXECUTE AS USER = 'TAUser';
GO
EXEC dbo.usp_Profile_View @Username = 'ta01';                   -- works
GO
EXEC dbo.usp_Profile_Edit @Username = 'ta01', @FullName = N'Mariam Samir', @Email = N'mariam.new@example.test';   -- works
GO
EXEC dbo.usp_Attendance_View @Username = 'ta01', @CourseID = 3001;    -- works
GO
EXEC dbo.usp_Attendance_Save @Username = 'ta01', @StudentID = 1001, @CourseID = 3001, @Status = 1;   -- works
GO
EXEC dbo.usp_Grades_View @Username = 'ta01', @CourseID = 3001;  -- should FAIL
GO
-- second layer: the TA database user may run this procedure, but student01 is not allowed to
EXEC dbo.usp_Attendance_Save @Username = 'student01', @StudentID = 1001, @CourseID = 3001, @Status = 1;   -- should FAIL
GO
REVERT;
GO

-- 3. instructor
EXECUTE AS USER = 'InstructorUser';
GO
EXEC dbo.usp_Grades_Save @Username = 'instructor01', @StudentID = 1001, @CourseID = 3001, @Grade = 90.00;   -- works
GO
EXEC dbo.usp_Grades_View @Username = 'instructor01', @CourseID = 3001;   -- works
GO
EXEC dbo.usp_Attendance_View @Username = 'instructor01', @CourseID = 3002;   -- works
GO
EXEC dbo.usp_User_List @Username = 'instructor01';              -- should FAIL, admin only
GO
REVERT;
GO

-- 4. guest, then REVOKE
EXECUTE AS USER = 'GuestUser';
GO
EXEC dbo.usp_Course_ViewPublic @Username = 'guest01';           -- works
GO
EXEC dbo.usp_Profile_View @Username = 'guest01';                -- should FAIL
GO
REVERT;
REVOKE EXECUTE ON dbo.usp_Course_ViewPublic FROM AppGuest;
EXECUTE AS USER = 'GuestUser';
GO
EXEC dbo.usp_Course_ViewPublic @Username = 'guest01';           -- should FAIL after REVOKE
GO
REVERT;
GRANT EXECUTE ON dbo.usp_Course_ViewPublic TO AppGuest;
GO

-- 5. admin
EXECUTE AS USER = 'AdminUser';
GO
EXEC dbo.usp_User_List @Username = 'admin01';                   -- works
GO
EXEC dbo.usp_User_Create @Username = 'admin01', @NewUsername = 'newuser01', @PasswordHash = 0xAA,
     @NewRole = N'Student', @Level = 1;                         -- works
GO
EXEC dbo.usp_User_SetRole @Username = 'admin01', @TargetUsername = 'student01', @NewRole = N'TA';   -- works
GO
EXEC dbo.usp_Grades_Save @Username = 'admin01', @StudentID = 1002, @CourseID = 3002, @Grade = 93.00;   -- works
GO
SELECT * FROM dbo.USERS;                                        -- should FAIL, direct access denied
GO
REVERT;
GO
-- newuser01 exists, student01 is now TA
SELECT Username, [Role] FROM dbo.USERS WHERE Username IN ('newuser01', 'student01');
GO

REVERT