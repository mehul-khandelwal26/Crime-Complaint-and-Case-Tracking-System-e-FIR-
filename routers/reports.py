from fastapi import APIRouter, Request, Depends

from auth import require_role
from db import fetch_all, fetch_one
from templates import templates
from routers.officer import current_officer

router = APIRouter(prefix="/admin/reports")
admin_only = require_role("ADMIN")

STALL_DAYS = 30         


@router.get("")
def reports(request: Request, citizen_id: int | None = None, user=Depends(admin_only)):
    officer = current_officer(user)
    sid = officer["station_id"]

    pending = fetch_all(
        """
        SELECT ps.station_id, ps.name AS station,
               COUNT(cf.case_id) AS pending,
               RANK() OVER (ORDER BY COUNT(cf.case_id) DESC) AS rnk
        FROM police_station ps
        LEFT JOIN complaint c   ON c.station_id   = ps.station_id
        LEFT JOIN fir f         ON f.complaint_id = c.complaint_id
        LEFT JOIN case_file cf  ON cf.fir_id      = f.fir_id AND cf.status <> 'CLOSED'
        GROUP BY ps.station_id, ps.name
        ORDER BY pending DESC, ps.name
        """
    )

    hotspots = fetch_all(
        """
        SELECT COALESCE(ps.area, ps.name) AS area, ps.name AS station,
               ct.name AS crime_type, ct.severity,
               DATE_FORMAT(c.incident_at, '%Y-%m') AS ym,
               COUNT(*) AS n
        FROM complaint c
        JOIN police_station ps ON ps.station_id = c.station_id
        JOIN crime_type ct     ON ct.type_id    = c.type_id
        WHERE c.status <> 'REJECTED'
        GROUP BY ps.station_id, ps.area, ps.name, ct.type_id, ct.name, ct.severity, ym
        ORDER BY n DESC, ym DESC, ps.name
        LIMIT 10
        """
    )

    caseload = fetch_all(
        """
        SELECT o.officer_id, o.full_name, o.rank_title,
               COUNT(cf.case_id) AS active_cases,
               COALESCE(SUM(co.role = 'LEAD' AND cf.case_id IS NOT NULL), 0) AS lead_cases
        FROM officer o
        LEFT JOIN case_officer co ON co.officer_id = o.officer_id
        LEFT JOIN case_file cf    ON cf.case_id = co.case_id AND cf.status <> 'CLOSED'
        WHERE o.station_id = :sid
        GROUP BY o.officer_id, o.full_name, o.rank_title
        ORDER BY active_cases DESC, o.full_name
        """,
        {"sid": sid},
    )

    avg_fir = fetch_all(
        """
        SELECT ps.station_id, ps.name AS station,
               COUNT(f.fir_id) AS firs,
               ROUND(AVG(TIMESTAMPDIFF(HOUR, c.filed_at, f.registered_at)) / 24, 1) AS avg_days
        FROM police_station ps
        LEFT JOIN complaint c ON c.station_id   = ps.station_id
        LEFT JOIN fir f       ON f.complaint_id = c.complaint_id
        GROUP BY ps.station_id, ps.name
        ORDER BY avg_days IS NULL, avg_days, ps.name
        """
    )

    repeat = fetch_all(
        """
        SELECT p.person_id, p.full_name, p.phone,
               COUNT(DISTINCT cp.case_id) AS n_cases,
               GROUP_CONCAT(DISTINCT CONCAT('CASE-', cp.case_id)
                            ORDER BY cp.case_id SEPARATOR ', ') AS cases
        FROM case_party cp
        JOIN person p ON p.person_id = cp.person_id
        WHERE cp.role = 'ACCUSED'
        GROUP BY p.person_id, p.full_name, p.phone
        HAVING COUNT(DISTINCT cp.case_id) > 1
        ORDER BY n_cases DESC, p.full_name
        """
    )

    stalled = fetch_all(
        """
        SELECT x.*, DATEDIFF(NOW(), x.last_activity) AS days_idle
        FROM (
            SELECT cf.case_id, cf.status, cf.opened_on, ct.name AS crime_type,
                   (SELECT o.full_name FROM case_officer co
                      JOIN officer o ON o.officer_id = co.officer_id
                     WHERE co.case_id = cf.case_id AND co.role = 'LEAD') AS lead_name,
                   GREATEST(
                     COALESCE((SELECT MAX(sh.changed_at) FROM status_history sh
                                WHERE sh.case_id = cf.case_id), CAST(cf.opened_on AS DATETIME)),
                     COALESCE((SELECT MAX(e.collected_at) FROM evidence e
                                WHERE e.case_id = cf.case_id), CAST(cf.opened_on AS DATETIME)),
                     COALESCE((SELECT MAX(cl.handed_at) FROM custody_log cl
                                JOIN evidence e ON e.evidence_id = cl.evidence_id
                               WHERE e.case_id = cf.case_id), CAST(cf.opened_on AS DATETIME)),
                     COALESCE((SELECT MAX(h.hearing_date) FROM hearing h
                                WHERE h.case_id = cf.case_id AND h.hearing_date <= NOW()),
                              CAST(cf.opened_on AS DATETIME))
                   ) AS last_activity
            FROM case_file cf
            JOIN fir f         ON f.fir_id       = cf.fir_id
            JOIN complaint c   ON c.complaint_id = f.complaint_id
            JOIN crime_type ct ON ct.type_id     = c.type_id
            WHERE c.station_id = :sid AND cf.status <> 'CLOSED'
        ) x
        WHERE x.last_activity <= DATE_SUB(NOW(), INTERVAL :days DAY)
        ORDER BY x.last_activity
        """,
        {"sid": sid, "days": STALL_DAYS},
    )

    hearings = fetch_all(
        """
        SELECT h.hearing_id, h.hearing_date, h.case_id,
               ct.name AS court, ct.city, cty.name AS crime_type
        FROM hearing h
        JOIN court ct        ON ct.court_id    = h.court_id
        JOIN case_file cf    ON cf.case_id     = h.case_id
        JOIN fir f           ON f.fir_id       = cf.fir_id
        JOIN complaint c     ON c.complaint_id = f.complaint_id
        JOIN crime_type cty  ON cty.type_id    = c.type_id
        WHERE c.station_id = :sid AND h.hearing_date > NOW()
        ORDER BY h.hearing_date
        LIMIT 15
        """,
        {"sid": sid},
    )

    citizens = fetch_all(
        """
        SELECT DISTINCT p.person_id, p.full_name
        FROM person p JOIN complaint c ON c.person_id = p.person_id
        WHERE c.station_id = :sid
        ORDER BY p.full_name
        """,
        {"sid": sid},
    )
    citizen_name, citizen_rows = None, []
    if citizen_id is not None:
        citizen_rows = fetch_all(
            """
            SELECT c.complaint_id, c.filed_at, c.status AS complaint_status,
                   ct.name AS crime_type, f.fir_id, cf.case_id, cf.status AS case_status
            FROM complaint c
            JOIN crime_type ct     ON ct.type_id     = c.type_id
            LEFT JOIN fir f        ON f.complaint_id = c.complaint_id
            LEFT JOIN case_file cf ON cf.fir_id      = f.fir_id
            WHERE c.person_id = :pid AND c.station_id = :sid
            ORDER BY c.filed_at DESC
            """,
            {"pid": citizen_id, "sid": sid},
        )
        who = fetch_one("SELECT full_name FROM person WHERE person_id = :pid", {"pid": citizen_id})
        citizen_name = who["full_name"] if who else None

    loss = fetch_all(
        """
        SELECT ps.station_id, ps.name AS station,
               COUNT(c.complaint_id) AS complaints,
               COALESCE(SUM(c.estimated_loss), 0) AS total_loss
        FROM police_station ps
        LEFT JOIN complaint c ON c.station_id = ps.station_id AND c.status <> 'REJECTED'
        GROUP BY ps.station_id, ps.name
        ORDER BY total_loss DESC, ps.name
        """
    )
    loss_total = sum(r["total_loss"] for r in loss)
    loss_count = sum(r["complaints"] for r in loss)

    return templates.TemplateResponse(
        request, "admin/reports.html",
        {
            "user": user, "officer": officer, "stall_days": STALL_DAYS,
            "pending": pending, "hotspots": hotspots, "caseload": caseload,
            "avg_fir": avg_fir, "repeat": repeat, "stalled": stalled,
            "hearings": hearings, "citizens": citizens, "citizen_id": citizen_id,
            "citizen_name": citizen_name, "citizen_rows": citizen_rows,
            "loss": loss, "loss_total": loss_total, "loss_count": loss_count,
        },
    )