DROP DATABASE IF EXISTS efir_db;
CREATE DATABASE efir_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE efir_db;

CREATE TABLE person (
    person_id   INT AUTO_INCREMENT PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    dob         DATE,
    gender      CHAR(1),
    phone       VARCHAR(15),
    email       VARCHAR(100),
    address     VARCHAR(255) NOT NULL,
    CONSTRAINT uq_person_phone  UNIQUE (phone),
    CONSTRAINT uq_person_email  UNIQUE (email),
    CONSTRAINT chk_person_gender CHECK (gender IN ('M','F','O'))
) ENGINE=InnoDB;

CREATE TABLE police_station (
    station_id  INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    area        VARCHAR(100),
    contact_no  VARCHAR(15) NOT NULL,
    CONSTRAINT uq_station_name UNIQUE (name)
) ENGINE=InnoDB;

CREATE TABLE officer (
    officer_id  INT AUTO_INCREMENT PRIMARY KEY,
    badge_no    VARCHAR(30) NOT NULL,
    full_name   VARCHAR(100) NOT NULL,
    rank_title  VARCHAR(20) NOT NULL,
    phone       VARCHAR(15) NOT NULL,
    station_id  INT NOT NULL,
    CONSTRAINT uq_officer_badge UNIQUE (badge_no),
    CONSTRAINT chk_officer_rank CHECK (rank_title IN
        ('Constable','Head Constable','ASI','SI','PI','ACP','DCP')),
    CONSTRAINT fk_officer_station FOREIGN KEY (station_id)
        REFERENCES police_station(station_id)
) ENGINE=InnoDB;

CREATE TABLE user_account (
    user_id        INT AUTO_INCREMENT PRIMARY KEY,
    username       VARCHAR(50)  NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,         
    role           ENUM('CITIZEN','OFFICER','ADMIN') NOT NULL,
    person_id      INT NULL,
    officer_id     INT NULL,
    CONSTRAINT uq_user_username UNIQUE (username),
    CONSTRAINT uq_user_person   UNIQUE (person_id),   
    CONSTRAINT uq_user_officer  UNIQUE (officer_id),  
    CONSTRAINT fk_user_person  FOREIGN KEY (person_id)  REFERENCES person(person_id),
    CONSTRAINT fk_user_officer FOREIGN KEY (officer_id) REFERENCES officer(officer_id),
    
    CONSTRAINT chk_user_role_link CHECK (
        (role = 'CITIZEN' AND person_id IS NOT NULL AND officer_id IS NULL)
     OR (role IN ('OFFICER','ADMIN') AND officer_id IS NOT NULL AND person_id IS NULL)
    )
) ENGINE=InnoDB;

CREATE TABLE crime_type (
    type_id      INT AUTO_INCREMENT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    bns_section  VARCHAR(50),
    severity     ENUM('LOW','MEDIUM','HIGH','CRITICAL') NOT NULL,
    CONSTRAINT uq_crime_type_name UNIQUE (name)
) ENGINE=InnoDB;

CREATE TABLE complaint (
    complaint_id    INT AUTO_INCREMENT PRIMARY KEY,
    person_id       INT NOT NULL,                  
    station_id      INT NOT NULL,                  
    type_id         INT NOT NULL,
    filed_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    incident_at     DATETIME NOT NULL,
    location        VARCHAR(255) NOT NULL,
    description     TEXT NOT NULL,
    estimated_loss  DECIMAL(12,2) NOT NULL DEFAULT 0,
    status          ENUM('FILED','UNDER_REVIEW','REGISTERED','REJECTED')
                    NOT NULL DEFAULT 'FILED',
    CONSTRAINT fk_complaint_person  FOREIGN KEY (person_id)  REFERENCES person(person_id),
    CONSTRAINT fk_complaint_station FOREIGN KEY (station_id) REFERENCES police_station(station_id),
    CONSTRAINT fk_complaint_type    FOREIGN KEY (type_id)    REFERENCES crime_type(type_id),
    CONSTRAINT chk_complaint_time   CHECK (incident_at <= filed_at),
    CONSTRAINT chk_complaint_loss   CHECK (estimated_loss >= 0)
) ENGINE=InnoDB;

CREATE TABLE fir (
    fir_id         INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id   INT NOT NULL,
    registered_by  INT NOT NULL,
    registered_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sections       VARCHAR(255),

    CONSTRAINT uq_fir_complaint UNIQUE (complaint_id),
    CONSTRAINT fk_fir_complaint FOREIGN KEY (complaint_id) REFERENCES complaint(complaint_id),
    CONSTRAINT fk_fir_officer   FOREIGN KEY (registered_by) REFERENCES officer(officer_id)
) ENGINE=InnoDB;

CREATE TABLE case_file (
    case_id    INT AUTO_INCREMENT PRIMARY KEY,
    fir_id     INT NOT NULL,
    status     ENUM('OPEN','UNDER_INVESTIGATION','CHARGESHEET_FILED','IN_TRIAL','CLOSED')
               NOT NULL DEFAULT 'OPEN',
    opened_on  DATE NOT NULL DEFAULT (CURRENT_DATE),
    closed_on  DATE NULL,
    CONSTRAINT uq_case_fir UNIQUE (fir_id),        
    CONSTRAINT fk_case_fir FOREIGN KEY (fir_id) REFERENCES fir(fir_id),

    CONSTRAINT chk_case_closed CHECK (
        (status = 'CLOSED' AND closed_on IS NOT NULL AND closed_on >= opened_on)
     OR (status <> 'CLOSED' AND closed_on IS NULL)
    )
) ENGINE=InnoDB;

CREATE TABLE case_officer (
    case_id      INT NOT NULL,
    officer_id   INT NOT NULL,
    role         ENUM('LEAD','ASSISTING') NOT NULL,
    assigned_on  DATE NOT NULL DEFAULT (CURRENT_DATE),

    lead_flag    TINYINT GENERATED ALWAYS AS (IF(role = 'LEAD', 1, NULL)) STORED,
    PRIMARY KEY (case_id, officer_id),
    CONSTRAINT uq_one_lead_per_case UNIQUE (case_id, lead_flag),
    CONSTRAINT fk_co_case    FOREIGN KEY (case_id)    REFERENCES case_file(case_id),
    CONSTRAINT fk_co_officer FOREIGN KEY (officer_id) REFERENCES officer(officer_id)
) ENGINE=InnoDB;

CREATE TABLE case_party (
    case_id    INT NOT NULL,
    person_id  INT NOT NULL,
    role       ENUM('VICTIM','WITNESS','ACCUSED','SUSPECT') NOT NULL,
    added_on   DATE NOT NULL DEFAULT (CURRENT_DATE),
    PRIMARY KEY (case_id, person_id, role),
    CONSTRAINT fk_cp_case   FOREIGN KEY (case_id)   REFERENCES case_file(case_id),
    CONSTRAINT fk_cp_person FOREIGN KEY (person_id) REFERENCES person(person_id)
) ENGINE=InnoDB;

CREATE TABLE evidence (
    evidence_id    INT AUTO_INCREMENT PRIMARY KEY,
    case_id        INT NOT NULL,
    evidence_type  ENUM('PHYSICAL','DIGITAL','DOCUMENT','PHOTO_VIDEO','FORENSIC') NOT NULL,
    description    VARCHAR(500) NOT NULL,
    collected_at   DATETIME NOT NULL,
    collected_by   INT NOT NULL,
    CONSTRAINT fk_ev_case    FOREIGN KEY (case_id)      REFERENCES case_file(case_id),
    CONSTRAINT fk_ev_officer FOREIGN KEY (collected_by) REFERENCES officer(officer_id)
) ENGINE=InnoDB;

CREATE TABLE custody_log (
    evidence_id  INT NOT NULL,
    seq_no       INT NOT NULL,
    handed_from  INT NOT NULL,
    handed_to    INT NOT NULL,
    handed_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (evidence_id, seq_no),             
    CONSTRAINT fk_cl_evidence FOREIGN KEY (evidence_id) REFERENCES evidence(evidence_id),
    CONSTRAINT fk_cl_from     FOREIGN KEY (handed_from) REFERENCES officer(officer_id),
    CONSTRAINT fk_cl_to       FOREIGN KEY (handed_to)   REFERENCES officer(officer_id),
    CONSTRAINT chk_cl_seq     CHECK (seq_no >= 1),
    CONSTRAINT chk_cl_diff    CHECK (handed_from <> handed_to)
) ENGINE=InnoDB;

CREATE TABLE status_history (
    case_id     INT NOT NULL,
    seq_no      INT NOT NULL,
    old_status  ENUM('OPEN','UNDER_INVESTIGATION','CHARGESHEET_FILED','IN_TRIAL','CLOSED') NULL,
    new_status  ENUM('OPEN','UNDER_INVESTIGATION','CHARGESHEET_FILED','IN_TRIAL','CLOSED') NOT NULL,
    changed_by  INT NOT NULL,
    changed_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (case_id, seq_no),
    CONSTRAINT fk_sh_case    FOREIGN KEY (case_id)    REFERENCES case_file(case_id),
    CONSTRAINT fk_sh_officer FOREIGN KEY (changed_by) REFERENCES officer(officer_id),
    CONSTRAINT chk_sh_seq    CHECK (seq_no >= 1)
) ENGINE=InnoDB;

CREATE TABLE court (
    court_id  INT AUTO_INCREMENT PRIMARY KEY,
    name      VARCHAR(150) NOT NULL,
    city      VARCHAR(100) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE hearing (
    hearing_id    INT AUTO_INCREMENT PRIMARY KEY,
    case_id       INT NOT NULL,
    court_id      INT NOT NULL,
    hearing_date  DATETIME NOT NULL,
    outcome       TEXT NULL,                        
    CONSTRAINT fk_h_case  FOREIGN KEY (case_id)  REFERENCES case_file(case_id),
    CONSTRAINT fk_h_court FOREIGN KEY (court_id) REFERENCES court(court_id)
) ENGINE=InnoDB;