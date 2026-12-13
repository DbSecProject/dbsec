USE SRMS;
GO
-- run after database/02_InferenceControl.sql, one block at a time
-- lines marked "should FAIL" are supposed to give an error

-- 1. Query Set Size Control (minimum group = 3)
EXECUTE AS USER = 'InstructorUser';
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'instructor01', @CourseID = 3001;                                   -- works, 8 students
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'instructor01', @CourseID = 3001, @Department = N'Computer Science';  -- works, 4 in group, 4 left
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'instructor01', @CourseID = 3001, @Department = N'Information Systems'; -- should FAIL, group of 2
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'instructor01', @CourseID = 3002;                                   -- should FAIL, course has 2 students
GO
-- complement attack: 3003 has 4 students, a group of 3 would leave 1 student to be subtracted
EXEC dbo.usp_Inference_CourseStats @Username = 'instructor01', @CourseID = 3003;                                   -- works, 4 students
GO
REVERT;
GO

-- 2. TA: restricted views, assigned courses only, no grades
EXECUTE AS USER = 'TAUser';
GO
EXEC dbo.usp_TA_Courses @Username = 'ta01';                                     -- works, 3001 and 3003
GO
EXEC dbo.usp_TA_Roster @Username = 'ta01', @CourseID = 3001;                    -- works, no phone / DOB columns
GO
EXEC dbo.usp_TA_Roster @Username = 'ta01', @CourseID = 3002;                    -- should FAIL, not assigned
GO
EXEC dbo.usp_TA_Attendance_View @Username = 'ta01', @CourseID = 3003;           -- works
GO
EXEC dbo.usp_TA_Attendance_Save @Username = 'ta01', @StudentID = 1003, @CourseID = 3001, @Status = 1;   -- works
GO
EXEC dbo.usp_TA_Attendance_Save @Username = 'ta01', @StudentID = 1002, @CourseID = 3001, @Status = 1;   -- should FAIL, not registered (and is the TA)
GO
EXEC dbo.usp_TA_Attendance_Save @Username = 'ta01', @StudentID = 1002, @CourseID = 3002, @Status = 1;   -- should FAIL, not assigned
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'ta01', @CourseID = 3001;        -- works, Average_Grade is NULL for a TA
GO
EXEC dbo.usp_Attendance_View @Username = 'ta01', @CourseID = 3002;              -- should FAIL, generic procedure revoked from TA
GO
SELECT * FROM dbo.vw_TA_Roster;                                                 -- should FAIL, direct access denied
GO
SELECT * FROM dbo.ENROLLMENT;                                                   -- should FAIL, direct access denied
GO
REVERT;
GO

-- 3. Student: own attendance view, statistics only for own courses
EXECUTE AS USER = 'StudentUser';
GO
EXEC dbo.usp_Student_Attendance_View @Username = 'student01';                   -- works, own rows only
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'student01', @CourseID = 3001;   -- works, class average without single grades
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'student01', @CourseID = 3005;   -- should FAIL, not enrolled
GO
REVERT;
GO

-- 4. Guest gets no statistics
EXECUTE AS USER = 'GuestUser';
GO
EXEC dbo.usp_Inference_CourseStats @Username = 'guest01', @CourseID = 3001;     -- should FAIL
GO
REVERT;
GO

-- 5. Admin: audit of every statistics query, allowed and blocked
EXECUTE AS USER = 'AdminUser';
GO
EXEC dbo.usp_Inference_AuditList @Username = 'admin01';                         -- works
GO
REVERT;
GO
