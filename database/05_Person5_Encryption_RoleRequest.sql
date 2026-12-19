/*
    DATABASE SECURITY PROJECT
    PERSON 5: ENCRYPTION + ROLE REQUEST WORKFLOW
    Platform: Microsoft SQL Server / SSMS

    IMPORTANT:
    1) Run this script in the project database (not master).
    2) The script creates objects in schema [sec].
    3) If this database already has a Database Master Key, the script reuses it.
       Otherwise, CHANGE the sample password below before running.
    4) Run the whole script in SSMS. It uses GO batch separators.
*/

SET NOCOUNT ON;
GO

/* =========================================================
   0. SCHEMA
   ========================================================= */
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'sec')
    EXEC(N'CREATE SCHEMA sec AUTHORIZATION dbo;');
GO

/* =========================================================
   1. DATABASE MASTER KEY, CERTIFICATE, SYMMETRIC KEY
   ========================================================= */
IF NOT EXISTS
(
    SELECT 1
    FROM sys.symmetric_keys
    WHERE name = N'##MS_DatabaseMasterKey##'
)
BEGIN
    CREATE MASTER KEY ENCRYPTION BY PASSWORD =
        'CHANGE_THIS_TO_A_STRONG_UNIQUE_PASSWORD_2026!';
END;
GO

IF NOT EXISTS
(
    SELECT 1 FROM sys.certificates
    WHERE name = N'StudentDataEncryptionCertificate'
)
BEGIN
    CREATE CERTIFICATE StudentDataEncryptionCertificate
        WITH SUBJECT = N'Certificate protecting student sensitive data';
END;
GO

IF NOT EXISTS
(
    SELECT 1 FROM sys.symmetric_keys
    WHERE name = N'StudentDataAESKey'
)
BEGIN
    CREATE SYMMETRIC KEY StudentDataAESKey
        WITH ALGORITHM = AES_256
        ENCRYPTION BY CERTIFICATE StudentDataEncryptionCertificate;
END;
GO

/* =========================================================
   2. TABLES FOR ENCRYPTED STUDENT DATA
   Student ID, Grade and Phone are stored as ciphertext.
   ========================================================= */
IF OBJECT_ID(N'sec.StudentSensitiveData', N'U') IS NULL
BEGIN
    CREATE TABLE sec.StudentSensitiveData
    (
        StudentRecordID INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_StudentSensitiveData PRIMARY KEY,
        StudentID_Encrypted VARBINARY( MAX ) NOT NULL,
        Grade_Encrypted VARBINARY( MAX ) NOT NULL,
        Phone_Encrypted VARBINARY( MAX ) NOT NULL,
        CreatedAt DATETIME2(0) NOT NULL
            CONSTRAINT DF_StudentSensitiveData_CreatedAt
            DEFAULT SYSUTCDATETIME()
    );
END;
GO

/* =========================================================
   3. INSERT ENCRYPTED STUDENT DATA
   The encryption key is opened only for the operation.
   ========================================================= */
CREATE OR ALTER PROCEDURE sec.usp_InsertEncryptedStudentData
    @StudentID NVARCHAR(30),
    @Grade DECIMAL(5,2),
    @Phone NVARCHAR(30)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NULLIF(LTRIM(RTRIM(@StudentID)), N'') IS NULL
        THROW 50001, 'Student ID is required.', 1;

    IF @Grade < 0 OR @Grade > 100
        THROW 50002, 'Grade must be between 0 and 100.', 1;

    IF NULLIF(LTRIM(RTRIM(@Phone)), N'') IS NULL
        THROW 50003, 'Phone number is required.', 1;

    BEGIN TRY
        OPEN SYMMETRIC KEY StudentDataAESKey
            DECRYPTION BY CERTIFICATE StudentDataEncryptionCertificate;

        INSERT INTO sec.StudentSensitiveData
        (
            StudentID_Encrypted,
            Grade_Encrypted,
            Phone_Encrypted
        )
        VALUES
        (
            EncryptByKey(Key_GUID(N'StudentDataAESKey'),
                         CONVERT(VARBINARY(MAX), @StudentID)),
            EncryptByKey(Key_GUID(N'StudentDataAESKey'),
                         CONVERT(VARBINARY(MAX), CONVERT(NVARCHAR(30), @Grade))),
            EncryptByKey(Key_GUID(N'StudentDataAESKey'),
                         CONVERT(VARBINARY(MAX), @Phone))
        );

        CLOSE SYMMETRIC KEY StudentDataAESKey;
    END TRY
    BEGIN CATCH
        IF EXISTS
        (
            SELECT 1 FROM sys.openkeys
            WHERE key_name = N'StudentDataAESKey'
        )
            CLOSE SYMMETRIC KEY StudentDataAESKey;

        THROW;
    END CATCH;
END;
GO

/* =========================================================
   4. DECRYPTION PROCEDURE
   Decryption is exposed through a controlled stored procedure.
   ========================================================= */
CREATE OR ALTER PROCEDURE sec.usp_ReadDecryptedStudentData
AS
BEGIN
    SET NOCOUNT ON;

    BEGIN TRY
        OPEN SYMMETRIC KEY StudentDataAESKey
            DECRYPTION BY CERTIFICATE StudentDataEncryptionCertificate;

        SELECT
            StudentRecordID,
            CONVERT(NVARCHAR(30), DecryptByKey(StudentID_Encrypted))
                AS StudentID,
            TRY_CONVERT(DECIMAL(5,2),
                CONVERT(NVARCHAR(30), DecryptByKey(Grade_Encrypted)))
                AS Grade,
            CONVERT(NVARCHAR(30), DecryptByKey(Phone_Encrypted))
                AS Phone,
            CreatedAt
        FROM sec.StudentSensitiveData
        ORDER BY StudentRecordID;

        CLOSE SYMMETRIC KEY StudentDataAESKey;
    END TRY
    BEGIN CATCH
        IF EXISTS
        (
            SELECT 1 FROM sys.openkeys
            WHERE key_name = N'StudentDataAESKey'
        )
            CLOSE SYMMETRIC KEY StudentDataAESKey;

        THROW;
    END CATCH;
END;
GO

/* =========================================================
   5. PASSWORD HASHING
   SQL Server HASHBYTES with SHA2_256 and a unique random salt.
   NOTE: For a production login system, use Argon2id, scrypt,
   bcrypt or PBKDF2 in the application layer. SHA-256 is fast
   and is not a dedicated password-hashing/KDF algorithm.
   ========================================================= */
IF OBJECT_ID(N'sec.AppUsers', N'U') IS NULL
BEGIN
    CREATE TABLE sec.AppUsers
    (
        UserID INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_AppUsers PRIMARY KEY,
        Username NVARCHAR(100) NOT NULL,
        PasswordSalt VARBINARY(16) NOT NULL,
        PasswordHash VARBINARY(32) NOT NULL,
        IsRoleAdmin BIT NOT NULL
            CONSTRAINT DF_AppUsers_IsRoleAdmin DEFAULT (0),
        IsActive BIT NOT NULL
            CONSTRAINT DF_AppUsers_IsActive DEFAULT (1),
        CreatedAt DATETIME2(0) NOT NULL
            CONSTRAINT DF_AppUsers_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_AppUsers_Username UNIQUE (Username)
    );
END;
GO

CREATE OR ALTER PROCEDURE sec.usp_RegisterUser
    @Username NVARCHAR(100),
    @Password NVARCHAR(128)
AS
BEGIN
    SET NOCOUNT ON;

    IF NULLIF(LTRIM(RTRIM(@Username)), N'') IS NULL
        THROW 50010, 'Username is required.', 1;

    IF @Password IS NULL OR LEN(@Password) < 8
        THROW 50011, 'Password must contain at least 8 characters.', 1;

    IF EXISTS (SELECT 1 FROM sec.AppUsers WHERE Username = @Username)
        THROW 50012, 'Username already exists.', 1;

    DECLARE @Salt VARBINARY(16) = CRYPT_GEN_RANDOM(16);
    DECLARE @Hash VARBINARY(32) =
        HASHBYTES('SHA2_256',
            @Salt + CONVERT(VARBINARY(MAX), @Password));

    -- New accounts are ALWAYS ordinary users.
    -- Only a trusted DBA should provision role administrators.
    INSERT INTO sec.AppUsers
        (Username, PasswordSalt, PasswordHash, IsRoleAdmin)
    VALUES
        (@Username, @Salt, @Hash, 0);

    SELECT SCOPE_IDENTITY() AS NewUserID;
END;
GO

CREATE OR ALTER PROCEDURE sec.usp_VerifyUserPassword
    @Username NVARCHAR(100),
    @Password NVARCHAR(128)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Salt VARBINARY(16);
    DECLARE @StoredHash VARBINARY(32);
    DECLARE @CalculatedHash VARBINARY(32);

    SELECT
        @Salt = PasswordSalt,
        @StoredHash = PasswordHash
    FROM sec.AppUsers
    WHERE Username = @Username
      AND IsActive = 1;

    IF @Salt IS NULL OR @StoredHash IS NULL
    BEGIN
        SELECT CAST(0 AS BIT) AS IsPasswordCorrect;
        RETURN;
    END;

    SET @CalculatedHash =
        HASHBYTES('SHA2_256',
            @Salt + CONVERT(VARBINARY(MAX), @Password));

    SELECT
        CAST(CASE WHEN @CalculatedHash = @StoredHash
                  THEN 1 ELSE 0 END AS BIT) AS IsPasswordCorrect;
END;
GO

/* =========================================================
   6. ALLOWED APPLICATION ROLES
   Role names are selected from this table, not supplied as
   arbitrary SQL text by the requester.
   ========================================================= */
IF OBJECT_ID(N'sec.AppRoles', N'U') IS NULL
BEGIN
    CREATE TABLE sec.AppRoles
    (
        RoleID INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_AppRoles PRIMARY KEY,
        RoleName NVARCHAR(50) NOT NULL
            CONSTRAINT UQ_AppRoles_RoleName UNIQUE,
        RoleDescription NVARCHAR(250) NULL
    );
END;
GO

IF NOT EXISTS (SELECT 1 FROM sec.AppRoles WHERE RoleName = N'Student')
    INSERT INTO sec.AppRoles (RoleName, RoleDescription)
    VALUES (N'Student', N'Standard student access');

IF NOT EXISTS (SELECT 1 FROM sec.AppRoles WHERE RoleName = N'Instructor')
    INSERT INTO sec.AppRoles (RoleName, RoleDescription)
    VALUES (N'Instructor', N'Instructor access');

IF NOT EXISTS (SELECT 1 FROM sec.AppRoles WHERE RoleName = N'Admin')
    INSERT INTO sec.AppRoles (RoleName, RoleDescription)
    VALUES (N'Admin', N'Administrative access; approval required');
GO

/* =========================================================
   7. ROLE REQUESTS TABLE
   Status values: Pending, Approved, Rejected.
   RequestedAt is the request timestamp; ReviewedAt is the
   decision timestamp.
   ========================================================= */
IF OBJECT_ID(N'sec.RoleRequests', N'U') IS NULL
BEGIN
    CREATE TABLE sec.RoleRequests
    (
        RequestID BIGINT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_RoleRequests PRIMARY KEY,
        UserID INT NOT NULL,
        RequestedRoleID INT NOT NULL,
        RequestReason NVARCHAR(500) NULL,
        Status NVARCHAR(20) NOT NULL
            CONSTRAINT DF_RoleRequests_Status DEFAULT (N'Pending'),
        RequestedAt DATETIME2(0) NOT NULL
            CONSTRAINT DF_RoleRequests_RequestedAt DEFAULT SYSUTCDATETIME(),
        ReviewedAt DATETIME2(0) NULL,
        ReviewedByUserID INT NULL,
        ReviewerComment NVARCHAR(500) NULL,

        CONSTRAINT FK_RoleRequests_User
            FOREIGN KEY (UserID) REFERENCES sec.AppUsers(UserID),
        CONSTRAINT FK_RoleRequests_Role
            FOREIGN KEY (RequestedRoleID) REFERENCES sec.AppRoles(RoleID),
        CONSTRAINT FK_RoleRequests_Reviewer
            FOREIGN KEY (ReviewedByUserID) REFERENCES sec.AppUsers(UserID),
        CONSTRAINT CK_RoleRequests_Status
            CHECK (Status IN (N'Pending', N'Approved', N'Rejected')),
        CONSTRAINT CK_RoleRequests_ReviewFields
            CHECK
            (
                (Status = N'Pending'
                    AND ReviewedAt IS NULL
                    AND ReviewedByUserID IS NULL)
                OR
                (Status IN (N'Approved', N'Rejected')
                    AND ReviewedAt IS NOT NULL
                    AND ReviewedByUserID IS NOT NULL)
            )
    );
END;
GO

/* Prevent more than one pending request for the same user/role. */
IF NOT EXISTS
(
    SELECT 1
    FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'sec.RoleRequests')
      AND name = N'UX_RoleRequests_OnePendingPerUserRole'
)
BEGIN
    CREATE UNIQUE INDEX UX_RoleRequests_OnePendingPerUserRole
        ON sec.RoleRequests(UserID, RequestedRoleID)
        WHERE Status = N'Pending';
END;
GO

/* =========================================================
   8. REQUEST ROLE UPGRADE (the backend for the request form)
   ========================================================= */
CREATE OR ALTER PROCEDURE sec.usp_RequestRoleUpgrade
    @UserID INT,
    @RequestedRoleID INT,
    @Reason NVARCHAR(500) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS
    (
        SELECT 1 FROM sec.AppUsers
        WHERE UserID = @UserID AND IsActive = 1
    )
        THROW 50020, 'User does not exist or is inactive.', 1;

    IF NOT EXISTS
    (
        SELECT 1 FROM sec.AppRoles
        WHERE RoleID = @RequestedRoleID
    )
        THROW 50021, 'Requested role does not exist.', 1;

    IF EXISTS
    (
        SELECT 1 FROM sec.RoleRequests
        WHERE UserID = @UserID
          AND RequestedRoleID = @RequestedRoleID
          AND Status = N'Pending'
    )
        THROW 50022, 'A pending request for this role already exists.', 1;

    INSERT INTO sec.RoleRequests
        (UserID, RequestedRoleID, RequestReason)
    VALUES
        (@UserID, @RequestedRoleID, @Reason);

    SELECT
        SCOPE_IDENTITY() AS RequestID,
        N'Pending' AS Status,
        SYSUTCDATETIME() AS SubmittedAt;
END;
GO

/* =========================================================
   9. REVIEW REQUEST (admin approval/rejection)
   Only an active user marked IsRoleAdmin can review.
   This records the decision; it does NOT silently grant a
   SQL Server database role.
   ========================================================= */
CREATE OR ALTER PROCEDURE sec.usp_ReviewRoleRequest
    @RequestID BIGINT,
    @ReviewerUserID INT,
    @Decision NVARCHAR(20),
    @ReviewerComment NVARCHAR(500) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF @Decision NOT IN (N'Approved', N'Rejected')
        THROW 50030, 'Decision must be Approved or Rejected.', 1;

    IF NOT EXISTS
    (
        SELECT 1 FROM sec.AppUsers
        WHERE UserID = @ReviewerUserID
          AND IsActive = 1
          AND IsRoleAdmin = 1
    )
        THROW 50031, 'Only an active role administrator can review requests.', 1;

    BEGIN TRANSACTION;

    UPDATE sec.RoleRequests WITH (UPDLOCK, ROWLOCK)
    SET
        Status = @Decision,
        ReviewedAt = SYSUTCDATETIME(),
        ReviewedByUserID = @ReviewerUserID,
        ReviewerComment = @ReviewerComment
    WHERE RequestID = @RequestID
      AND Status = N'Pending';

    IF @@ROWCOUNT = 0
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50032, 'Request was not found or has already been reviewed.', 1;
    END;

    COMMIT TRANSACTION;

    SELECT RequestID, Status, RequestedAt, ReviewedAt,
           ReviewedByUserID, ReviewerComment
    FROM sec.RoleRequests
    WHERE RequestID = @RequestID;
END;
GO

/* =========================================================
   10. VIEW ROLE REQUESTS
   ========================================================= */
CREATE OR ALTER VIEW sec.vw_RoleRequests
AS
    SELECT
        rr.RequestID,
        u.Username,
        ar.RoleName AS RequestedRole,
        rr.RequestReason,
        rr.Status,
        rr.RequestedAt,
        rr.ReviewedAt,
        reviewer.Username AS ReviewedBy,
        rr.ReviewerComment
    FROM sec.RoleRequests AS rr
    INNER JOIN sec.AppUsers AS u
        ON u.UserID = rr.UserID
    INNER JOIN sec.AppRoles AS ar
        ON ar.RoleID = rr.RequestedRoleID
    LEFT JOIN sec.AppUsers AS reviewer
        ON reviewer.UserID = rr.ReviewedByUserID;
GO

/* =========================================================
   11. TEST SCRIPT
   Run this section manually AFTER the main script succeeds.
   It creates demo records in the current database.
   ========================================================= */

/*
-- A) Register one normal user and one administrator.
EXEC sec.usp_RegisterUser
    @Username = N'demo_student',
    @Password = N'Student@123';

EXEC sec.usp_RegisterUser
    @Username = N'demo_admin',
    @Password = N'Admin@12345';

-- Run this administrative provisioning statement as a trusted DBA only.
UPDATE sec.AppUsers
SET IsRoleAdmin = 1
WHERE Username = N'demo_admin';

-- B) Verify correct and incorrect passwords.
EXEC sec.usp_VerifyUserPassword
    @Username = N'demo_student',
    @Password = N'Student@123';       -- Expected: 1

EXEC sec.usp_VerifyUserPassword
    @Username = N'demo_student',
    @Password = N'WrongPassword';    -- Expected: 0

-- C) Encrypt a student's sensitive data.
EXEC sec.usp_InsertEncryptedStudentData
    @StudentID = N'2026001',
    @Grade = 95.50,
    @Phone = N'01012345678';

-- D) Inspect ciphertext: values should be binary, not readable text.
SELECT * FROM sec.StudentSensitiveData;

-- E) Decrypt through the controlled procedure.
EXEC sec.usp_ReadDecryptedStudentData;

-- F) Submit a role-upgrade request.
DECLARE @StudentUserID INT =
    (SELECT UserID FROM sec.AppUsers WHERE Username = N'demo_student');
DECLARE @InstructorRoleID INT =
    (SELECT RoleID FROM sec.AppRoles WHERE RoleName = N'Instructor');

EXEC sec.usp_RequestRoleUpgrade
    @UserID = @StudentUserID,
    @RequestedRoleID = @InstructorRoleID,
    @Reason = N'Requesting instructor permissions for the project.';

-- G) Admin reviews the request.
DECLARE @AdminUserID INT =
    (SELECT UserID FROM sec.AppUsers WHERE Username = N'demo_admin');
DECLARE @RequestID BIGINT =
    (SELECT MAX(RequestID) FROM sec.RoleRequests
     WHERE UserID = @StudentUserID
       AND RequestedRoleID = @InstructorRoleID);

EXEC sec.usp_ReviewRoleRequest
    @RequestID = @RequestID,
    @ReviewerUserID = @AdminUserID,
    @Decision = N'Approved',
    @ReviewerComment = N'Request reviewed and approved.';

-- H) Check request status and timestamps.
SELECT * FROM sec.vw_RoleRequests;
*/

/* =========================================================
   12. SECURITY / DEPLOYMENT NOTES
   =========================================================
   - Do not give ordinary users direct UPDATE/DELETE access to
     sec.RoleRequests or direct access to encryption keys.
   - In deployment, grant users EXECUTE on the required stored
     procedures only, and grant review procedure execution only
     to the administrator workflow.
   - Protect and back up the database master key and certificate.
     Losing the key/certificate can make encrypted data unrecoverable.
   - Replace the sample master-key password before execution.
   - This script implements the request/approval workflow and logs
     status + UTC timestamps. An approved application role request
     is not the same as automatically adding a SQL database user to
     a database role; actual database-role provisioning should be a
     separate, tightly controlled administrator operation.
   - SQL Server SHA2_256 hashing here is an educational demonstration.
     Use a dedicated password KDF (Argon2id/bcrypt/scrypt/PBKDF2)
     in the application for real user authentication.
*/
