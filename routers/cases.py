from datetime import datetime

from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from db import engine, fetch_all, fetch_one
from helpers import flash, trigger_message
from templates import templates
from routers.officer import staff, current_officer, RuleError

router = APIRouter(prefix="/officer/cases")

STAGES = ["OPEN", "UNDER_INVESTIGATION", "CHARGESHEET_FILED", "IN_TRIAL", "CLOSED"]

PARTY_ROLES = ["VICTIM", "WITNESS", "ACCUSED", "SUSPECT"]
EVIDENCE_TYPES = ["PHYSICAL", "DIGITAL", "DOCUMENT", "PHOTO_VIDEO", "FORENSIC"]
MAX_TEXT = 255          

MINE = ("EXISTS (SELECT 1 FROM case_officer co "
        "WHERE co.case_id = cf.case_id AND co.officer_id = :oid)")

CASE_FILTERS = {
    "mine":   ("My cases",       f"cf.status <> 'CLOSED' AND {MINE}"),
    "active": ("Station active", "cf.status <> 'CLOSED'"),
    "closed": ("Closed",         "cf.status = 'CLOSED'"),
    "all":    ("All",            "1 = 1"),
}


def back(case_id: int, anchor: str = "") -> RedirectResponse:
    """Every POST ends by sending the browser back to the case page (303 = 'now do a GET')."""
    return RedirectResponse(f"/officer/cases/{case_id}{anchor}", status_code=303)


def db_message(error, duplicate_text: str = "That record already exists.") -> str:
    """Turn a database error into a friendly sentence. 1062 = duplicate key; 1644 = our triggers."""
    orig = getattr(error, "orig", None)
    args = getattr(orig, "args", ())
    if args and args[0] == 1062:
        return duplicate_text
    return trigger_message(error)


def guard_case(conn, case_id: int, officer: dict, user: dict):
    """
    Common checks for every data-entry action. Runs INSIDE the caller's transaction.
      1. The case exists and belongs to this officer's station (and its row is locked).
      2. The user is an assigned officer or an admin.
      3. The case is not closed.
    Locking the case row also means nobody can close the case at the same moment
    we are adding a hearing to it.
    """
    row = conn.execute(
        text("""SELECT cf.status, cf.opened_on
                FROM case_file cf
                JOIN fir f       ON f.fir_id       = cf.fir_id
                JOIN complaint c ON c.complaint_id = f.complaint_id
                WHERE cf.case_id = :cid AND c.station_id = :sid
                FOR UPDATE OF cf"""),
        {"cid": case_id, "sid": officer["station_id"]},
    ).first()
    if row is None:
        raise RuleError("Case not found at your station.")

    if user["role"] != "ADMIN":
        assigned = conn.execute(
            text("SELECT 1 FROM case_officer WHERE case_id = :cid AND officer_id = :oid"),
            {"cid": case_id, "oid": officer["officer_id"]},
        ).first()
        if not assigned:
            raise RuleError("Only officers assigned to this case, or the station head, can change it.")

    if row.status == "CLOSED":
        raise RuleError("This case is closed, so nothing more can be added to it.")
    return row


def parse_datetime_local(value: str, label: str) -> datetime:
    """Browsers send <input type="datetime-local"> as 'YYYY-MM-DDTHH:MM'."""
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%dT%H:%M")
    except ValueError:
        raise RuleError(f"Please enter a valid {label}.")


@router.get("")
def case_list(request: Request, view: str = "mine", user=Depends(staff)):
    officer = current_officer(user)
    if view not in CASE_FILTERS:
        view = "mine"
    _, where = CASE_FILTERS[view]
    params = {"sid": officer["station_id"], "oid": officer["officer_id"]}

    cases = fetch_all(
        f"""
        SELECT cf.case_id, cf.status, cf.opened_on, f.fir_id,
               ct.name AS crime_type, ct.severity, p.full_name AS complainant,
               (SELECT o.full_name
                  FROM case_officer co JOIN officer o ON o.officer_id = co.officer_id
                 WHERE co.case_id = cf.case_id AND co.role = 'LEAD')          AS lead_name,
               (SELECT MAX(sh.changed_at) FROM status_history sh
                 WHERE sh.case_id = cf.case_id)                               AS last_update,
               (SELECT COUNT(*) FROM hearing h
                 WHERE h.case_id = cf.case_id AND h.hearing_date > NOW())     AS upcoming,
               {MINE}                                                         AS is_mine
        FROM case_file cf
        JOIN fir f         ON f.fir_id       = cf.fir_id
        JOIN complaint c   ON c.complaint_id = f.complaint_id
        JOIN crime_type ct ON ct.type_id     = c.type_id
        JOIN person p      ON p.person_id    = c.person_id
        WHERE c.station_id = :sid AND {where}
        ORDER BY cf.case_id DESC
        """,
        params,
    )

    counts = fetch_one(
        f"""
        SELECT COUNT(*)                                              AS n_all,
               COALESCE(SUM(cf.status <> 'CLOSED' AND {MINE}), 0)   AS n_mine,
               COALESCE(SUM(cf.status <> 'CLOSED'), 0)              AS n_active,
               COALESCE(SUM(cf.status = 'CLOSED'), 0)               AS n_closed
        FROM case_file cf
        JOIN fir f       ON f.fir_id       = cf.fir_id
        JOIN complaint c ON c.complaint_id = f.complaint_id
        WHERE c.station_id = :sid
        """,
        params,
    )
    count_key = {"mine": "n_mine", "active": "n_active", "closed": "n_closed", "all": "n_all"}
    tabs = []
    for key, (label, _where) in CASE_FILTERS.items():
        tabs.append({"key": key, "label": label, "count": counts[count_key[key]]})

    return templates.TemplateResponse(
        request, "officer/cases.html",
        {"user": user, "officer": officer, "cases": cases, "tabs": tabs,
         "current": view, "now": datetime.now()},
    )


@router.get("/{case_id}")
def case_detail(request: Request, case_id: int, user=Depends(staff)):
    officer = current_officer(user)

    case = fetch_one(
        """
        SELECT cf.case_id, cf.status, cf.opened_on, cf.closed_on,
               f.fir_id, f.registered_at, f.sections,
               c.complaint_id, c.location, c.incident_at, c.description, c.estimated_loss,
               ct.name AS crime_type, ct.severity, ct.bns_section,
               p.full_name AS complainant
        FROM case_file cf
        JOIN fir f         ON f.fir_id       = cf.fir_id
        JOIN complaint c   ON c.complaint_id = f.complaint_id
        JOIN crime_type ct ON ct.type_id     = c.type_id
        JOIN person p      ON p.person_id    = c.person_id
        WHERE cf.case_id = :cid AND c.station_id = :sid
        """,
        {"cid": case_id, "sid": officer["station_id"]},
    )
    if not case:
        raise HTTPException(status_code=404, detail="Case not found at your station.")

    officers = fetch_all(
        """
        SELECT o.officer_id, o.full_name, o.rank_title, co.role, co.assigned_on
        FROM case_officer co JOIN officer o ON o.officer_id = co.officer_id
        WHERE co.case_id = :cid
        ORDER BY co.role = 'LEAD' DESC, co.assigned_on
        """,
        {"cid": case_id},
    )
    parties = fetch_all(
        """
        SELECT cp.role, cp.added_on, p.full_name, p.phone
        FROM case_party cp JOIN person p ON p.person_id = cp.person_id
        WHERE cp.case_id = :cid
        ORDER BY FIELD(cp.role, 'VICTIM', 'ACCUSED', 'SUSPECT', 'WITNESS'), p.full_name
        """,
        {"cid": case_id},
    )
    evidence = fetch_all(
        """
        SELECT e.evidence_id, e.evidence_type, e.description, e.collected_at,
               oc.full_name AS collected_by,
               (SELECT COUNT(*) FROM custody_log cl
                 WHERE cl.evidence_id = e.evidence_id)                         AS handovers,
               COALESCE(
                 (SELECT oh.full_name
                    FROM custody_log cl JOIN officer oh ON oh.officer_id = cl.handed_to
                   WHERE cl.evidence_id = e.evidence_id
                   ORDER BY cl.seq_no DESC LIMIT 1),
                 oc.full_name)                                                 AS holder
        FROM evidence e JOIN officer oc ON oc.officer_id = e.collected_by
        WHERE e.case_id = :cid
        ORDER BY e.collected_at
        """,
        {"cid": case_id},
    )
    hearings = fetch_all(
        """
        SELECT h.hearing_id, h.hearing_date, h.outcome, ct.name AS court, ct.city
        FROM hearing h JOIN court ct ON ct.court_id = h.court_id
        WHERE h.case_id = :cid
        ORDER BY h.hearing_date
        """,
        {"cid": case_id},
    )
    history = fetch_all(
        """
        SELECT sh.seq_no, sh.old_status, sh.new_status, sh.changed_at, o.full_name AS changed_by
        FROM status_history sh JOIN officer o ON o.officer_id = sh.changed_by
        WHERE sh.case_id = :cid
        ORDER BY sh.seq_no DESC
        """,
        {"cid": case_id},
    )

    people = fetch_all("SELECT person_id, full_name, phone FROM person ORDER BY full_name")
    courts = fetch_all("SELECT court_id, name, city FROM court ORDER BY city, name")
    station_officers = fetch_all(
        """SELECT officer_id, full_name, rank_title FROM officer
           WHERE station_id = :sid ORDER BY full_name""",
        {"sid": officer["station_id"]},
    )

    now = datetime.now()
    idx = STAGES.index(case["status"])
    next_stage = STAGES[idx + 1] if idx < len(STAGES) - 1 else None
    is_assigned = any(o["officer_id"] == officer["officer_id"] for o in officers)
    can_advance = bool(next_stage) and (user["role"] == "ADMIN" or is_assigned)

    can_edit = case["status"] != "CLOSED" and (user["role"] == "ADMIN" or is_assigned)
    upcoming = sum(1 for h in hearings if h["hearing_date"] > now)

    return templates.TemplateResponse(
        request, "officer/case_detail.html",
        {
            "user": user, "officer": officer, "case": case,
            "officers": officers, "parties": parties, "evidence": evidence,
            "hearings": hearings, "history": history,
            "people": people, "courts": courts, "station_officers": station_officers,
            "party_roles": PARTY_ROLES, "evidence_types": EVIDENCE_TYPES,
            "max_text": MAX_TEXT,
            "stages": STAGES, "case_idx": idx, "next_stage": next_stage,
            "can_advance": can_advance, "can_edit": can_edit,
            "upcoming": upcoming, "now": now,
        },
    )


@router.post("/{case_id}/advance")
def advance_case(
    request: Request, case_id: int,
    from_status: str = Form(...),      
    user=Depends(staff),
):
    officer = current_officer(user)
    oid = officer["officer_id"]

    try:
        with engine.begin() as conn:       
            row = conn.execute(
                text("""SELECT cf.status
                        FROM case_file cf
                        JOIN fir f       ON f.fir_id       = cf.fir_id
                        JOIN complaint c ON c.complaint_id = f.complaint_id
                        WHERE cf.case_id = :cid AND c.station_id = :sid
                        FOR UPDATE OF cf"""),
                {"cid": case_id, "sid": officer["station_id"]},
            ).first()
            if row is None:
                raise RuleError("Case not found at your station.")

            if user["role"] != "ADMIN":
                assigned = conn.execute(
                    text("SELECT 1 FROM case_officer WHERE case_id = :cid AND officer_id = :oid"),
                    {"cid": case_id, "oid": oid},
                ).first()
                if not assigned:
                    raise RuleError("Only officers assigned to this case, or the station head, can change its status.")

            current = row.status
            if current != from_status:
                raise RuleError(f"This case is now {current.replace('_', ' ')}. Please review it again.")

            idx = STAGES.index(current)
            if idx == len(STAGES) - 1:
                raise RuleError("This case is already closed.")
            new_status = STAGES[idx + 1]       

            if new_status == "CLOSED":
                conn.execute(
                    text("UPDATE case_file SET status = :s, closed_on = CURDATE() WHERE case_id = :cid"),
                    {"s": new_status, "cid": case_id},
                )
            else:
                conn.execute(
                    text("UPDATE case_file SET status = :s WHERE case_id = :cid"),
                    {"s": new_status, "cid": case_id},
                )

            conn.execute(
                text("""INSERT INTO status_history (case_id, seq_no, new_status, changed_by)
                        VALUES (:cid, 1, :s, :oid)"""),
                {"cid": case_id, "s": new_status, "oid": oid},
            )

        flash(request, f"CASE-{case_id} moved to {new_status.replace('_', ' ')}.")

    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")

    return RedirectResponse(f"/officer/cases/{case_id}", status_code=303)

@router.post("/{case_id}/parties")
def add_party(
    request: Request, case_id: int,
    role: str = Form(...),
    mode: str = Form("existing"),
    person_id: int | None = Form(None),
    full_name: str = Form(""),
    address: str = Form(""),
    phone: str = Form(""),
    gender: str = Form(""),
    user=Depends(staff),
):
    officer = current_officer(user)
    try:
        if role not in PARTY_ROLES:
            raise RuleError("Please choose a valid role.")

        with engine.begin() as conn:
            guard_case(conn, case_id, officer, user)

            if mode == "new":
                name = full_name.strip()
                addr = address.strip()
                ph = phone.strip() or None
                gen = gender.strip() if gender.strip() in ("M", "F", "O") else None

                if not name:
                    raise RuleError("Full name is required to record a new person.")
                if not addr:
                    raise RuleError("Address or last known location is required.")

                pid = None
                if ph:
                    existing = conn.execute(
                        text("SELECT person_id FROM person WHERE phone = :p"), {"p": ph}
                    ).first()
                    if existing:
                        pid = existing.person_id

                if not pid:
                    pid = conn.execute(
                        text("""INSERT INTO person (full_name, dob, gender, phone, email, address)
                                VALUES (:name, NULL, :gender, :phone, NULL, :address)"""),
                        {"name": name, "gender": gen, "phone": ph, "address": addr},
                    ).lastrowid
            else:
                if not person_id:
                    raise RuleError("Please select a person from the list.")
                pid = person_id

            conn.execute(
                text("""INSERT INTO case_party (case_id, person_id, role, added_on)
                        VALUES (:cid, :pid, :role, CURDATE())"""),
                {"cid": case_id, "pid": pid, "role": role},
            )

        label = "New individual recorded and added" if mode == "new" else "Person added"
        flash(request, f"{label} to the case as {role.lower()}.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, db_message(e, "That person is already recorded in that role for this case."), "danger")
    return back(case_id, "#people")


@router.post("/{case_id}/evidence")
def add_evidence(
    request: Request, case_id: int,
    evidence_type: str = Form(...),
    description: str = Form(...),
    collected_at: str = Form(...),
    user=Depends(staff),
):
    officer = current_officer(user)
    try:
        if evidence_type not in EVIDENCE_TYPES:
            raise RuleError("Please choose a valid evidence type.")
        description = description.strip()
        if not description:
            raise RuleError("Please describe the evidence.")
        if len(description) > MAX_TEXT:
            raise RuleError(f"The description is too long (maximum {MAX_TEXT} characters).")
        when = parse_datetime_local(collected_at, "collection time")
        if when > datetime.now():
            raise RuleError("Evidence cannot be collected in the future.")

        with engine.begin() as conn:
            guard_case(conn, case_id, officer, user)
            conn.execute(
                text("""INSERT INTO evidence (case_id, evidence_type, description, collected_at, collected_by)
                        VALUES (:cid, :t, :d, :at, :oid)"""),
                {"cid": case_id, "t": evidence_type, "d": description,
                 "at": when, "oid": officer["officer_id"]},
            )
        flash(request, "Evidence logged.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back(case_id, "#evidence")


@router.post("/{case_id}/custody")
def add_custody(
    request: Request, case_id: int,
    evidence_id: int = Form(...),
    to_officer_id: int = Form(...),
    user=Depends(staff),
):
    officer = current_officer(user)
    try:
        with engine.begin() as conn:
            guard_case(conn, case_id, officer, user)

            ev = conn.execute(
                text("""SELECT collected_by FROM evidence
                        WHERE evidence_id = :eid AND case_id = :cid FOR UPDATE"""),
                {"eid": evidence_id, "cid": case_id},
            ).first()
            if ev is None:
                raise RuleError("That evidence item does not belong to this case.")

            last = conn.execute(
                text("""SELECT handed_to FROM custody_log
                        WHERE evidence_id = :eid ORDER BY seq_no DESC LIMIT 1"""),
                {"eid": evidence_id},
            ).first()
            from_officer = last.handed_to if last else ev.collected_by

            if to_officer_id == from_officer:
                raise RuleError("The evidence is already with that officer. Choose a different officer.")

            exists = conn.execute(
                text("SELECT 1 FROM officer WHERE officer_id = :o"), {"o": to_officer_id},
            ).first()
            if not exists:
                raise RuleError("That officer does not exist.")

            conn.execute(
                text("""INSERT INTO custody_log (evidence_id, seq_no, handed_from, handed_to, handed_at)
                        VALUES (:eid, 1, :f, :t, NOW())"""),
                {"eid": evidence_id, "f": from_officer, "t": to_officer_id},
            )
        flash(request, f"Evidence #{evidence_id} handed over. The custody log has a new entry.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back(case_id, "#evidence")


@router.post("/{case_id}/hearings")
def add_hearing(
    request: Request, case_id: int,
    court_id: int = Form(...),
    hearing_date: str = Form(...),
    user=Depends(staff),
):
    officer = current_officer(user)
    try:
        when = parse_datetime_local(hearing_date, "hearing date and time")
        with engine.begin() as conn:
            guard_case(conn, case_id, officer, user)
            conn.execute(
                text("""INSERT INTO hearing (case_id, court_id, hearing_date)
                        VALUES (:cid, :court, :d)"""),
                {"cid": case_id, "court": court_id, "d": when},
            )
        flash(request, f"Hearing scheduled for {when.strftime('%d %b %Y, %H:%M')}.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back(case_id, "#hearings")


@router.post("/{case_id}/hearings/{hearing_id}/outcome")
def record_outcome(
    request: Request, case_id: int, hearing_id: int,
    outcome: str = Form(...),
    user=Depends(staff),
):
    officer = current_officer(user)
    try:
        outcome = outcome.strip()
        if not outcome:
            raise RuleError("Please write the outcome.")
        if len(outcome) > MAX_TEXT:
            raise RuleError(f"The outcome is too long (maximum {MAX_TEXT} characters).")

        with engine.begin() as conn:
            guard_case(conn, case_id, officer, user)

            h = conn.execute(
                text("""SELECT hearing_date, outcome FROM hearing
                        WHERE hearing_id = :hid AND case_id = :cid FOR UPDATE"""),
                {"hid": hearing_id, "cid": case_id},
            ).first()
            if h is None:
                raise RuleError("That hearing does not belong to this case.")
            if h.hearing_date > datetime.now():
                raise RuleError("This hearing has not happened yet, so it has no outcome.")
            if h.outcome:
                raise RuleError("An outcome has already been recorded for this hearing.")

            conn.execute(
                text("UPDATE hearing SET outcome = :o WHERE hearing_id = :hid"),
                {"o": outcome, "hid": hearing_id},
            )
        flash(request, "Hearing outcome recorded.")
    except RuleError as e:
        flash(request, str(e), "danger")
    except SQLAlchemyError as e:
        flash(request, trigger_message(e), "danger")
    return back(case_id, "#hearings")