-- ============================================================================
-- e-FIR: Crime Complaint and Case Tracking System
-- Phase D: Physical Design - Data Modification and Deletion Scripts
--
-- This script satisfies the SVNIT DBMS Project requirement:
-- "Maintain scripts for table creation, data insertion, modification, and deletion."
--
-- Run these statements in MySQL Workbench or mysql CLI.
-- ============================================================================

USE efir_db;

-- ############################################################################
-- SECTION 1: DATA MODIFICATION (UPDATE) SCRIPTS
-- ############################################################################

-- 1.1 Update a Citizen's Contact Info and Address
-- Use Case: Citizen Amit Sharma updates his mobile number and residential address.
UPDATE person 
SET phone = '9712099999', 
    address = 'Flat 402, Shivalik Heights, Adajan, Surat'
WHERE person_id = 1;

-- 1.2 Officer Promotion / Rank Update
-- Use Case: Sub-Inspector Meena Patel is promoted to Police Inspector (PI).
UPDATE officer
SET rank_title = 'PI'
WHERE officer_id = 2;

-- 1.3 Update Complaint Details Before Review
-- Use Case: Complainant provides updated loss estimate and revised description.
UPDATE complaint
SET estimated_loss = 32000.00,
    description = 'Mobile phone (OnePlus 12) stolen from parked bike near Adajan Circle.'
WHERE complaint_id = 13 AND status = 'FILED';

-- 1.4 Reschedule an Upcoming Court Hearing
-- Use Case: Court hearing adjourned and rescheduled to a new future date.
UPDATE hearing
SET hearing_date = DATE_ADD(NOW(), INTERVAL 25 DAY)
WHERE hearing_id = 4 AND hearing_date > NOW();

-- 1.5 Record Hearing Outcome
-- Use Case: Judicial magistrate delivers an interim order for a past hearing.
UPDATE hearing
SET outcome = 'Bail plea rejected; next hearing set for charge arguments.'
WHERE hearing_id = 4 AND hearing_date <= NOW() AND outcome IS NULL;

-- 1.6 Reassign Lead Officer for an Active Case
-- Use Case: SHO reassigns CASE-2 investigation lead to Officer Kiran Solanki (officer_id 3).
-- (Using the stored procedure implemented in routines.sql)
CALL sp_reassign_lead_officer(2, 3);


-- ############################################################################
-- SECTION 2: DATA DELETION (DELETE) SCRIPTS
-- ############################################################################

-- 2.1 Citizen Withdrawing a Newly Filed Complaint
-- Use Case: Citizen filed complaint #13 by mistake or resolved it privately.
-- Allowed because the complaint is still in 'FILED' status and no FIR/Case exists.
DELETE FROM complaint
WHERE complaint_id = 13 AND status = 'FILED';

-- 2.2 Removing an Assisting Officer from an Active Case Team
-- Use Case: An assisting officer is redeployed to another duty and removed from CASE-4.
-- Note: Trigger/constraints allow removing ASSISTING officers, while LEAD cannot be removed.
DELETE FROM case_officer
WHERE case_id = 4 AND officer_id = 6 AND role = 'ASSISTING';

-- 2.3 Removing a Wrongly Listed Suspect / Witness from a Case
-- Use Case: Investigation cleared person #10 from being a witness in CASE-4.
DELETE FROM case_party
WHERE case_id = 4 AND person_id = 10 AND role = 'WITNESS';


-- ############################################################################
-- SECTION 3: REFERENTIAL INTEGRITY & CONSTRAINT ENFORCEMENT DEMONSTRATION
-- (These statements illustrate constraint and trigger protections during viva/testing)
-- ############################################################################

-- 3.1 Foreign Key Constraint Protection (RESTRICT)
-- Attempting to delete a Police Station with active officers or complaints.
-- EXPECTED RESULT: FAILS with MySQL Error 1451 (Cannot delete or update a parent row: a foreign key constraint fails)
-- DELETE FROM police_station WHERE station_id = 1;

-- 3.2 Immutability of Evidence Chain of Custody
-- Attempting to delete or alter a logged evidence custody handover.
-- EXPECTED RESULT: FAILS with SQLSTATE '45000': 'Custody log is append-only: entries cannot be deleted'
-- DELETE FROM custody_log WHERE evidence_id = 1 AND seq_no = 1;

-- 3.3 Immutability of Case Status Audit History
-- Attempting to delete a stage transition audit record.
-- EXPECTED RESULT: FAILS with SQLSTATE '45000': 'Status history is append-only: entries cannot be deleted'
-- DELETE FROM status_history WHERE case_id = 1 AND seq_no = 1;

-- 3.4 State Machine Enforcement on Case Workflow
-- Attempting to illegally skip investigation stages (e.g., OPEN directly to CLOSED).
-- EXPECTED RESULT: FAILS with SQLSTATE '45000': 'Case status can only move to the next stage (no skipping, no going back)'
-- UPDATE case_file SET status = 'CLOSED' WHERE case_id = 9 AND status = 'UNDER_INVESTIGATION';
