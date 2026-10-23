from fastapi import Request


def flash(request: Request, text: str, kind: str = "success") -> None:
    """Store a one-time message that base.html shows on the next page and then removes."""
    request.session["flash"] = {"kind": kind, "text": text}


def trigger_message(error, default="The database rejected this change. Please check the details and try again."):
    """
    If the error came from one of our triggers (SIGNAL SQLSTATE '45000', MySQL error 1644),
    return its readable message. Anything else gets a generic message, so internal
    details never leak to the user.
    """
    orig = getattr(error, "orig", None)
    args = getattr(orig, "args", ())
    if len(args) >= 2 and args[0] == 1644:
        return str(args[1])
    return default