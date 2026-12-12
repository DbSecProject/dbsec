USE master;
GO

IF DB_ID(N'SRMS') IS NULL
    CREATE DATABASE SRMS;
GO

USE SRMS;
GO

/* ---------- keys for the encryption module ---------- */
-- the AES key itself is created by the encryption module, using this certificate
IF NOT EXISTS (SELECT 1 FROM sys.symmetric_keys WHERE name = '##MS_DatabaseMasterKey##')
    CREATE MASTER KEY ENCRYPTION BY PASSWORD = 'P@ssword123';
GO

IF NOT EXISTS (SELECT 1 FROM sys.certificates WHERE name = 'SRMS_Cert')
    CREATE CERTIFICATE SRMS_Cert WITH SUBJECT = 'SRMS data protection';
GO

/* ---------- tables ---------- */

CREATE TABLE STUDENT
(
    Student_ID INT PRIMARY KEY,
    Full_Name NVARCHAR(100) NOT NULL,
    Email NVARCHAR(100) NOT NULL,
    Phone NVARCHAR(20) NOT NULL,
    DOB DATE NOT NULL,
    Department NVARCHAR(50) NOT NULL,
    Clearance_Level INT NOT NULL
);
GO

CREATE TABLE INSTRUCTOR
(
    Instructor_ID INT PRIMARY KEY,
    Full_Name NVARCHAR(100) NOT NULL,
    Email NVARCHAR(100) NOT NULL,
    Clearance_Level INT NOT NULL
);
GO

CREATE TABLE COURSE
(
    Course_ID INT PRIMARY KEY,
    Course_Name NVARCHAR(100) NOT NULL,
    Description NVARCHAR(MAX),
    Public_Info NVARCHAR(MAX)
);
GO

CREATE TABLE GRADES
(
    Grade_ID INT PRIMARY KEY,
    Student_ID INT NOT NULL,
    Course_ID INT NOT NULL,
    Grade_Value DECIMAL(5,2) NOT NULL,
    Date_Entered DATETIME NOT NULL,

    CONSTRAINT FK_GRADES_STUDENT
        FOREIGN KEY (Student_ID)
        REFERENCES STUDENT(Student_ID),

    CONSTRAINT FK_GRADES_COURSE
        FOREIGN KEY (Course_ID)
        REFERENCES COURSE(Course_ID)
);
GO

CREATE TABLE ATTENDANCE
(
    Attendance_ID INT PRIMARY KEY,
    Student_ID INT NOT NULL,
    Course_ID INT NOT NULL,
    Status BIT NOT NULL,
    Date_Recorded DATETIME NOT NULL,

    CONSTRAINT FK_ATTENDANCE_STUDENT
        FOREIGN KEY (Student_ID)
        REFERENCES STUDENT(Student_ID),

    CONSTRAINT FK_ATTENDANCE_COURSE
        FOREIGN KEY (Course_ID)
        REFERENCES COURSE(Course_ID)
);
GO

CREATE TABLE USERS
(
    Username NVARCHAR(50) PRIMARY KEY,
    [Password] VARBINARY(512) NOT NULL,
    [Role] NVARCHAR(20) NOT NULL,
    Clearance_Level INT NOT NULL,

    CONSTRAINT CK_USERS_ROLE
        CHECK ([Role] IN
        (N'Admin', N'Instructor', N'TA', N'Student', N'Guest'))
);
GO

CREATE TABLE ROLE_REQUESTS
(
    Request_ID INT PRIMARY KEY,
    Username NVARCHAR(50) NOT NULL,
    Current_Role NVARCHAR(20) NOT NULL,
    Requested_Role NVARCHAR(20) NOT NULL,
    Reason NVARCHAR(500) NOT NULL,
    Comments NVARCHAR(500),
    Status NVARCHAR(20) NOT NULL,
    Submitted_At DATETIME NOT NULL,

    CONSTRAINT FK_ROLE_REQUESTS_USERS
        FOREIGN KEY (Username)
        REFERENCES USERS(Username),

    CONSTRAINT CK_ROLE_REQUESTS_STATUS
        CHECK (Status IN
        (N'Pending', N'Approved', N'Denied'))
);
GO

/* ---------- sample data ---------- */

INSERT INTO STUDENT
VALUES
(1001, N'Youssef Adel', N'youssef@example.test', N'01000000001', '2004-02-14', N'Computer Science', 1),
(1002, N'Mariam Samir', N'mariam@example.test', N'01000000002', '2003-07-21', N'Information Systems', 1),
(1003, N'Omar Hany', N'omar@example.test', N'01000000003', '2004-11-03', N'Computer Science', 1),
(1004, N'Nour Ahmed', N'nour@example.test', N'01000000004', '2003-05-17', N'Information Technology', 1),
(1005, N'Farida Mostafa', N'farida@example.test', N'01000000005', '2004-09-09', N'Information Systems', 1);
GO

INSERT INTO INSTRUCTOR
VALUES
(2001, N'Dr. Hossam Nabil', N'hossam@example.test', 2),
(2002, N'Dr. Salma Tarek', N'salma@example.test', 2),
(2003, N'Dr. Karim Wael', N'karim@example.test', 2),
(2004, N'Dr. Dina Ashraf', N'dina@example.test', 2),
(2005, N'Dr. Amr Fathy', N'amr@example.test', 2);
GO

INSERT INTO COURSE
VALUES
(3001, N'Database Security', N'Database security and access control.', N'Introduction to database security.'),
(3002, N'Database Systems', N'Relational databases and SQL.', N'Introduction to database systems.'),
(3003, N'Computer Networks', N'Network architecture and protocols.', N'Introduction to computer networks.'),
(3004, N'Software Engineering', N'Software design and testing.', N'Introduction to software engineering.'),
(3005, N'Operating Systems', N'Processes, memory and scheduling.', N'Introduction to operating systems.');
GO

INSERT INTO USERS
VALUES
(N'admin01',       0x0102030405060708, N'Admin',      3),
(N'instructor01',  0x1112131415161718, N'Instructor', 2),
(N'ta01',          0x2122232425262728, N'TA',         1),
(N'student01',     0x3132333435363738, N'Student',    1),
(N'guest01',       0x4142434445464748, N'Guest',      0);
GO

INSERT INTO GRADES
VALUES
(4001, 1001, 3001, 88.50, '2026-12-01 10:00:00'),
(4002, 1002, 3002, 91.00, '2026-12-02 10:00:00'),
(4003, 1003, 3003, 76.25, '2026-12-03 10:00:00'),
(4004, 1004, 3004, 84.00, '2026-12-04 10:00:00'),
(4005, 1005, 3005, 95.75, '2026-12-05 10:00:00');
GO

INSERT INTO ATTENDANCE
VALUES
(5001, 1001, 3001, 1, '2026-12-01 09:00:00'),
(5002, 1002, 3002, 1, '2026-12-02 09:00:00'),
(5003, 1003, 3003, 0, '2026-12-03 09:00:00'),
(5004, 1004, 3004, 1, '2026-12-04 09:00:00'),
(5005, 1005, 3005, 1, '2026-12-05 09:00:00');
GO

INSERT INTO ROLE_REQUESTS
VALUES
(6001, N'student01', N'Student', N'TA',
 N'I would like to assist in lab sessions.',
 N'Demo request.', N'Pending', '2026-12-06 12:00:00'),

(6002, N'ta01', N'TA', N'Instructor',
 N'I would like to apply for an instructor role.',
 N'Demo request.', N'Pending', '2026-12-06 12:30:00'),

(6003, N'student01', N'Student', N'TA',
 N'I have relevant course experience.',
 NULL, N'Approved', '2026-12-07 09:00:00'),

(6004, N'ta01', N'TA', N'Instructor',
 N'I have completed the required training.',
 NULL, N'Denied', '2026-12-07 10:00:00'),

(6005, N'student01', N'Student', N'TA',
 N'I want to support other students.',
 NULL, N'Pending', '2026-12-08 11:00:00');
GO

SELECT 'STUDENT' AS Table_Name, COUNT(*) AS Total_Rows FROM STUDENT
UNION ALL
SELECT 'INSTRUCTOR', COUNT(*) FROM INSTRUCTOR
UNION ALL
SELECT 'COURSE', COUNT(*) FROM COURSE
UNION ALL
SELECT 'GRADES', COUNT(*) FROM GRADES
UNION ALL
SELECT 'ATTENDANCE', COUNT(*) FROM ATTENDANCE
UNION ALL
SELECT 'USERS', COUNT(*) FROM USERS
UNION ALL
SELECT 'ROLE_REQUESTS', COUNT(*) FROM ROLE_REQUESTS;
GO

/* ---------- backup ---------- */
-- the folder C:\SQLBackups must exist and SQL Server must be allowed to write to it
-- for the final .bak, run only this part again after all modules are merged
BACKUP DATABASE SRMS
TO DISK = N'C:\SQLBackups\SRMS.bak'
WITH INIT, CHECKSUM, STATS = 10;
GO



/*---------- this is for my tests --------*/

-- BACKUP DATABASE SRMS
-- TO DISK = N'/var/opt/mssql/backup/SRMS.bak'
-- WITH INIT, CHECKSUM, STATS = 10;
-- GO

/* ---------- restore on another server ---------- */
-- RESTORE DATABASE SRMS FROM DISK = N'C:\SQLBackups\SRMS.bak' WITH REPLACE;
-- USE SRMS;
-- OPEN MASTER KEY DECRYPTION BY PASSWORD = 'P@ssword123';
-- ALTER MASTER KEY ADD ENCRYPTION BY SERVICE MASTER KEY;
GO