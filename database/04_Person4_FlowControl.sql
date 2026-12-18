USE SRMS;
GO

IF COL_LENGTH(N'dbo.GRADES', N'Is_Published') IS NULL
BEGIN
    ALTER TABLE dbo.GRADES
    ADD Is_Published BIT NOT NULL
        CONSTRAINT DF_GRADES_Is_Published DEFAULT (0)
        WITH VALUES;
END;
GO

IF OBJECT_ID(N'dbo.GRADE_PUBLICATION_AUDIT', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.GRADE_PUBLICATION_AUDIT
    (
        Audit_ID    INT IDENTITY(1, 1) PRIMARY KEY,
        Username    NVARCHAR(50) NOT NULL,
        Grade_ID    INT NOT NULL,
        Action_Name NVARCHAR(20) NOT NULL,
        Created_At  DATETIME2 NOT NULL DEFAULT SYSDATETIME()
    );
END;
GO

CREATE OR ALTER PROCEDURE dbo.usp_Grades_SetPublished
    @Username  NVARCHAR(50),
    @GradeID   INT,
    @Published BIT
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@Username) <> N'Instructor'
        THROW 50001, 'Instructor role required.', 1;

    EXEC dbo.usp_MLS_Check @Username, N'GRADES', 'W';

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.GRADES
        WHERE Grade_ID = @GradeID
    )
        THROW 50030, 'Grade not found.', 1;

    UPDATE dbo.GRADES
    SET Is_Published = @Published
    WHERE Grade_ID = @GradeID;

    INSERT INTO dbo.GRADE_PUBLICATION_AUDIT (
        Username,
        Grade_ID,
        Action_Name
    )
    VALUES (
        @Username,
        @GradeID,
        CASE
            WHEN @Published = 1 THEN N'PUBLISHED'
            ELSE N'UNPUBLISHED'
        END
    );
END;
GO

CREATE OR ALTER PROCEDURE dbo.usp_Student_PublishedGrades
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@Username) <> N'Student'
        THROW 50001, 'Student role required.', 1;

    SELECT
        G.Grade_ID,
        C.Course_Name,
        G.Grade_Value,
        G.Date_Entered
    FROM dbo.GRADES AS G
    INNER JOIN dbo.USERS AS U
        ON U.Student_ID = G.Student_ID
    INNER JOIN dbo.COURSE AS C
        ON C.Course_ID = G.Course_ID
    WHERE U.Username = @Username
      AND G.Is_Published = 1
    ORDER BY G.Date_Entered DESC;
END;
GO

GRANT EXECUTE ON dbo.usp_Grades_SetPublished TO AppInstructor;
GRANT EXECUTE ON dbo.usp_Student_PublishedGrades TO AppStudent;
GO

IF OBJECT_ID(N'dbo.CLIENT_ACTION_AUDIT', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.CLIENT_ACTION_AUDIT
    (
        Audit_ID             INT IDENTITY(1, 1) PRIMARY KEY,
        Username             NVARCHAR(50) NOT NULL,
        Action_Name          NVARCHAR(20) NOT NULL,
        Classification_Level TINYINT NOT NULL,
        Decision             NVARCHAR(10) NOT NULL,
        Created_At           DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT CK_CLIENT_ACTION_DECISION
            CHECK (Decision IN (N'ALLOWED', N'BLOCKED'))
    );
END;
GO

CREATE OR ALTER PROCEDURE dbo.usp_FlowControl_ClientAction
    @Username             NVARCHAR(50),
    @Action_Name          NVARCHAR(20),
    @Classification_Level TINYINT
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@Username) = N''
        THROW 50001, 'Not allowed.', 1;

    IF @Action_Name NOT IN (N'EXPORT', N'COPY', N'PASTE', N'COPY_PASTE')
        THROW 50031, 'Invalid action.', 1;

    IF @Classification_Level NOT BETWEEN 0 AND 3
        THROW 50032, 'Invalid classification level.', 1;

    IF @Classification_Level >= 2
    BEGIN
        INSERT INTO dbo.CLIENT_ACTION_AUDIT (
            Username,
            Action_Name,
            Classification_Level,
            Decision
        )
        VALUES (
            @Username,
            @Action_Name,
            @Classification_Level,
            N'BLOCKED'
        );

        THROW 50033,
            'Blocked: Secret and Top Secret data cannot be exported or copied.',
            1;
    END;

    INSERT INTO dbo.CLIENT_ACTION_AUDIT (
        Username,
        Action_Name,
        Classification_Level,
        Decision
    )
    VALUES (
        @Username,
        @Action_Name,
        @Classification_Level,
        N'ALLOWED'
    );
END;
GO

GRANT EXECUTE ON dbo.usp_FlowControl_ClientAction TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO
