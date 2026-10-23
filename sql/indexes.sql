USE efir_db;

CREATE INDEX idx_complaint_status_filed ON complaint (status, filed_at);

CREATE INDEX idx_complaint_person_filed ON complaint (person_id, filed_at);

CREATE INDEX idx_complaint_hotspot ON complaint (station_id, type_id, incident_at);

CREATE INDEX idx_case_status_opened ON case_file (status, opened_on);

CREATE INDEX idx_hearing_date ON hearing (hearing_date);

CREATE INDEX idx_hearing_case_date ON hearing (case_id, hearing_date);

CREATE INDEX idx_history_case_changed ON status_history (case_id, changed_at);

CREATE INDEX idx_party_role_person ON case_party (role, person_id);

CREATE INDEX idx_caseofficer_officer_role ON case_officer (officer_id, role);

CREATE INDEX idx_evidence_case_collected ON evidence (case_id, collected_at);

CREATE INDEX idx_person_name ON person (full_name);