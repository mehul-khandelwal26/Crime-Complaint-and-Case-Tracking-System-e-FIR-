from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from auth import require_role, hash_password
from db import engine, fetch_all, fetch_one
from helpers import flash, trigger_message
from templates import templates
from routers.officer import current_officer, RuleError
from routers.cases import STAGES

router = APIRouter(prefix="/admin")
admin_only = require_role("ADMIN")        

def lock_case(conn, case_id: int, station_id: int):
    """Lock the case row, prove it belongs to this station, and refuse closed cases."""
    row = conn.execute(
        text("""SELECT cf.status
                FROM case_file cf
                JOIN fir f       ON f.fir_id       = cf.fir_id
                JOIN complaint c ON c.complaint_id = f.complaint_id
                WHERE cf.case_id = :cid AND c.station_id = :sid
                FOR UPDATE OF cf"""),
        {"cid": case_id, "sid": station_id},
    ).first()
    if row is None:
        raise RuleError("Case not found at your station.")
    if row.status == "CLOSED":
        raise RuleError("This case is closed, so its team can no longer be changed.")


def check_same_station(conn, officer_id: int, station_id: int):
    ok = conn.execute(
        text("SELECT 1 FROM officer WHERE officer_id = :o AND station_id = :sid"),
        {"o": officer_id, "sid": station_id},
    ).first()
    if not ok:
        raise RuleError("That officer does not work at your station.")


def back_to_team(anchor: str = "") -> RedirectResponse:
    return RedirectResponse(f"/admin/assignments{anchor}", status_code=303)


@router.get("")
def dashboard(request: Request, user=Depends(admin_only)):
    officer = current_officer(user)
    sid = officer["station_id"]

    complaints = fetch_one(
        """
        SELECT COUNT(*)                                  AS total,
               COALESCE(SUM(status = 'FILED'), 0)        AS filed,
               COALESCE(SUM(status = 'UNDER_REVIEW'), 0) AS under_review,
               COALESCE(SUM(status = 'REGISTERED'), 0)   AS registered,
               COALESCE(SUM(status = 'REJECTED'), 0)     AS rejected
        FROM complaint
        WHERE station_id = :sid
        """,
        {"sid": sid},
    )

    stage_rows = fetch_all(
        """
        SELECT cf.status, COUNT(*) AS n
        FROM case_file cf
        JOIN fir f       ON f.fir_id       = cf.fir_id
        JOIN complaint c ON c.complaint_id = f.complaint_id
        WHERE c.station_id = :sid
        GROUP BY cf.status
        """,
        {"sid": sid},
    )
    by_stage = {r["status"]: r["n"] for r in stage_rows}
    stages = [{"name": s, "count": by_stage.get(s, 0)} for s in STAGES]  
    active_cases = sum(s["count"] for s in stages if s["name"] != "CLOSED")

    workload = fetch_all(
        """
        SELECT o.officer_id, o.full_name, o.rank_title,
               COUNT(cf.case_id)                                  AS active_cases,
               COALESCE(SUM(cf.case_id IS NOT NULL AND co.role = 'LEAD'), 0) AS lead_cases
        FROM officer o
        LEFT JOIN case_officer co ON co.officer_id = o.officer_id
        LEFT JOIN case_file cf    ON cf.case_id = co.case_id AND cf.status <> 'CLOSED'
        WHERE o.station_id = :sid
        GROUP BY o.officer_id, o.full_name, o.rank_title
        ORDER BY active_cases DESC, o.full_name
        """,
        {"sid": sid},
    )

    hearings = fetch_all(
        """
        SELECT h.hearing_id, h.hearing_date, h.case_id, ct.name AS court, ct.city
        FROM hearing h
        JOIN court ct      ON ct.court_id    = h.court_id
        JOIN case_file cf  ON cf.case_id     = h.case_id
        JOIN fir f         ON f.fir_id       = cf.fir_id
        JOIN complaint c   ON c.complaint_id = f.complaint_id
        WHERE c.station_id = :sid AND h.hearing_date > NOW()
        ORDER BY h.hearing_date
        LIMIT 5
        """,
        {"sid": sid},
    )

    return templates.TemplateResponse(
        request, "admin/dashboard.html",
        {"user": user, "officer": officer, "complaints": complaints,
         "stages": stages, "active_cases": active_cases,
         "workload": workload, "hearings": hearings},
    )


@router.get("/assignments")
def assignments(request: Request, user=Depends(admin_only)):
    officer = current_officer(user)
    sid = officer["station_id"]

    cases = fetch_all(
        """
        SELECT cf.case_id, cf.status, ct.name AS crime_type
        FROM case_file cf
        JOIN fir f         ON f.fir_id       = cf.fir_id
        JOIN complaint c   ON c.complaint_id = f.complaint_id
        JOIN crime_type ct ON ct.type_id     = c.type_id
        WHERE c.station_id = :sid AND cf.status <> 'CLOSED'
        ORDER BY cf.case_id DESC
        """,
        {"sid": sid},
    )
    team_rows = fetch_all(
        """
        SELECT co.case_id, co.role, co.assigned_on, o.officer_id, o.full_name, o.rank_title
        FROM case_officer co
        JOIN officer o     ON o.officer_id   = co.officer_id
        JOIN case_file cf  ON cf.case_id     = co.case_id
        JOIN fir f         ON f.fir_id       = cf.fir_id
        JOIN complaint c   ON c.complaint_id = f.complaint_id
        WHERE c.station_id = :sid AND cf.status <> 'CLOSED'
        ORDER BY co.role = 'LEAD' DESC, co.assigned_on
        """,
        {"sid": sid},
    )
    station_officers = fetch_all(
        "SELECT officer_id, full_name, rank_title FROM officer WHERE station_id = :sid ORDER BY full_name",
        {"sid": sid},
    )

    teams = {}
    for r in team_rows:
        teams.setdefault(r["case_id"], []).append(r)

    for c in cases:
        team = teams.get(c["case_id"], [])
        assigned_ids = {m["officer_id"] for m in team}
        c["team"] = team
        c["lead_id"] = next((m["officer_id"] for m in team if m["role"] == "LEAD"), None)
        c["can_assign"] = [o for o in station_officers if o["officer_id"] not in assigned_ids]
        c["can_lead"] = [o for o in station_officers if o["officer_id"] != c["lead_id"]]

    return templates.TemplateResponse(
        request, "admin/assignments.html",
        {"user": user, "officer": officer, "cases": cases},
    )


@router.post("/cases/{case_id}/assign")
def assign_officer(request: Request, case_id: int, officer_id: int = Form(...),
                   user=Depends(admin_only)):
    me = current_officer(user)
    try:
        with engine.begin() as conn:
            lock_case(conn, case_id, me["station_id"])
            check_same_station(conn, officer_id, me["station_id"])
            already = conn.execute(
                text("SELECT 1 FROM case_officer WHERE case_id = :cid AND officer_id = :o"),
                {"cid": case_id, "o": officer_id},
            ).first()
            if already:
                raise RuleError("That officer is already on this case.")
            conn.execute(
                text("""INSERT INTO case_officer (case_id, officer_id, role, assigned_on)
                        VALUES (:cid, :o, 'ASSISTING', CURDATE())"""),
                {"cid": case_id, "o": officer_id},
            )
        flash(request, f"Officer added to CASE-{case_id} as assisting.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back_to_team(f"#case-{case_id}")


@router.post("/cases/{case_id}/unassign")
def unassign_officer(request: Request, case_id: int, officer_id: int = Form(...),
                     user=Depends(admin_only)):
    me = current_officer(user)
    try:
        with engine.begin() as conn:
            lock_case(conn, case_id, me["station_id"])
            row = conn.execute(
                text("SELECT role FROM case_officer WHERE case_id = :cid AND officer_id = :o"),
                {"cid": case_id, "o": officer_id},
            ).first()
            if row is None:
                raise RuleError("That officer is not on this case.")
            if row.role == "LEAD":
                raise RuleError("The lead officer cannot be removed. Choose a new lead first.")
            conn.execute(
                text("DELETE FROM case_officer WHERE case_id = :cid AND officer_id = :o"),
                {"cid": case_id, "o": officer_id},
            )
        flash(request, f"Officer removed from CASE-{case_id}.", "warning")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back_to_team(f"#case-{case_id}")


@router.post("/cases/{case_id}/lead")
def change_lead(request: Request, case_id: int, officer_id: int = Form(...),
                user=Depends(admin_only)):
    me = current_officer(user)
    try:
        with engine.begin() as conn:
            lock_case(conn, case_id, me["station_id"])
            check_same_station(conn, officer_id, me["station_id"])

            current = conn.execute(
                text("SELECT officer_id FROM case_officer WHERE case_id = :cid AND role = 'LEAD'"),
                {"cid": case_id},
            ).first()
            if current and current.officer_id == officer_id:
                raise RuleError("That officer is already the lead.")

            conn.execute(
                text("UPDATE case_officer SET role = 'ASSISTING' WHERE case_id = :cid AND role = 'LEAD'"),
                {"cid": case_id},
            )
            on_team = conn.execute(
                text("SELECT 1 FROM case_officer WHERE case_id = :cid AND officer_id = :o"),
                {"cid": case_id, "o": officer_id},
            ).first()
            if on_team:
                conn.execute(
                    text("UPDATE case_officer SET role = 'LEAD' WHERE case_id = :cid AND officer_id = :o"),
                    {"cid": case_id, "o": officer_id},
                )
            else:
                conn.execute(
                    text("""INSERT INTO case_officer (case_id, officer_id, role, assigned_on)
                            VALUES (:cid, :o, 'LEAD', CURDATE())"""),
                    {"cid": case_id, "o": officer_id},
                )
        flash(request, f"The lead officer of CASE-{case_id} was changed. The previous lead is now assisting.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back_to_team(f"#case-{case_id}")

OFFICER_RANKS = ["Constable", "Head Constable", "ASI", "SI", "PI", "ACP", "DCP"]


@router.get("/officers")
def list_officers(request: Request, user=Depends(admin_only)):
    officer = current_officer(user)
    sid = officer["station_id"]

    officers = fetch_all(
        """
        SELECT o.officer_id, o.badge_no, o.full_name, o.rank_title, o.phone,
               u.username,
               (SELECT COUNT(*) FROM case_officer co
                JOIN case_file cf ON cf.case_id = co.case_id
                WHERE co.officer_id = o.officer_id AND cf.status <> 'CLOSED') AS active_cases,
               (SELECT COUNT(*) FROM fir f WHERE f.registered_by = o.officer_id) AS fir_count,
               (SELECT COUNT(*) FROM evidence e WHERE e.collected_by = o.officer_id) AS evidence_count
        FROM officer o
        LEFT JOIN user_account u ON u.officer_id = o.officer_id
        WHERE o.station_id = :sid
        ORDER BY FIELD(o.rank_title, 'DCP', 'ACP', 'PI', 'SI', 'ASI', 'Head Constable', 'Constable'), o.full_name
        """,
        {"sid": sid},
    )

    return templates.TemplateResponse(
        request,
        "admin/officers.html",
        {"user": user, "officer": officer, "officers": officers, "ranks": OFFICER_RANKS},
    )


@router.post("/officers/new")
def add_officer(
    request: Request,
    badge_no: str = Form(...),
    full_name: str = Form(...),
    rank_title: str = Form(...),
    phone: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    user=Depends(admin_only),
):
    me = current_officer(user)
    sid = me["station_id"]

    badge_no = badge_no.strip()
    full_name = full_name.strip()
    rank_title = rank_title.strip()
    phone = phone.strip()
    username = username.strip()

    try:
        if not badge_no or not full_name or not phone or not username or not password:
            raise RuleError("All fields are required.")
        if rank_title not in OFFICER_RANKS:
            raise RuleError("Invalid rank selected.")
        if len(password) < 6:
            raise RuleError("Password must be at least 6 characters.")

        with engine.begin() as conn:
            exists_u = conn.execute(
                text("SELECT 1 FROM user_account WHERE username = :u"), {"u": username}
            ).first()
            if exists_u:
                raise RuleError("That username is already taken. Please choose another.")

            exists_b = conn.execute(
                text("SELECT 1 FROM officer WHERE badge_no = :b"), {"b": badge_no}
            ).first()
            if exists_b:
                raise RuleError("That badge number is already registered.")

            new_oid = conn.execute(
                text("""INSERT INTO officer (badge_no, full_name, rank_title, phone, station_id)
                        VALUES (:badge, :name, :rank, :phone, :sid)"""),
                {"badge": badge_no, "name": full_name, "rank": rank_title, "phone": phone, "sid": sid},
            ).lastrowid

            conn.execute(
                text("""INSERT INTO user_account (username, password_hash, role, officer_id)
                        VALUES (:username, :hash, 'OFFICER', :oid)"""),
                {"username": username, "hash": hash_password(password), "oid": new_oid},
            )

        flash(request, f"Officer {rank_title} {full_name} ({badge_no}) added. Username: {username}")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")

    return RedirectResponse("/admin/officers", status_code=303)


@router.post("/officers/{officer_id}/delete")
def delete_officer(request: Request, officer_id: int, user=Depends(admin_only)):
    me = current_officer(user)
    sid = me["station_id"]

    try:
        if officer_id == me["officer_id"]:
            raise RuleError("You cannot delete your own admin account.")

        with engine.begin() as conn:
            target = conn.execute(
                text("SELECT full_name FROM officer WHERE officer_id = :oid AND station_id = :sid"),
                {"oid": officer_id, "sid": sid},
            ).first()
            if not target:
                raise RuleError("Officer not found at your station.")

            has_cases = conn.execute(
                text("SELECT 1 FROM case_officer WHERE officer_id = :oid"), {"oid": officer_id}
            ).first()
            has_fir = conn.execute(
                text("SELECT 1 FROM fir WHERE registered_by = :oid"), {"oid": officer_id}
            ).first()
            has_ev = conn.execute(
                text("SELECT 1 FROM evidence WHERE collected_by = :oid"), {"oid": officer_id}
            ).first()
            has_custody = conn.execute(
                text("SELECT 1 FROM custody_log WHERE handed_from = :oid OR handed_to = :oid"), {"oid": officer_id}
            ).first()
            has_history = conn.execute(
                text("SELECT 1 FROM status_history WHERE changed_by = :oid"), {"oid": officer_id}
            ).first()

            if has_cases or has_fir or has_ev or has_custody or has_history:
                raise RuleError("Cannot delete this officer: they have historical case/investigation records which must be preserved for audit.")

            conn.execute(
                text("DELETE FROM user_account WHERE officer_id = :oid"), {"oid": officer_id}
            )
            conn.execute(
                text("DELETE FROM officer WHERE officer_id = :oid AND station_id = :sid"),
                {"oid": officer_id, "sid": sid},
            )

        flash(request, f"Officer {target.full_name} was removed from the station.", "warning")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")

    return RedirectResponse("/admin/officers", status_code=303)
