from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from auth import require_role
from db import engine, fetch_all, fetch_one
from helpers import flash, trigger_message
from templates import templates

router = APIRouter(prefix="/officer")
staff = require_role("OFFICER", "ADMIN")      


class RuleError(Exception):
    """A business rule failed inside a transaction, so everything must be rolled back."""


def current_officer(user: dict) -> dict:
    """Load the logged-in officer's profile, including the station they belong to."""
    officer = fetch_one(
        """
        SELECT o.officer_id, o.full_name, o.rank_title, o.station_id, ps.name AS station
        FROM officer o
        JOIN police_station ps ON ps.station_id = o.station_id
        WHERE o.officer_id = :oid
        """,
        {"oid": user["officer_id"]},
    )
    if not officer:
        raise HTTPException(status_code=403, detail="Officer profile not found.")
    return officer


@router.get("")
def dashboard(request: Request, user=Depends(staff)):
    officer = current_officer(user)

    stats = fetch_one(
        """
        SELECT
          (SELECT COUNT(*) FROM complaint
            WHERE station_id = :sid AND status = 'FILED')                AS filed,
          (SELECT COUNT(*) FROM complaint
            WHERE station_id = :sid AND status = 'UNDER_REVIEW')         AS under_review,
          (SELECT COUNT(*)
             FROM case_file cf
             JOIN fir f       ON f.fir_id = cf.fir_id
             JOIN complaint c ON c.complaint_id = f.complaint_id
            WHERE c.station_id = :sid AND cf.status <> 'CLOSED')         AS active_cases,
          (SELECT COUNT(*)
             FROM case_officer co
             JOIN case_file cf ON cf.case_id = co.case_id
            WHERE co.officer_id = :oid AND cf.status <> 'CLOSED')        AS my_cases
        """,
        {"sid": officer["station_id"], "oid": officer["officer_id"]},
    )

    oldest = fetch_all(
        """
        SELECT c.complaint_id, c.filed_at, ct.name AS crime_type, ct.severity,
               p.full_name AS complainant, DATEDIFF(NOW(), c.filed_at) AS days_waiting
        FROM complaint c
        JOIN person p      ON p.person_id = c.person_id
        JOIN crime_type ct ON ct.type_id  = c.type_id
        WHERE c.station_id = :sid AND c.status = 'FILED'
        ORDER BY c.filed_at
        LIMIT 5
        """,
        {"sid": officer["station_id"]},
    )

    return templates.TemplateResponse(
        request, "officer/dashboard.html",
        {"user": user, "officer": officer, "stats": stats, "oldest": oldest},
    )


FILTERS = {
    "pending":      ("Needs action", "c.status IN ('FILED','UNDER_REVIEW')", "ASC"),
    "FILED":        ("New",          "c.status = 'FILED'",                   "ASC"),
    "UNDER_REVIEW": ("Under review", "c.status = 'UNDER_REVIEW'",            "ASC"),
    "decided":      ("Decided",      "c.status IN ('REGISTERED','REJECTED')", "DESC"),
    "all":          ("All",          "1 = 1",                                "DESC"),
}

@router.get("/complaints")
def complaint_queue(request: Request, status: str = "pending", user=Depends(staff)):
    officer = current_officer(user)
    if status not in FILTERS:
        status = "pending"
    _, where, direction = FILTERS[status]

    complaints = fetch_all(
        f"""
        SELECT c.complaint_id, c.filed_at, c.incident_at, c.status, c.estimated_loss,
               DATEDIFF(NOW(), c.filed_at) AS days_waiting,
               p.full_name AS complainant, ct.name AS crime_type, ct.severity, f.fir_id
        FROM complaint c
        JOIN person p      ON p.person_id = c.person_id
        JOIN crime_type ct ON ct.type_id  = c.type_id
        LEFT JOIN fir f    ON f.complaint_id = c.complaint_id
        WHERE c.station_id = :sid AND {where}
        ORDER BY c.filed_at {direction}
        """,
        {"sid": officer["station_id"]},
    )

    counts = fetch_one(
        """
        SELECT COUNT(*)                                                       AS n_all,
               COALESCE(SUM(status IN ('FILED','UNDER_REVIEW')), 0)           AS n_pending,
               COALESCE(SUM(status = 'FILED'), 0)                             AS n_filed,
               COALESCE(SUM(status = 'UNDER_REVIEW'), 0)                      AS n_review,
               COALESCE(SUM(status IN ('REGISTERED','REJECTED')), 0)          AS n_decided
        FROM complaint
        WHERE station_id = :sid
        """,
        {"sid": officer["station_id"]},
    )
    count_key = {"pending": "n_pending", "FILED": "n_filed", "UNDER_REVIEW": "n_review",
                 "decided": "n_decided", "all": "n_all"}
    tabs = []
    for key, (label, _where, _direction) in FILTERS.items():
        tabs.append({"key": key, "label": label, "count": counts[count_key[key]]})

    return templates.TemplateResponse(
        request, "officer/complaints.html",
        {"user": user, "officer": officer, "complaints": complaints,
         "tabs": tabs, "current": status},
    )


@router.get("/complaints/{complaint_id}")
def complaint_detail(request: Request, complaint_id: int, user=Depends(staff)):
    officer = current_officer(user)

    c = fetch_one(
        """
        SELECT c.complaint_id, c.filed_at, c.incident_at, c.location, c.description,
               c.estimated_loss, c.status,
               ct.name AS crime_type, ct.bns_section, ct.severity,
               p.full_name AS complainant, p.phone, p.email, p.address,
               f.fir_id, f.registered_at, f.sections, ro.full_name AS registered_by_name,
               cf.case_id, cf.status AS case_status
        FROM complaint c
        JOIN person p      ON p.person_id = c.person_id
        JOIN crime_type ct ON ct.type_id  = c.type_id
        LEFT JOIN fir f        ON f.complaint_id = c.complaint_id
        LEFT JOIN officer ro   ON ro.officer_id  = f.registered_by
        LEFT JOIN case_file cf ON cf.fir_id      = f.fir_id
        WHERE c.complaint_id = :cid AND c.station_id = :sid
        """,
        {"cid": complaint_id, "sid": officer["station_id"]},
    )
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found at your station.")

    return templates.TemplateResponse(
        request, "officer/complaint_detail.html",
        {"user": user, "officer": officer, "c": c},
    )


@router.post("/complaints/{complaint_id}/start-review")
def start_review(request: Request, complaint_id: int, user=Depends(staff)):
    officer = current_officer(user)
    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("""UPDATE complaint SET status = 'UNDER_REVIEW'
                        WHERE complaint_id = :cid AND station_id = :sid AND status = 'FILED'"""),
                {"cid": complaint_id, "sid": officer["station_id"]},
            )
            if result.rowcount == 0:
                raise RuleError("This complaint is not a new complaint at your station.")
        flash(request, f"Complaint #{complaint_id} is now under review.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return RedirectResponse(f"/officer/complaints/{complaint_id}", status_code=303)


@router.post("/complaints/{complaint_id}/reject")
def reject_complaint(request: Request, complaint_id: int, user=Depends(staff)):
    officer = current_officer(user)
    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("""UPDATE complaint SET status = 'REJECTED'
                        WHERE complaint_id = :cid AND station_id = :sid AND status = 'UNDER_REVIEW'"""),
                {"cid": complaint_id, "sid": officer["station_id"]},
            )
            if result.rowcount == 0:
                raise RuleError("Only a complaint that is under review at your station can be rejected.")
        flash(request, f"Complaint #{complaint_id} was rejected.", "warning")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return RedirectResponse(f"/officer/complaints/{complaint_id}", status_code=303)


@router.post("/complaints/{complaint_id}/register-fir")
def register_fir(
    request: Request,
    complaint_id: int,
    sections: str = Form(""),
    user=Depends(staff),
):
    officer = current_officer(user)
    oid = officer["officer_id"]

    try:
        with engine.begin() as conn:
            row = conn.execute(
                text("""SELECT status FROM complaint
                        WHERE complaint_id = :cid AND station_id = :sid FOR UPDATE"""),
                {"cid": complaint_id, "sid": officer["station_id"]},
            ).first()
            if row is None:
                raise RuleError("Complaint not found at your station.")
            if row.status != "UNDER_REVIEW":
                raise RuleError("Only a complaint that is UNDER REVIEW can be registered as an FIR.")

            fir_id = conn.execute(
                text("""INSERT INTO fir (complaint_id, registered_by, sections)
                        VALUES (:cid, :oid, :sections)"""),
                {"cid": complaint_id, "oid": oid, "sections": sections.strip() or None},
            ).lastrowid

            conn.execute(
                text("UPDATE complaint SET status = 'REGISTERED' WHERE complaint_id = :cid"),
                {"cid": complaint_id},
            )

            case_id = conn.execute(
                text("INSERT INTO case_file (fir_id) VALUES (:fid)"),
                {"fid": fir_id},
            ).lastrowid

            conn.execute(
                text("""INSERT INTO case_officer (case_id, officer_id, role)
                        VALUES (:case_id, :oid, 'LEAD')"""),
                {"case_id": case_id, "oid": oid},
            )

            conn.execute(
                text("""INSERT INTO status_history (case_id, seq_no, new_status, changed_by)
                        VALUES (:case_id, 1, 'OPEN', :oid)"""),
                {"case_id": case_id, "oid": oid},
            )

        flash(request, f"FIR-{fir_id} registered. CASE-{case_id} is now open and you are the lead officer.")

    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")

    return RedirectResponse(f"/officer/complaints/{complaint_id}", status_code=303)