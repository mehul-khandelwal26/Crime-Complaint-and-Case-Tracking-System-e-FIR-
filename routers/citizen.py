from datetime import datetime
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import SQLAlchemyError

from auth import require_role
from db import fetch_all, fetch_one, execute
from templates import templates

router = APIRouter(prefix="/citizen")

CASE_STAGES = ["OPEN", "UNDER_INVESTIGATION", "CHARGESHEET_FILED", "IN_TRIAL", "CLOSED"]


@router.get("")
def dashboard(request: Request, user=Depends(require_role("CITIZEN"))):
    stats = fetch_one(
        """
        SELECT COUNT(*)                                  AS total,
               COALESCE(SUM(status = 'FILED'), 0)        AS filed,
               COALESCE(SUM(status = 'UNDER_REVIEW'), 0) AS under_review,
               COALESCE(SUM(status = 'REGISTERED'), 0)   AS registered,
               COALESCE(SUM(status = 'REJECTED'), 0)     AS rejected
        FROM complaint
        WHERE person_id = :pid
        """,
        {"pid": user["person_id"]},
    )
    return templates.TemplateResponse(
        request, "citizen/dashboard.html", {"user": user, "stats": stats}
    )


@router.get("/complaints")
def my_complaints(request: Request, user=Depends(require_role("CITIZEN"))):
    complaints = fetch_all(
        """
        SELECT c.complaint_id, c.filed_at, c.status,
               ct.name AS crime_type, ps.name AS station,
               f.fir_id, cf.case_id, cf.status AS case_status
        FROM complaint c
        JOIN crime_type ct     ON ct.type_id    = c.type_id
        JOIN police_station ps ON ps.station_id = c.station_id
        LEFT JOIN fir f        ON f.complaint_id = c.complaint_id
        LEFT JOIN case_file cf ON cf.fir_id      = f.fir_id
        WHERE c.person_id = :pid
        ORDER BY c.filed_at DESC
        """,
        {"pid": user["person_id"]},
    )
    return templates.TemplateResponse(
        request, "citizen/complaints.html", {"user": user, "complaints": complaints}
    )


def _render_form(request, user, error=None, form=None, status_code=200):
    return templates.TemplateResponse(
        request,
        "citizen/new_complaint.html",
        {
            "user": user,
            "error": error,
            "form": form or {},
            "crime_types": fetch_all("SELECT type_id, name, severity FROM crime_type ORDER BY name"),
            "stations": fetch_all("SELECT station_id, name FROM police_station ORDER BY name"),
            "max_dt": datetime.now().strftime("%Y-%m-%dT%H:%M"),
        },
        status_code=status_code,
    )


@router.get("/complaints/new")
def new_complaint_page(request: Request, user=Depends(require_role("CITIZEN"))):
    return _render_form(request, user)


@router.post("/complaints/new")
def create_complaint(
    request: Request,
    type_id: int = Form(...),
    station_id: int = Form(...),
    incident_at: str = Form(...),
    location: str = Form(...),
    description: str = Form(...),
    estimated_loss: str = Form("0"),
    user=Depends(require_role("CITIZEN")),
):
    form = {
        "type_id": str(type_id), "station_id": str(station_id), "incident_at": incident_at,
        "location": location, "description": description, "estimated_loss": estimated_loss,
    }

    try:
        incident_dt = datetime.fromisoformat(incident_at)
    except ValueError:
        return _render_form(request, user, "Please enter a valid incident date and time.", form, 400)

    if incident_dt > datetime.now():
        return _render_form(request, user, "The incident time cannot be in the future.", form, 400)

    try:
        loss = Decimal(estimated_loss.strip() or "0")
    except InvalidOperation:
        return _render_form(request, user, "Estimated loss must be a number.", form, 400)
    if not loss.is_finite() or loss < 0 or loss >= Decimal("10000000000"):
        return _render_form(request, user, "Estimated loss must be zero or a positive amount.", form, 400)

    if not location.strip() or not description.strip():
        return _render_form(request, user, "Location and description are required.", form, 400)

    try:
        complaint_id = execute(
            """
            INSERT INTO complaint
                (person_id, station_id, type_id, incident_at, location, description, estimated_loss)
            VALUES (:pid, :sid, :tid, :inc, :loc, :descr, :loss)
            """,
            {
                "pid": user["person_id"],     
                "sid": station_id,
                "tid": type_id,
                "inc": incident_dt,
                "loc": location.strip(),
                "descr": description.strip(),
                "loss": loss,
            },
        )
    except SQLAlchemyError:
        return _render_form(
            request, user,
            "Could not save the complaint. Please check the details and try again.", form, 400,
        )

    return RedirectResponse(f"/citizen/complaints/{complaint_id}?filed=1", status_code=303)


@router.get("/complaints/{complaint_id}")
def complaint_detail(
    request: Request, complaint_id: int, filed: str = "",
    user=Depends(require_role("CITIZEN")),
):
    c = fetch_one(
        """
        SELECT c.complaint_id, c.filed_at, c.incident_at, c.location, c.description,
               c.estimated_loss, c.status,
               ct.name AS crime_type, ct.bns_section,
               ps.name AS station,
               f.fir_id, f.registered_at, f.sections,
               cf.case_id, cf.status AS case_status, cf.opened_on, cf.closed_on
        FROM complaint c
        JOIN crime_type ct     ON ct.type_id    = c.type_id
        JOIN police_station ps ON ps.station_id = c.station_id
        LEFT JOIN fir f        ON f.complaint_id = c.complaint_id
        LEFT JOIN case_file cf ON cf.fir_id      = f.fir_id
        WHERE c.complaint_id = :cid AND c.person_id = :pid
        """,
        {"cid": complaint_id, "pid": user["person_id"]},
    )
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    history, hearings, lead = [], [], None
    case_idx = -1
    if c["case_id"]:
        case_idx = CASE_STAGES.index(c["case_status"])
        history = fetch_all(
            """
            SELECT sh.seq_no, sh.old_status, sh.new_status, sh.changed_at, o.full_name AS changed_by
            FROM status_history sh
            JOIN officer o ON o.officer_id = sh.changed_by
            WHERE sh.case_id = :cid
            ORDER BY sh.seq_no
            """,
            {"cid": c["case_id"]},
        )
        hearings = fetch_all(
            """
            SELECT h.hearing_date, h.outcome, ct.name AS court, ct.city
            FROM hearing h
            JOIN court ct ON ct.court_id = h.court_id
            WHERE h.case_id = :cid
            ORDER BY h.hearing_date
            """,
            {"cid": c["case_id"]},
        )
        lead = fetch_one(
            """
            SELECT o.full_name, o.rank_title, o.phone
            FROM case_officer co
            JOIN officer o ON o.officer_id = co.officer_id
            WHERE co.case_id = :cid AND co.role = 'LEAD'
            """,
            {"cid": c["case_id"]},
        )

    return templates.TemplateResponse(
        request,
        "citizen/complaint_detail.html",
        {
            "user": user, "c": c, "history": history, "hearings": hearings, "lead": lead,
            "stages": CASE_STAGES, "case_idx": case_idx, "just_filed": filed == "1",
            "now": datetime.now(),
        },
    )