USE efir_db;

DROP TRIGGER IF EXISTS trg_complaint_bi;
DROP TRIGGER IF EXISTS trg_complaint_bu;
DROP TRIGGER IF EXISTS trg_fir_bi;
DROP TRIGGER IF EXISTS trg_case_bi;
DROP TRIGGER IF EXISTS trg_case_bu;
DROP TRIGGER IF EXISTS trg_hearing_bi;
DROP TRIGGER IF EXISTS trg_hearing_bu;
DROP TRIGGER IF EXISTS trg_party_bi;
DROP TRIGGER IF EXISTS trg_party_bu;
DROP TRIGGER IF EXISTS trg_custody_bi;
DROP TRIGGER IF EXISTS trg_custody_bu;
DROP TRIGGER IF EXISTS trg_custody_bd;
DROP TRIGGER IF EXISTS trg_history_bi;
DROP TRIGGER IF EXISTS trg_history_bu;
DROP TRIGGER IF EXISTS trg_history_bd;

DELIMITER $$

CREATE TRIGGER trg_complaint_bi
BEFORE INSERT ON complaint
FOR EACH ROW
BEGIN
    IF NEW.status <> 'FILED' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A new complaint must start with status FILED';
    END IF;
END$$

CREATE TRIGGER trg_complaint_bu
BEFORE UPDATE ON complaint
FOR EACH ROW
BEGIN
    IF NEW.status <> OLD.status THEN
        IF OLD.status IN ('REGISTERED','REJECTED') THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Complaint is REGISTERED/REJECTED and can never change status';
        ELSEIF OLD.status = 'FILED' AND NEW.status <> 'UNDER_REVIEW' THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A FILED complaint can only move to UNDER_REVIEW';
        ELSEIF OLD.status = 'UNDER_REVIEW' AND NEW.status NOT IN ('REGISTERED','REJECTED') THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'An UNDER_REVIEW complaint can only become REGISTERED or REJECTED';
        END IF;

        IF NEW.status = 'REGISTERED'
           AND NOT EXISTS (SELECT 1 FROM fir WHERE complaint_id = OLD.complaint_id) THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Cannot mark REGISTERED: no FIR exists for this complaint';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_fir_bi
BEFORE INSERT ON fir
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(20);
    SELECT status INTO v_status FROM complaint WHERE complaint_id = NEW.complaint_id;
    IF v_status IS NULL OR v_status <> 'UNDER_REVIEW' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'An FIR can only be registered for a complaint that is UNDER_REVIEW';
    END IF;
END$$

CREATE TRIGGER trg_case_bi
BEFORE INSERT ON case_file
FOR EACH ROW
BEGIN
    IF NEW.status <> 'OPEN' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A new case must start with status OPEN';
    END IF;
END$$

CREATE TRIGGER trg_case_bu
BEFORE UPDATE ON case_file
FOR EACH ROW
BEGIN
    DECLARE v_old INT;
    DECLARE v_new INT;

    IF NEW.fir_id <> OLD.fir_id THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'The FIR of a case cannot be changed';
    END IF;

    IF NEW.status <> OLD.status THEN
        SET v_old = FIELD(OLD.status, 'OPEN','UNDER_INVESTIGATION','CHARGESHEET_FILED','IN_TRIAL','CLOSED');
        SET v_new = FIELD(NEW.status, 'OPEN','UNDER_INVESTIGATION','CHARGESHEET_FILED','IN_TRIAL','CLOSED');

        IF v_new <> v_old + 1 THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Case status can only move to the next stage (no skipping, no going back)';
        END IF;

        IF NEW.status = 'CLOSED'
           AND EXISTS (SELECT 1 FROM hearing
                       WHERE case_id = OLD.case_id AND hearing_date > NOW()) THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Cannot close the case: a future hearing is still scheduled';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_hearing_bi
BEFORE INSERT ON hearing
FOR EACH ROW
BEGIN
    DECLARE v_opened DATE;
    SELECT opened_on INTO v_opened FROM case_file WHERE case_id = NEW.case_id;
    IF DATE(NEW.hearing_date) < v_opened THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A hearing cannot be dated before the case was opened';
    END IF;
END$$

CREATE TRIGGER trg_hearing_bu
BEFORE UPDATE ON hearing
FOR EACH ROW
BEGIN
    DECLARE v_opened DATE;
    SELECT opened_on INTO v_opened FROM case_file WHERE case_id = NEW.case_id;
    IF DATE(NEW.hearing_date) < v_opened THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A hearing cannot be dated before the case was opened';
    END IF;
END$$

CREATE TRIGGER trg_party_bi
BEFORE INSERT ON case_party
FOR EACH ROW
BEGIN
    IF (NEW.role = 'ACCUSED' AND EXISTS (SELECT 1 FROM case_party
            WHERE case_id = NEW.case_id AND person_id = NEW.person_id AND role = 'VICTIM'))
    OR (NEW.role = 'VICTIM' AND EXISTS (SELECT 1 FROM case_party
            WHERE case_id = NEW.case_id AND person_id = NEW.person_id AND role = 'ACCUSED'))
    THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A person cannot be both VICTIM and ACCUSED in the same case';
    END IF;
END$$

CREATE TRIGGER trg_party_bu
BEFORE UPDATE ON case_party
FOR EACH ROW
BEGIN
    IF (NEW.role = 'ACCUSED' AND EXISTS (SELECT 1 FROM case_party
            WHERE case_id = NEW.case_id AND person_id = NEW.person_id AND role = 'VICTIM'))
    OR (NEW.role = 'VICTIM' AND EXISTS (SELECT 1 FROM case_party
            WHERE case_id = NEW.case_id AND person_id = NEW.person_id AND role = 'ACCUSED'))
    THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'A person cannot be both VICTIM and ACCUSED in the same case';
    END IF;
END