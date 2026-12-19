/*
    DATABASE SECURITY PROJECT
    ADMIN AUDIT LOG READ ACCESS
    Platform: Microsoft SQL Server / SSMS

    DEPENDS ON:
      - database/02_InferenceControl.sql (dbo.INFERENCE_AUDIT,
        dbo.usp_Inference_AuditList)
      - database/04_Person4_FlowControl.sql (dbo.GRADE_PUBLICATION_AUDIT,
        dbo.CLIENT_ACTION_AUDIT)

    Adds admin-only read procedures for the flow-control audit tables.
    The audit tables remain read-only to application roles; the GUI must
    use these procedures instead of querying the tables directly.
*/

USE SRMS;
GO

SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.usp_AuditLog_GradePublicationList
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@Username) <> N'Admin'
        THROW 50001, 'Not allowed.', 1;

    SELECT
        Audit_ID,
        Username,
        Grade_ID,
        Action_Name,
        Created_At
    FROM dbo.GRADE_PUBLICATION_AUDIT
    ORDER BY Created_At DESC, Audit_ID DESC;
END;
GO

CREATE OR ALTER PROCEDURE dbo.usp_AuditLog_ClientActionList
    @Username NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;

    IF dbo.fn_GetRole(@Username) <> N'Admin'
        THROW 50001, 'Not allowed.', 1;

    SELECT
        Audit_ID,
        Username,
        Action_Name,
        Classification_Level,
        Decision,
        Created_At
    FROM dbo.CLIENT_ACTION_AUDIT
    ORDER BY Created_At DESC, Audit_ID DESC;
END;
GO

/* Direct table access stays denied for every application role.
   Audit procedures remain the only application interface. */
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.INFERENCE_AUDIT
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.GRADE_PUBLICATION_AUDIT
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
DENY SELECT, INSERT, UPDATE, DELETE ON dbo.CLIENT_ACTION_AUDIT
    TO AppAdmin, AppInstructor, AppTA, AppStudent, AppGuest;
GO

GRANT EXECUTE ON dbo.usp_Inference_AuditList TO AppAdmin;
GRANT EXECUTE ON dbo.usp_AuditLog_GradePublicationList TO AppAdmin;
GRANT EXECUTE ON dbo.usp_AuditLog_ClientActionList TO AppAdmin;
GO
