import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.middleware.sessions import SessionMiddleware

load_dotenv()

from db import engine, fetch_one
from auth import hash_password, verify_password
from templates import templates
from routers import citizen, officer, admin, cases, reports
from errors import register_error_handlers

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is not set. Copy .env.example to .env and fill it in."
    )

app = FastAPI(title="e-FIR Case Tracker")

app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.include_router(citizen.router)
app.include_router(officer.router)
app.include_router(admin.router)
app.include_router(cases.router)
app.include_router(reports.router)
register_error_handlers(app)
app.mount("/static", StaticFiles(directory="static"), name="static")


HOME = {"CITIZEN": "/citizen", "OFFICER": "/officer", "ADMIN": "/admin"}


@app.get("/")
def home(request: Request):
    user = request.session.get("user")
    return RedirectResponse(HOME[user["role"]] if user else "/login", status_code=303)


@app.get("/login")
def login_page(request: Request, registered: str = ""):
    return templates.TemplateResponse(
        request, "login.html", {"error": None, "registered": registered == "1"}
    )


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    user = fetch_one(
        """
        SELECT u.user_id, u.username, u.password_hash, u.role, u.person_id, u.officer_id,
               COALESCE(p.full_name, o.full_name) AS full_name
        FROM user_account u
        LEFT JOIN person  p ON p.person_id  = u.person_id
        LEFT JOIN officer o ON o.officer_id = u.officer_id
        WHERE u.username = :username
        """,
        {"username": username.strip()},
    )

    if not user or not verify_password(password, user["password_hash"]):
        return templates.TemplateResponse(
            request, "login.html",
            {"error": "Invalid username or password.", "registered": False},
            status_code=401,
        )

    request.session["user"] = {
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"],
        "person_id": user["person_id"],
        "officer_id": user["officer_id"],
        "full_name": user["full_name"],
    }
    return RedirectResponse(HOME[user["role"]], status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html", {"error": None, "form": {}})


@app.post("/register")
def register(
    request: Request,
    full_name: str = Form(...),
    dob: str = Form(""),
    gender: str = Form(""),
    phone: str = Form(""),
    email: str = Form(""),
    address: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
):
    form = {"full_name": full_name, "dob": dob, "gender": gender, "phone": phone,
            "email": email, "address": address, "username": username}

    def show_error(message: str):
        return templates.TemplateResponse(
            request, "register.html", {"error": message, "form": form}, status_code=400
        )

    if len(password) < 6:
        return show_error("Password must be at least 6 characters.")

    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("""INSERT INTO person (full_name, dob, gender, phone, email, address)
                        VALUES (:name, :dob, :gender, :phone, :email, :address)"""),
                {
                    "name": full_name.strip(),
                    "dob": dob or None,
                    "gender": gender or None,
                    "phone": phone.strip() or None,
                    "email": email.strip() or None,
                    "address": address.strip(),
                },
            )
            person_id = result.lastrowid
            conn.execute(
                text("""INSERT INTO user_account (username, password_hash, role, person_id)
                        VALUES (:username, :hash, 'CITIZEN', :pid)"""),
                {"username": username.strip(), "hash": hash_password(password), "pid": person_id},
            )
    except IntegrityError:
        return show_error("That username, phone number or email is already registered.")

    return RedirectResponse("/login?registered=1", status_code=303)