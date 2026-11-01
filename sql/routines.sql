USE efir_db;

DELIMITER $$

-- ============================================================================
-- FUNCTION 1: fn_case_duration_days
-- Computes the elapsed duration of a case in days.
-- If the case is closed, returns duration from opened_on to closed_on.
-- If still active, returns duration from opened_on to CURRENT_DATE.
-- ============================================================================
DROP FUNCTION IF EXISTS fn_case_duration_days$$
CREATE FUNCTION fn_case_duration_days(p_case_id INT)
RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_opened DATE;
    DECLARE v_closed DATE;

    SELECT opened_on, closed_on 
    INTO v_opened, v_closed
    FROM case_file 
    WHERE case_id = p_case_id;

    IF v_opened IS NULL THEN
        RETURN NULL;
    END IF;

    IF v_closed IS NOT NULL THEN
        RETURN DATEDIFF(v_closed, v_opened);
    ELSE
        RETURN DATEDIFF(CURRENT_DATE, v_opened);
    END IF;
END$$

-- ============================================================================
-- FUNCTION 2: fn_current_evidence_holder
-- Returns the officer_id of the officer who currently has physical custody 
-- of a given evidence item based on the latest custody transfer log.
-- If no handovers have occurred, returns the officer who originally collected it.
-- ============================================================================
DROP FUNCTION IF EXISTS fn_current_evidence_holder$$
CREATE FUNCTION fn_current_evidence_holder(p_evidence_id INT)
RETURNS INT
READS SQL DATA
BEGIN
    DECLARE v_holder INT;

    -- Check latest recipient in custody log
    SELECT handed_to INTO v_holder
    FROM custody_log
    WHERE evidence_id = p_evidence_id
    ORDER BY seq_no DESC
    LIMIT 1;

    -- If never handed over, holder is the collecting officer
    IF v_holder IS NULL THEN
        SELECT collected_by INTO v_holder
        FROM evidence
        WHERE evidence_id = p_evidence_id;
    END IF;

    RETURN v_holder;
END$$

-- ============================================================================
-- PROCEDURE 1: sp_register_fir
-- Atomically converts an UNDER_REVIEW complaint into a registered FIR and 
-- initializes an active case file, assigns the registering officer as LEAD,
-- and creates the initial status history record.
-- ============================================================================
DROP PROCEDURE IF EXISTS sp_register_fir$$
CREATE PROCEDURE sp_register_fir(
    IN  p_complaint_id INT,
    IN  p_officer_id   INT,
    IN  p_sections     VARCHAR(255),
    OUT p_fir_id       INT,
    OUT p_case_id      INT
)
BEGIN
    DECLARE v_status VARCHAR(20);
    DECLARE v_station_id INT;
    DECLARE v_officer_station INT;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    -- 1. Validate complaint exists and lock it
    SELECT status, station_id INTO v_status, v_station_id
    FROM complaint 
    WHERE complaint_id = p_complaint_id 
    FOR UPDATE;

    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Complaint does not exist.';
    END IF;

    IF v_status <> 'UNDER_REVIEW' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Only a complaint that is UNDER_REVIEW can be registered as an FIR.';
    END IF;

    -- 2. Validate officer station match
    SELECT station_id INTO v_officer_station
    FROM officer 
    WHERE officer_id = p_officer_id;

    IF v_officer_station IS NULL OR v_officer_station <> v_station_id THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Officer does not belong to the police station handling this complaint.';
    END IF;

    -- 3. Insert FIR record
    INSERT INTO fir (complaint_id, registered_by, sections)
    VALUES (p_complaint_id, p_officer_id, p_sections);
    SET p_fir_id = LAST_INSERT_ID();

    -- 4. Update complaint status
    UPDATE complaint 
    SET status = 'REGISTERED' 
    WHERE complaint_id = p_complaint_id;

    -- 5. Open new case file
    INSERT INTO case_file (fir_id) 
    VALUES (p_fir_id);
    SET p_case_id = LAST_INSERT_ID();

    -- 6. Assign registering officer as LEAD
    INSERT INTO case_officer (case_id, officer_id, role)
    VALUES (p_case_id, p_officer_id, 'LEAD');

    -- 7. Initialize status history
    INSERT INTO status_history (case_id, seq_no, new_status, changed_by)
    VALUES (p_case_id, 1, 'OPEN', p_officer_id);

    COMMIT;
END$$

-- ============================================================================
-- PROCEDURE 2: sp_reassign_lead_officer
-- Atomically reassigns the lead investigating officer of an active case to
-- another officer at the same police station.
-- ============================================================================
DROP PROCEDURE IF EXISTS sp_reassign_lead_officer$$
CREATE PROCEDURE sp_reassign_lead_officer(
    IN p_case_id     INT,
    IN p_new_lead_id INT
)
BEGIN
    DECLARE v_status VARCHAR(25);
    DECLARE v_station_id INT;
    DECLARE v_officer_station INT;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    -- 1. Validate case and ensure it is not closed
    SELECT cf.status, c.station_id INTO v_status, v_station_id
    FROM case_file cf
    JOIN fir f       ON f.fir_id       = cf.fir_id
    JOIN complaint c ON c.complaint_id = f.complaint_id
    WHERE cf.case_id = p_case_id
    FOR UPDATE OF cf;

    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Case not found.';
    END IF;

    IF v_status = 'CLOSED' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Cannot reassign lead officer: case is already closed.';
    END IF;

    -- 2. Validate new officer belongs to the same police station
    SELECT station_id INTO v_officer_station
    FROM officer
    WHERE officer_id = p_new_lead_id;

    IF v_officer_station IS NULL OR v_officer_station <> v_station_id THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'New lead officer must belong to the same police station as the case.';
    END IF;

    -- 3. Demote existing lead to assisting
    UPDATE case_officer
    SET role = 'ASSISTING'
    WHERE case_id = p_case_id AND role = 'LEAD';

    -- 4. Set new lead officer (promote if already on team, otherwise insert)
    IF EXISTS (SELECT 1 FROM case_officer WHERE case_id = p_case_id AND officer_id = p_new_lead_id) THEN
        UPDATE case_officer
        SET role = 'LEAD'
        WHERE case_id = p_case_id AND officer_id = p_new_lead_id;
    ELSE
        INSERT INTO case_officer (case_id, officer_id, role, assigned_on)
        VALUES (p_case_id, p_new_lead_id, 'LEAD', CURRENT_DATE);
    END IF;

    COMMIT;
END$$

DELIMITER ;
