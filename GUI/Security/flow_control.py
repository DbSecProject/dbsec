SECRET_LEVEL = 2

CLIPBOARD_EVENTS = (
    "<Control-c>",
    "<Control-C>",
    "<Control-x>",
    "<Control-X>",
    "<Control-v>",
    "<Control-V>",
    "<Control-Insert>",
    "<Shift-Insert>",
)


def is_downward_flow(source_level, destination_level):
    """Check whether classified data is moving to a lower level."""
    return int(source_level) > int(destination_level)


def authorize_flow(source_level, destination_level):
    """Block downward information flow."""
    if is_downward_flow(source_level, destination_level):
        raise PermissionError(
            "DOWNWARD FLOW BLOCKED: "
            "Secret data cannot move to Confidential "
            "or Unclassified."
        )
    return True


def authorize_export(classification_level):
    """Prevent exporting Secret and Top Secret information."""
    if int(classification_level) >= SECRET_LEVEL:
        raise PermissionError(
            "EXPORT BLOCKED: Secret information cannot be exported."
        )
    return True


def protect_widget(widget, classification_level, on_block=None):
    """Disable common clipboard shortcuts on secret screens."""
    if int(classification_level) < SECRET_LEVEL:
        return

    def blocked(event=None):
        if on_block:
            on_block()
        return "break"

    for event in CLIPBOARD_EVENTS:
        widget.bind(event, blocked)
    widget.bind("<Button-3>", blocked)
    widget.bind("<Shift-F10>", blocked)


def authorize_client_action(
    conn,
    username,
    action,
    classification_level,
):
    """Ask SQL Server to authorize and audit a client action."""
    from Core.Authentication import db

    return db.call_proc(
        conn,
        "usp_FlowControl_ClientAction",
        username,
        action.upper(),
        int(classification_level),
    )
