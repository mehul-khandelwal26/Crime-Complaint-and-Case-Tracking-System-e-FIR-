import os
from datetime import datetime, timedelta
import bcrypt
import pymysql
from dotenv import load_dotenv

load_dotenv()

DB = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "efir_db"),
    autocommit=False,
)

def hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

conn = pymysql.connect(**DB)

try:
    with conn.cursor() as cur:
        # 1. Insert new persons
        persons = [
            (15, 'Arjun Mehta', '1993-04-12', 'M', '9712000015', 'arjun.mehta@example.com', '14 Jolly Arcade, Ghod Dod Road, Surat'),
            (16, 'Neha Sharma', '1996-08-23', 'F', '9712000016', 'neha.sharma@example.com', '52 Royal Residency, Pal, Adajan, Surat'),
            (17, 'Vikas Patel', '1987-12-05', 'M', '9712000017', 'vikas.patel@example.com', '88 Diamond Park, Varachha, Surat'),
            (18, 'Pooja Joshi', '1994-02-18', 'F', '9712000018', 'pooja.j@example.com', '21 Shanti Nagar, Athwa Lines, Surat'),
            (19, 'Kunal Solanki', '1991-09-14', 'M', '9712000019', 'kunal.s@example.com', '67 Sardar Patel Society, Varachha, Surat'),
            (20, 'Ritu Singhania', '1995-11-29', 'F', '9712000020', 'ritu.singhania@example.com', '101 VIP Road, Vesu, Surat'),
            (21, 'Manish Choksi', '1982-06-30', 'M', '9712000021', 'manish.choksi@example.com', '3 Mahidharpura, Diamond Market, Surat'),
            (22, 'Deepak Rawat', '1989-01-19', 'M', '9712000022', None, 'Slums near Udhna Railway Colony, Surat'),
            (23, 'Sameer Kulkarni', '1990-07-08', 'M', '9712000023', 'sameer.k@example.com', '44 City Light Road, Surat'),
            (24, 'Ayesha Shaikh', '1997-03-25', 'F', '9712000024', 'ayesha.shaikh@example.com', '18 Bander Road, Nanpura, Surat'),
            (25, 'Gaurav Bhatt', '1986-10-11', 'M', '9712000025', None, 'GIDC Pandesara Industrial Area, Surat'),
            (26, 'Tanvi Shah', '1999-05-16', 'F', '9712000026', 'tanvi.shah@example.com', '78 Green City, Palanpur Canal Road, Surat'),
        ]
        cur.executemany(
            "INSERT INTO person (person_id, full_name, dob, gender, phone, email, address) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE full_name=VALUES(full_name)",
            persons
        )
        print("Inserted new persons.")

        # 2. Add citizen accounts for new users
        pw_hash = hash_pw("demo123")
        new_users = [
            ("arjun", pw_hash, "CITIZEN", 15, None),
            ("neha",  pw_hash, "CITIZEN", 16, None),
            ("vikas", pw_hash, "CITIZEN", 17, None),
        ]
        for u in new_users:
            cur.execute(
                "INSERT INTO user_account (username, password_hash, role, person_id, officer_id) "
                "VALUES (%s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE role=VALUES(role)",
                u
            )
        print("Created demo logins for arjun, neha, vikas (password: demo123).")

        # 3. Insert new complaints (all start with status='FILED' as enforced by trigger)
        complaints = [
            # ID 15: Fresh FILED complaint (citizen Amit at Adajan)
            (15, 1, 1, 2, '2026-10-24 16:30:00', '2026-10-24 11:15:00', 'Online banking portal',
             'Received phishing SMS impersonating electricity board claiming power disconnection; unauthorized UPI transfer of Rs 45,000.', 45000),
            # ID 16: Fresh FILED complaint (citizen Priya at Adajan)
            (16, 2, 1, 7, '2026-10-25 11:00:00', '2026-10-24 20:30:00', 'Adajan Gam bus stop',
             'Repeated stalking and intimidation by an unknown biker on evening commute.', 0),
            # ID 17: Fresh FILED complaint (citizen Arjun at Athwa)
            (17, 15, 3, 1, '2026-10-23 18:00:00', '2026-10-23 14:00:00', 'VR Mall Parking, Dumas Road',
             'Ola S1 Pro electric scooter stolen from mall basement parking lot.', 125000),
            # ID 18: Complaint to be registered (Neha at Varachha)
            (18, 16, 2, 5, '2026-10-01 09:30:00', '2026-09-30 23:45:00', 'Varachha Mini Bazaar',
             'Apartment lock broken while family was away attending wedding in Ahmedabad. Diamond ring, gold bangles and cash stolen.', 320000),
            # ID 19: Complaint to be registered (Vikas at Athwa)
            (19, 17, 3, 4, '2026-10-05 21:00:00', '2026-10-05 19:30:00', 'Athwa Chowpatty walkway',
             'Two masked youths on Duke motorcycle snatched gold chain and Apple Watch at knife-point.', 110000),
            # ID 20: Complaint to be rejected (Rohan at Varachha)
            (20, 3, 2, 2, '2026-10-08 14:00:00', '2026-10-07 16:00:00', 'Telegram chat',
             'Telegram task investment scheme scam. Paid Rs 20,000 to fraud account.', 20000),
            # ID 21: Complaint to be registered (Sneha at Varachha)
            (21, 4, 2, 3, '2026-10-11 19:00:00', '2026-10-11 17:15:00', 'Hirabaug Society Road, Varachha',
             'Assaulted and injured by rowdy youth after objecting to reckless bike stunts inside residential society.', 0),
            # ID 22: Complaint to be registered (Ayesha at Athwa)
            (22, 24, 3, 8, '2026-10-17 02:30:00', '2026-10-17 01:10:00', 'Near Machhiwad, Nanpura',
             'Violent gang clash involving knives and iron pipes resulting in fatal injury to local shop owner.', 0),
            # ID 23: Fresh FILED complaint (Tanvi at Adajan)
            (23, 26, 1, 1, '2026-10-26 10:15:00', '2026-10-25 19:40:00', 'Star Bazaar parking, Adajan',
             'Purse containing iPhone 15, car key, and Rs 8,000 cash stolen from shopping cart while loading car boot.', 88000),
        ]
        cur.executemany(
            "INSERT INTO complaint (complaint_id, person_id, station_id, type_id, filed_at, incident_at, location, description, estimated_loss) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE description=VALUES(description)",
            complaints
        )
        print("Inserted new complaints (status=FILED).")

        # Step: Move some complaints to UNDER_REVIEW
        cur.execute("UPDATE complaint SET status = 'UNDER_REVIEW' WHERE complaint_id IN (17, 18, 19, 20, 21, 22)")
        print("Moved complaints 17, 18, 19, 20, 21, 22 to UNDER_REVIEW.")

        # Reject complaint 20
        cur.execute("UPDATE complaint SET status = 'REJECTED' WHERE complaint_id = 20")
        print("Complaint 20 rejected (duplicate/wrong station jurisdiction).")

        # 4. Insert FIRs for complaints that are UNDER_REVIEW
        firs = [
            (10, 18, 5, '2026-10-01 14:00:00', 'BNS 331(3); BNS 305'),
            (11, 19, 8, '2026-10-06 10:30:00', 'BNS 309(4); BNS 351(2)'),
            (12, 21, 4, '2026-10-12 11:00:00', 'BNS 115(2); BNS 126(2)'),
            (13, 22, 7, '2026-10-17 06:00:00', 'BNS 103(1); BNS 191(2); BNS 190'),
        ]
        cur.executemany(
            "INSERT INTO fir (fir_id, complaint_id, registered_by, registered_at, sections) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE sections=VALUES(sections)",
            firs
        )
        print("Registered FIRs 10, 11, 12, 13.")

        # Now mark complaints as REGISTERED
        cur.execute("UPDATE complaint SET status = 'REGISTERED' WHERE complaint_id IN (18, 19, 21, 22)")
        print("Updated complaints 18, 19, 21, 22 to REGISTERED.")

        # 5. Insert Case Files (must start with status OPEN)
        cases = [
            (10, 10, '2026-10-01'),
            (11, 11, '2026-10-06'),
            (12, 12, '2026-10-12'),
            (13, 13, '2026-10-17'),
        ]
        cur.executemany(
            "INSERT INTO case_file (case_id, fir_id, opened_on) "
            "VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE opened_on=VALUES(opened_on)",
            cases
        )
        print("Created case files 10, 11, 12, 13 (status=OPEN).")

        # Insert initial status_history OPEN
        cur.executemany(
            "INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES (%s, %s, %s, %s, %s)",
            [
                (10, 0, 'OPEN', 5, '2026-10-01 14:05:00'),
                (11, 0, 'OPEN', 8, '2026-10-06 10:35:00'),
                (12, 0, 'OPEN', 4, '2026-10-12 11:05:00'),
                (13, 0, 'OPEN', 7, '2026-10-17 06:05:00'),
            ]
        )

        # 6. Assign Case Officers
        case_officers = [
            # Case 10: Anita Shah (lead), Vikram Rathod (assist)
            (10, 5, 'LEAD', '2026-10-01'),
            (10, 6, 'ASSISTING', '2026-10-01'),
            # Case 11: Pooja Trivedi (lead), Ravi Chauhan (assist)
            (11, 8, 'LEAD', '2026-10-06'),
            (11, 9, 'ASSISTING', '2026-10-06'),
            # Case 12: Harish Joshi (lead), Vikram Rathod (assist)
            (12, 4, 'LEAD', '2026-10-12'),
            (12, 6, 'ASSISTING', '2026-10-12'),
            # Case 13: Sanjay Mehta (lead), Pooja Trivedi (assist), Ravi Chauhan (assist)
            (13, 7, 'LEAD', '2026-10-17'),
            (13, 8, 'ASSISTING', '2026-10-17'),
            (13, 9, 'ASSISTING', '2026-10-18'),
        ]
        cur.executemany(
            "INSERT INTO case_officer (case_id, officer_id, role, assigned_on) "
            "VALUES (%s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE role=VALUES(role)",
            case_officers
        )
        print("Assigned investigating officers to cases.")

        # 7. Progress Case Statuses (strictly follows step-by-step triggers)
        # Advance Case 10, 11, 12, 13 to UNDER_INVESTIGATION
        for cid, off, dt in [
            (10, 5, '2026-10-02 10:00:00'),
            (11, 8, '2026-10-07 09:30:00'),
            (12, 4, '2026-10-13 11:00:00'),
            (13, 7, '2026-10-18 08:00:00'),
        ]:
            cur.execute("UPDATE case_file SET status = 'UNDER_INVESTIGATION' WHERE case_id = %s", (cid,))
            cur.execute("INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES (%s, 0, 'UNDER_INVESTIGATION', %s, %s)", (cid, off, dt))

        # Advance Case 10 and Case 12 to CHARGESHEET_FILED
        for cid, off, dt in [
            (10, 5, '2026-10-16 15:00:00'),
            (12, 4, '2026-10-20 16:30:00'),
        ]:
            cur.execute("UPDATE case_file SET status = 'CHARGESHEET_FILED' WHERE case_id = %s", (cid,))
            cur.execute("INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES (%s, 0, 'CHARGESHEET_FILED', %s, %s)", (cid, off, dt))

        # Advance Case 12 to IN_TRIAL
        cur.execute("UPDATE case_file SET status = 'IN_TRIAL' WHERE case_id = 12")
        cur.execute("INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES (12, 0, 'IN_TRIAL', 4, '2026-10-24 10:00:00')")
        print("Progressed case lifecycles.")

        # 8. Case Parties
        parties = [
            # Case 10 (Varachha House Breaking)
            (10, 16, 'VICTIM', '2026-10-01'),
            (10, 22, 'ACCUSED', '2026-10-08'),
            (10, 21, 'WITNESS', '2026-10-04'),
            # Case 11 (Athwa Robbery)
            (11, 17, 'VICTIM', '2026-10-06'),
            (11, 25, 'SUSPECT', '2026-10-10'),
            (11, 23, 'WITNESS', '2026-10-07'),
            # Case 12 (Varachha Assault)
            (12, 4,  'VICTIM', '2026-10-12'),
            (12, 19, 'ACCUSED', '2026-10-14'),
            (12, 18, 'WITNESS', '2026-10-13'),
            # Case 13 (Athwa Gang Clash)
            (13, 24, 'VICTIM', '2026-10-17'),
            (13, 22, 'ACCUSED', '2026-10-19'),
            (13, 25, 'ACCUSED', '2026-10-20'),
            (13, 20, 'WITNESS', '2026-10-18'),
        ]
        cur.executemany(
            "INSERT INTO case_party (case_id, person_id, role, added_on) "
            "VALUES (%s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE added_on=VALUES(added_on)",
            parties
        )
        print("Linked case parties (victims, accused, suspects, witnesses).")

        # 9. Evidence
        evidences = [
            (12, 10, 'PHYSICAL', 'Recovered gold bangle and diamond ring from pawn shop', '2026-10-09 11:30:00', 6),
            (13, 10, 'PHOTO_VIDEO', 'Apartment corridor CCTV footage showing intruder entry and exit', '2026-10-02 15:00:00', 5),
            (14, 11, 'PHYSICAL', 'Recovered KTM Duke motorcycle without number plate', '2026-10-11 16:45:00', 9),
            (15, 11, 'DIGITAL', 'Live GPS tracker logs of snatched Apple Watch', '2026-10-06 22:10:00', 8),
            (16, 12, 'FORENSIC', 'Civil Hospital Medico-Legal Examination certificate of blunt injury', '2026-10-13 14:00:00', 6),
            (17, 12, 'PHYSICAL', 'Iron pipe recovered from vacant plot near incident site', '2026-10-14 09:20:00', 4),
            (18, 13, 'PHYSICAL', 'Bloodstained hunting knife recovered from drainage canal', '2026-10-18 10:15:00', 9),
            (19, 13, 'FORENSIC', 'FSL report confirming blood group and DNA match on weapon', '2026-10-21 17:30:00', 7),
            (20, 13, 'DIGITAL', 'Mobile tower CDR records placing accused at crime scene during incident', '2026-10-19 12:00:00', 8),
        ]
        cur.executemany(
            "INSERT INTO evidence (evidence_id, case_id, evidence_type, description, collected_at, collected_by) "
            "VALUES (%s, %s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE description=VALUES(description)",
            evidences
        )
        print("Logged forensic, physical, and digital evidence.")

        # 10. Custody Chain of Evidence
        custody_entries = [
            (12, 0, 6, 5, '2026-10-09 14:00:00'),
            (12, 0, 5, 4, '2026-10-10 10:00:00'),
            (13, 0, 5, 4, '2026-10-03 11:30:00'),
            (14, 0, 9, 8, '2026-10-11 18:00:00'),
            (14, 0, 8, 7, '2026-10-12 09:30:00'),
            (16, 0, 6, 4, '2026-10-13 16:00:00'),
            (17, 0, 4, 6, '2026-10-14 11:00:00'),
            (18, 0, 9, 7, '2026-10-18 11:00:00'),
            (19, 0, 7, 8, '2026-10-22 10:00:00'),
        ]
        cur.executemany(
            "INSERT INTO custody_log (evidence_id, seq_no, handed_from, handed_to, handed_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            custody_entries
        )
        print("Recorded chain-of-custody log transfers.")

        # 11. Court Hearings (Upcoming and Past)
        # Note: NOW() + INTERVAL X DAY gives active upcoming court dates!
        hearings = [
            # Case 10 (Chargesheet filed)
            (9,  10, 1, '2026-10-21 11:30:00', 'Chargesheet taken on record. Cognizance taken.'),
            # Case 12 (In trial)
            (10, 12, 1, '2026-10-25 10:45:00', 'Plea recorded. Accused pleaded not guilty. Prosecution witness summons issued.'),
            # Case 13 (Under investigation - Bail hearing)
            (11, 13, 2, '2026-10-22 14:30:00', 'Police remand granted for 5 days. Bail application rejected.'),
        ]
        cur.executemany(
            "INSERT INTO hearing (hearing_id, case_id, court_id, hearing_date, outcome) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE outcome=VALUES(outcome)",
            hearings
        )

        # Dynamic upcoming hearings (scheduled for next 2 days, 5 days, 12 days, 25 days)
        cur.execute("INSERT INTO hearing (case_id, court_id, hearing_date, outcome) VALUES (10, 1, DATE_ADD(NOW(), INTERVAL 4 DAY), NULL)")
        cur.execute("INSERT INTO hearing (case_id, court_id, hearing_date, outcome) VALUES (12, 1, DATE_ADD(NOW(), INTERVAL 7 DAY), NULL)")
        cur.execute("INSERT INTO hearing (case_id, court_id, hearing_date, outcome) VALUES (13, 2, DATE_ADD(NOW(), INTERVAL 2 DAY), NULL)")
        cur.execute("INSERT INTO hearing (case_id, court_id, hearing_date, outcome) VALUES (7,  2, DATE_ADD(NOW(), INTERVAL 14 DAY), NULL)")
        cur.execute("INSERT INTO hearing (case_id, court_id, hearing_date, outcome) VALUES (9,  2, DATE_ADD(NOW(), INTERVAL 20 DAY), NULL)")
        print("Scheduled upcoming court hearings.")

    conn.commit()
    print("ALL SAMPLE DATA COMMITTED SUCCESSFULLY!")
except Exception as e:
    conn.rollback()
    print("Error inserting sample data:", e)
    raise
finally:
    conn.close()
