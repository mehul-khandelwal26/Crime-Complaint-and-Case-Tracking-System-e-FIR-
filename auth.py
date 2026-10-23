import bcrypt
from fastapi import Request, HTTPException


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def require_role(*allowed_roles: str):
    """
    Returns a FastAPI dependency. Put it on a route like:
        user = Depends(require_role("OFFICER", "ADMIN"))
    Not logged in -> redirected to /login. Wrong role -> 403.
    """
    def checker(request: Request):
        user = request.session.get("user")
        if not user:
            raise HTTPException(status_code=303, headers={"Location": "/login"})
        if user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="You do not have permission to view this page.")
        return user
    return checker