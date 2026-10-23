USE efir_db;

DROP TRIGGER IF EXISTS trg_custody_bi;
DROP TRIGGER IF EXISTS trg_custody_bu;
DROP TRIGGER IF EXISTS trg_custody_bd;
DROP TRIGGER IF EXISTS trg_history_bi;
DROP TRIGGER IF EXISTS trg_history_bu;
DROP TRIGGER IF EXISTS trg_history_bd;

DELIMITER $$

CREATE TRIGGER trg_custody_bi
BEFORE INSERT ON custody_log
FOR EACH ROW
BEGIN
    DECLARE v_next INT;
    SELECT COALESCE(MAX(seq_no), 0) + 1 INTO v_next
    FROM custody_log WHERE evidence_id = NEW.evidence_id;
    SET NEW.seq_no = v_next;
END$$

CREATE TRIGGER trg_custody_bu
BEFORE UPDATE ON custody_log
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
    SET MESSAGE_TEXT = 'Custody log is append-only: entries cannot be edited';
END$$

CREATE TRIGGER trg_custody_bd
BEFORE DELETE ON custody_log
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
    SET MESSAGE_TEXT = 'Custody log is append-only: entries cannot be deleted';
END$$

CREATE TRIGGER trg_history_bi
BEFORE INSERT ON status_history
FOR EACH ROW
BEGIN
    DECLARE v_seq INT;
    DECLARE v_prev VARCHAR(30);

    SELECT COALESCE(MAX(seq_no), 0) INTO v_seq
    FROM status_history WHERE case_id = NEW.case_id;

    SET NEW.seq_no = v_seq + 1;

    IF v_seq = 0 THEN
        SET NEW.old_status = NULL;
    ELSE
        SELECT new_status INTO v_prev
        FROM status_history WHERE case_id = NEW.case_id AND seq_no = v_seq;
        SET NEW.old_status = v_prev;
    END IF;
END$$

CREATE TRIGGER trg_history_bu
BEFORE UPDATE ON status_history
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
    SET MESSAGE_TEXT = 'Status history is append-only: entries cannot be edited';
END$$

CREATE TRIGGER trg_history_bd
BEFORE DELETE ON status_history
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
    SET MESSAGE_TEXT = 'Status history is append-only: entries cannot be deleted';
END$$

DELIMITER ;