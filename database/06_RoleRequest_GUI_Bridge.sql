/*
    DATABASE SECURITY PROJECT
    GUI BRIDGE: ROLE REQUEST WORKFLOW (MAIN APPLICATION)
    Platform: Microsoft SQL Server / SSMS

    DEPENDS ON:
      - database/createDatabase.sql (dbo.USERS, dbo.fn_GetRole, dbo.usp_User_SetRole)
      - database/01_RBAC.sql (AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest)
      - database/05_Person5_Encryption_RoleRequest.sql (sec schema and workflow objects)

    The Tkinter app authenticates against dbo.USERS, while the hardened
    role-request workflow stores requests in sec.RoleRequests. This script
    connects the two without modifying module 05.
*/

SET NOCOUNT ON;
GO

/* =========================================================
   1. ALLOWED ROLE: TA
   Module 05 defines Student, Instructor and Admin. TA is a
   valid upgrade target for the Student role in the main app.
   ========================================================= */
IF NOT EXISTS (SELECT 1 FROM sec.AppRoles WHERE RoleName = N'TA')
    INSERT INTO sec.AppRoles (RoleName, RoleDescription)
    VALUES (N'TA', N'Teaching assistant access');
GO

/* =========================================================
   2. MAIN APPLICATION BRIDGE PROCEDURES (Tkinter GUI)
   The desktop app authenticates against dbo.USERS. These
   procedures connect the logged-in dbo.USERS username to the
   hardened sec workflow and expose only the operations each
   application role needs.
   ========================================================= */

CREATE OR ALTER PROCEDURE sec.usp_ListRequestableRoles
    @Username NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @CurrentRole NVARCHAR(20) = dbo.fn_GetRole(@Username);
    IF @CurrentRole NOT IN (N'Student', N'TA', N'Instructor', N'Guest')
        THROW 50001, 'Not allowed.', 1;

    DECLARE @CurrentRank INT =
        CASE @CurrentRole
            WHEN N'Student' THEN 1
            WHEN N'TA' THEN 1
            WHEN N'Instructor' THEN 2
            WHEN N'Admin' THEN 3
            ELSE 0
        END;

    SELECT ar.RoleName
    FROM sec.AppRoles AS ar
    WHERE ar.RoleName <> @CurrentRole
      AND (
            (CASE ar.RoleName
                WHEN N'Student' THEN 1
                WHEN N'TA' THEN 1
                WHEN N'Instructor' THEN 2
                WHEN N'Admin' THEN 3
                ELSE 0
             END) > @CurrentRank
            OR (@CurrentRole = N'Student' AND ar.RoleName = N'TA')
          )
    ORDER BY CASE ar.RoleName
                WHEN N'Student' THEN 1
                WHEN N'TA' THEN 2
                WHEN N'Instructor' THEN 3
                WHEN N'Admin' THEN 4
                ELSE 9
             END;
END;
GO

CREATE OR ALTER PROCEDURE sec.usp_RequestRoleUpgradeForUser
    @Username NVARCHAR(100),
    @RequestedRole NVARCHAR(50),
    @Reason NVARCHAR(500) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @CurrentRole NVARCHAR(20) = dbo.fn_GetRole(@Username);
    IF @CurrentRole NOT IN (N'Student', N'TA', N'Instructor', N'Guest')
        THROW 50001, 'Not allowed.', 1;

    DECLARE @RoleID INT =
        (SELECT RoleID FROM sec.AppRoles WHERE RoleName = @RequestedRole);
    IF @RoleID IS NULL
        THROW 50021, 'Requested role does not exist.', 1;

    DECLARE @CurrentRank INT =
        CASE @CurrentRole
            WHEN N'Student' THEN 1
            WHEN N'TA' THEN 1
            WHEN N'Instructor' THEN 2
            WHEN N'Admin' THEN 3
            ELSE 0
        END;
    DECLARE @TargetRank INT =
        CASE @RequestedRole
            WHEN N'Student' THEN 1
            WHEN N'TA' THEN 1
            WHEN N'Instructor' THEN 2
            WHEN N'Admin' THEN 3
            ELSE 0
        END;

    IF @RequestedRole = @CurrentRole
       OR NOT (@TargetRank > @CurrentRank
               OR (@CurrentRole = N'Student' AND @RequestedRole = N'TA'))
        THROW 50023, 'Requested role must be an upgrade over your current role.', 1;

    /* sec.AppUsers is the workflow identity directory. Main-app accounts
       are mirrored here on first use with unusable random credentials;
       authentication still happens against dbo.USERS. */
    DECLARE @UserID INT =
        (SELECT UserID FROM sec.AppUsers WHERE Username = @Username);
    IF @UserID IS NULL
    BEGIN
        INSERT INTO sec.AppUsers
            (Username, PasswordSalt, PasswordHash, IsRoleAdmin, IsActive)
        VALUES
            (@Username, CRYPT_GEN_RANDOM(16), CRYPT_GEN_RANDOM(32), 0, 1);
        SET @UserID = SCOPE_IDENTITY();
    END

    EXEC sec.usp_RequestRoleUpgrade
        @UserID = @UserID,
        @RequestedRoleID = @RoleID,
        @Reason = @Reason;
END;
GO

CREATE OR ALTER PROCEDURE sec.usp_ListMyRoleRequests
    @Username NVARCHAR(100)
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@Username) NOT IN (N'Student', N'TA', N'Instructor', N'Guest')
        THROW 50001, 'Not allowed.', 1;

    SELECT rr.RequestID,
           ar.RoleName AS RequestedRole,
           rr.RequestReason,
           rr.Status,
           rr.RequestedAt,
           rr.ReviewedAt,
           reviewer.Username AS ReviewedBy,
           rr.ReviewerComment
    FROM sec.RoleRequests AS rr
    JOIN sec.AppUsers AS u
        ON u.UserID = rr.UserID
    JOIN sec.AppRoles AS ar
        ON ar.RoleID = rr.RequestedRoleID
    LEFT JOIN sec.AppUsers AS reviewer
        ON reviewer.UserID = rr.ReviewedByUserID
    WHERE u.Username = @Username
    ORDER BY rr.RequestedAt DESC, rr.RequestID DESC;
END;
GO

CREATE OR ALTER PROCEDURE sec.usp_AdminRoleRequests
    @AdminUsername NVARCHAR(100),
    @Status NVARCHAR(20) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@AdminUsername) <> N'Admin'
        THROW 50001, 'Not allowed.', 1;

    IF @Status = N'' SET @Status = NULL;
    IF @Status IS NOT NULL AND @Status NOT IN (N'Pending', N'Approved', N'Rejected')
        THROW 50030, 'Status must be Pending, Approved or Rejected.', 1;

    SELECT rr.RequestID,
           u.Username,
           ISNULL(du.[Role], N'') AS CurrentRole,
           ar.RoleName AS RequestedRole,
           rr.RequestReason,
           rr.Status,
           rr.RequestedAt,
           rr.ReviewedAt,
           reviewer.Username AS ReviewedBy,
           rr.ReviewerComment,
           du.Student_ID,
           du.Instructor_ID
    FROM sec.RoleRequests AS rr
    JOIN sec.AppUsers AS u
        ON u.UserID = rr.UserID
    JOIN sec.AppRoles AS ar
        ON ar.RoleID = rr.RequestedRoleID
    LEFT JOIN sec.AppUsers AS reviewer
        ON reviewer.UserID = rr.ReviewedByUserID
    LEFT JOIN dbo.USERS AS du
        ON du.Username = u.Username
    WHERE @Status IS NULL OR rr.Status = @Status
    ORDER BY CASE rr.Status WHEN N'Pending' THEN 0 ELSE 1 END,
             rr.RequestedAt DESC, rr.RequestID DESC;
END;
GO

CREATE OR ALTER PROCEDURE sec.usp_ReviewRoleRequestForAdmin
    @AdminUsername NVARCHAR(100),
    @RequestID BIGINT,
    @Decision NVARCHAR(20),
    @ReviewerComment NVARCHAR(500) = NULL,
    @StudentID INT = NULL,
    @InstructorID INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF dbo.fn_GetRole(@AdminUsername) <> N'Admin'
        THROW 50001, 'Not allowed.', 1;

    IF @Decision NOT IN (N'Approved', N'Rejected')
        THROW 50030, 'Decision must be Approved or Rejected.', 1;

    /* Mirror the main-app administrator as a workflow reviewer. */
    DECLARE @ReviewerUserID INT =
        (SELECT UserID FROM sec.AppUsers WHERE Username = @AdminUsername);
    IF @ReviewerUserID IS NULL
    BEGIN
        INSERT INTO sec.AppUsers
            (Username, PasswordSalt, PasswordHash, IsRoleAdmin, IsActive)
        VALUES
            (@AdminUsername, CRYPT_GEN_RANDOM(16), CRYPT_GEN_RANDOM(32), 1, 1);
        SET @ReviewerUserID = SCOPE_IDENTITY();
    END
    ELSE
    BEGIN
        UPDATE sec.AppUsers
        SET IsRoleAdmin = 1, IsActive = 1
        WHERE UserID = @ReviewerUserID;
    END

    BEGIN TRANSACTION;
    BEGIN TRY
        DECLARE @TargetUsername NVARCHAR(100);
        DECLARE @RequestedRole NVARCHAR(50);
        DECLARE @CurrentStatus NVARCHAR(20);

        SELECT @TargetUsername = u.Username,
               @RequestedRole = ar.RoleName,
               @CurrentStatus = rr.Status
        FROM sec.RoleRequests AS rr WITH (UPDLOCK, ROWLOCK)
        JOIN sec.AppUsers AS u ON u.UserID = rr.UserID
        JOIN sec.AppRoles AS ar ON ar.RoleID = rr.RequestedRoleID
        WHERE rr.RequestID = @RequestID;

        IF @TargetUsername IS NULL OR @CurrentStatus <> N'Pending'
        BEGIN
            ROLLBACK TRANSACTION;
            THROW 50032, 'Request was not found or has already been reviewed.', 1;
        END

        IF @Decision = N'Approved'
        BEGIN
            DECLARE @Level INT =
                CASE @RequestedRole
                    WHEN N'Guest' THEN 0
                    WHEN N'Student' THEN 1
                    WHEN N'TA' THEN 1
                    WHEN N'Instructor' THEN 2
                    WHEN N'Admin' THEN 3
                    ELSE NULL
                END;
            IF @Level IS NULL
            BEGIN
                ROLLBACK TRANSACTION;
                THROW 50021, 'Requested role does not exist.', 1;
            END

            DECLARE @ExistingStudentID INT =
                (SELECT Student_ID FROM dbo.USERS WHERE Username = @TargetUsername);
            DECLARE @ExistingInstructorID INT =
                (SELECT Instructor_ID FROM dbo.USERS WHERE Username = @TargetUsername);

            DECLARE @UseStudentID INT =
                CASE WHEN @RequestedRole IN (N'Student', N'TA')
                     THEN COALESCE(@StudentID, @ExistingStudentID) END;
            DECLARE @UseInstructorID INT =
                CASE WHEN @RequestedRole = N'Instructor'
                     THEN COALESCE(@InstructorID, @ExistingInstructorID) END;

            EXEC dbo.usp_User_SetRole
                @Username = @AdminUsername,
                @TargetUsername = @TargetUsername,
                @NewRole = @RequestedRole,
                @StudentID = @UseStudentID,
                @InstructorID = @UseInstructorID,
                @Level = @Level;
        END

        UPDATE sec.RoleRequests
        SET Status = @Decision,
            ReviewedAt = SYSUTCDATETIME(),
            ReviewedByUserID = @ReviewerUserID,
            ReviewerComment = @ReviewerComment
        WHERE RequestID = @RequestID
          AND Status = N'Pending';

        IF @@ROWCOUNT = 0
        BEGIN
            ROLLBACK TRANSACTION;
            THROW 50032, 'Request was not found or has already been reviewed.', 1;
        END

        COMMIT TRANSACTION;

        SELECT rr.RequestID,
               rr.Status,
               rr.RequestedAt,
               rr.ReviewedAt,
               rr.ReviewedByUserID,
               rr.ReviewerComment,
               @TargetUsername AS Username,
               @RequestedRole AS RequestedRole
        FROM sec.RoleRequests AS rr
        WHERE rr.RequestID = @RequestID;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO

/* =========================================================
   3. LEAST-PRIVILEGE PERMISSIONS FOR MAIN APP ROLES
   Direct sec table access is denied; application roles may
   only execute the specific bridge procedures they need.
   ========================================================= */
DENY SELECT, INSERT, UPDATE, DELETE ON sec.StudentSensitiveData
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON sec.AppUsers
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON sec.AppRoles
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON sec.RoleRequests
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO

GRANT EXECUTE ON sec.usp_ListRequestableRoles
    TO AppStudent, AppTA, AppInstructor, AppGuest;
GRANT EXECUTE ON sec.usp_RequestRoleUpgradeForUser
    TO AppStudent, AppTA, AppInstructor, AppGuest;
GRANT EXECUTE ON sec.usp_ListMyRoleRequests
    TO AppStudent, AppTA, AppInstructor, AppGuest;
GRANT EXECUTE ON sec.usp_AdminRoleRequests
    TO AppAdmin;
GRANT EXECUTE ON sec.usp_ReviewRoleRequestForAdmin
    TO AppAdmin;
GO
