USE efir_db;

-- ============================================================================
-- VIEW 1: v_active_cases
-- High-level overview of currently active cases across all stations.
-- Pre-joins case, FIR, complaint, crime type, complainant, and lead officer.
-- ============================================================================
CREATE OR REPLACE VIEW v_active_cases AS
SELECT 
    cf.case_id,
    cf.status AS case_status,
    cf.opened_on,
    f.fir_id,
    f.registered_at AS fir_registered_at,
    c.complaint_id,
    ps.station_id,
    ps.name AS station_name,
    ct.type_id,
    ct.name AS crime_type,
    ct.severity,
    p.person_id AS complainant_id,
    p.full_name AS complainant_name,
    p.phone AS complainant_phone,
    (SELECT o.full_name 
     FROM case_officer co 
     JOIN officer o ON o.officer_id = co.officer_id 
     WHERE co.case_id = cf.case_id AND co.role = 'LEAD' 
     LIMIT 1) AS lead_officer_name,
    (SELECT MIN(h.hearing_date) 
     FROM hearing h 
     WHERE h.case_id = cf.case_id AND h.hearing_date > NOW()) AS next_hearing_date
FROM case_file cf
JOIN fir f             ON f.fir_id       = cf.fir_id
JOIN complaint c       ON c.complaint_id = f.complaint_id
JOIN crime_type ct     ON ct.type_id     = c.type_id
JOIN person p          ON p.person_id    = c.person_id
JOIN police_station ps ON ps.station_id = c.station_id
WHERE cf.status <> 'CLOSED';

-- ============================================================================
-- VIEW 2: v_officer_caseload
-- Summarizes investigation workloads per police officer.
-- Useful for administrators (SHO) to balance caseload distribution.
-- ============================================================================
CREATE OR REPLACE VIEW v_officer_caseload AS
SELECT 
    o.officer_id,
    o.badge_no,
    o.full_name AS officer_name,
    o.rank_title,
    ps.station_id,
    ps.name AS station_name,
    COUNT(cf.case_id) AS total_active_cases,
    COALESCE(SUM(co.role = 'LEAD' AND cf.case_id IS NOT NULL), 0) AS lead_active_cases
FROM officer o
JOIN police_station ps ON ps.station_id = o.station_id
LEFT JOIN case_officer co ON co.officer_id = o.officer_id
LEFT JOIN case_file cf    ON cf.case_id = co.case_id AND cf.status <> 'CLOSED'
GROUP BY o.officer_id, o.badge_no, o.full_name, o.rank_title, ps.station_id, ps.name;

-- ============================================================================
-- VIEW 3: v_citizen_complaint_timeline
-- Unified view showing the complete life-cycle of complaints filed by citizens,
-- from initial filing, review, FIR generation, to court hearings.
-- ============================================================================
CREATE OR REPLACE VIEW v_citizen_complaint_timeline AS
SELECT 
    c.complaint_id,
    c.person_id,
    p.full_name AS citizen_name,
    ct.name AS crime_type,
    ct.severity,
    ps.station_id,
    ps.name AS station_name,
    c.filed_at,
    c.incident_at,
    c.location,
    c.status AS complaint_status,
    c.estimated_loss,
    f.fir_id,
    f.registered_at AS fir_registered_at,
    f.sections AS legal_sections,
    cf.case_id,
    cf.status AS case_status,
    cf.opened_on AS case_opened_on,
    cf.closed_on AS case_closed_on
FROM complaint c
JOIN person p          ON p.person_id = c.person_id
JOIN crime_type ct     ON ct.type_id = c.type_id
JOIN police_station ps ON ps.station_id = c.station_id
LEFT JOIN fir f        ON f.complaint_id = c.complaint_id
LEFT JOIN case_file cf ON cf.fir_id = f.fir_id;
