USE efir_db;

INSERT INTO police_station (station_id, name, area, contact_no) VALUES
(1,'Adajan Police Station','Adajan','0261-2780001'),
(2,'Varachha Police Station','Varachha','0261-2550002'),
(3,'Athwa Police Station','Athwa','0261-2660003');

INSERT INTO officer (officer_id, badge_no, full_name, rank_title, phone, station_id) VALUES
(1,'GJ-SUR-1001','Rajesh Desai','PI','9825010001',1),
(2,'GJ-SUR-1002','Meena Patel','SI','9825010002',1),
(3,'GJ-SUR-1003','Kiran Solanki','ASI','9825010003',1),
(4,'GJ-SUR-2001','Harish Joshi','PI','9825020001',2),
(5,'GJ-SUR-2002','Anita Shah','SI','9825020002',2),
(6,'GJ-SUR-2003','Vikram Rathod','Head Constable','9825020003',2),
(7,'GJ-SUR-3001','Sanjay Mehta','PI','9825030001',3),
(8,'GJ-SUR-3002','Pooja Trivedi','SI','9825030002',3),
(9,'GJ-SUR-3003','Ravi Chauhan','Constable','9825030003',3);

INSERT INTO person (person_id, full_name, dob, gender, phone, email, address) VALUES
(1,'Amit Sharma','1990-03-14','M','9712000001','amit.sharma@example.com','12 Gam Circle, Adajan, Surat'),
(2,'Priya Verma','1995-07-22','F','9712000002','priya.verma@example.com','45 Palanpur Patiya, Adajan, Surat'),
(3,'Rohan Gupta','1988-11-05','M','9712000003','rohan.gupta@example.com','7 Mini Bazaar, Varachha, Surat'),
(4,'Sneha Kapadia','1992-01-30','F','9712000004','sneha.kapadia@example.com','23 Hirabaug, Varachha, Surat'),
(5,'Mohammed Iqbal','1985-09-18','M','9712000005','iqbal.m@example.com','9 Athwa Lines, Surat'),
(6,'Kavita Nair','1998-12-02','F','9712000006','kavita.nair@example.com','31 Parle Point, Athwa, Surat'),
(7,'Dinesh Yadav','1991-05-09','M','9712000007',NULL,'Udhna Magdalla Road, Surat'),
(8,'Suresh Rana','1987-08-25','M','9712000008',NULL,'Sachin GIDC area, Surat'),
(9,'Jignesh Mistry','1983-02-11','M','9712000009',NULL,'Varachha Road, Surat'),
(10,'Hetal Parekh','1993-06-17','F','9712000010',NULL,'Ghod Dod Road, Surat'),
(11,'Bharat Vaghela','1989-10-03','M','9712000011',NULL,'Pandesara, Surat'),
(12,'Nilesh Gajjar','1994-04-28','M','9712000012',NULL,'Katargam, Surat'),
(13,'Farhan Qureshi','1980-12-12','M','9712000013',NULL,'Nanpura, Surat'),
(14,'Lata Menon','1975-03-03','F','9712000014',NULL,'Athwa Gate, Surat');

INSERT INTO crime_type (type_id, name, bns_section, severity) VALUES
(1,'Theft','BNS 303(2)','LOW'),
(2,'Cyber Fraud','BNS 318(4); IT Act 66D','MEDIUM'),
(3,'Assault','BNS 115(2)','MEDIUM'),
(4,'Robbery','BNS 309(4)','HIGH'),
(5,'House Breaking','BNS 331(3)','HIGH'),
(6,'Kidnapping','BNS 137(2)','CRITICAL'),
(7,'Criminal Intimidation','BNS 351(2)','LOW'),
(8,'Murder','BNS 103(1)','CRITICAL');

INSERT INTO court (court_id, name, city) VALUES
(1,'Chief Judicial Magistrate Court','Surat'),
(2,'District and Sessions Court','Surat'),
(3,'Additional Chief Metropolitan Magistrate Court','Surat');

INSERT INTO complaint
(complaint_id, person_id, station_id, type_id, filed_at, incident_at, location, description, estimated_loss) VALUES
(1,1,1,1,'2026-05-04 11:00:00','2026-05-03 20:30:00','Adajan Gam Circle','Mobile phone stolen from a parked bike',28000),
(2,2,1,2,'2026-06-10 09:30:00','2026-06-09 18:00:00','Online (UPI)','Lost money through a fake KYC verification call',65000),
(3,3,2,3,'2026-06-20 14:00:00','2026-06-20 01:30:00','Varachha Main Road','Attacked by a group after an argument',0),
(4,4,2,4,'2026-07-05 08:15:00','2026-07-04 23:10:00','Mini Bazaar','Gold chain snatched at knifepoint',90000),
(5,5,3,5,'2026-07-18 10:00:00','2026-07-17 02:00:00','Athwa Lines','House broken into while the family was away',250000),
(6,6,3,1,'2026-08-02 17:45:00','2026-08-02 12:00:00','Ring Road','Laptop stolen from a parked car',55000),
(7,1,1,7,'2026-08-15 12:00:00','2026-08-14 19:00:00','Adajan Patiya','Repeated threatening calls from a neighbour',0),
(8,2,1,2,'2026-09-01 10:30:00','2026-08-31 21:00:00','Online','Investment scam through a social media profile',120000),
(9,3,2,1,'2026-09-12 16:20:00','2026-09-12 09:00:00','Sahara Darwaja','Two-wheeler stolen from a parking lot',42000),
(10,4,2,6,'2026-09-20 07:40:00','2026-09-19 18:30:00','Varachha','Businessman abducted, ransom demanded',0),
(11,5,3,4,'2026-10-02 22:00:00','2026-10-02 20:00:00','Udhna Darwaja','Bag snatched by two men on a motorcycle',15000),
(12,6,3,2,'2026-10-10 11:11:00','2026-10-09 15:00:00','Online','Credit card misused for online purchases',33000),
(13,1,1,3,'2026-10-14 18:00:00','2026-10-14 15:00:00','Adajan','Road-rage assault',0),
(14,5,3,1,'2026-10-17 09:00:00','2026-10-16 23:00:00','Athwa Gate','Wallet stolen in a city bus',3500);

UPDATE complaint SET status = 'UNDER_REVIEW'
WHERE complaint_id IN (1,2,3,4,5,6,7,8,9,10,11,14);

INSERT INTO fir (fir_id, complaint_id, registered_by, registered_at, sections) VALUES
(1,1,2,'2026-05-05 10:00:00','BNS 303(2)'),
(2,2,2,'2026-06-12 11:00:00','BNS 318(4); IT Act 66D'),
(3,3,5,'2026-06-21 09:00:00','BNS 115(2)'),
(4,4,4,'2026-07-05 20:00:00','BNS 309(4)'),
(5,5,8,'2026-07-19 12:00:00','BNS 331(3); BNS 305'),
(6,6,7,'2026-08-05 10:30:00','BNS 303(2)'),
(7,8,2,'2026-09-04 15:00:00','BNS 318(4)'),
(8,9,5,'2026-09-13 11:00:00','BNS 303(2)'),
(9,10,4,'2026-09-21 09:30:00','BNS 137(2)');

UPDATE complaint SET status = 'REGISTERED' WHERE complaint_id IN (1,2,3,4,5,6,8,9,10);
UPDATE complaint SET status = 'REJECTED'   WHERE complaint_id = 7;

INSERT INTO case_file (case_id, fir_id, opened_on) VALUES
(1,1,'2026-05-05'),(2,2,'2026-06-12'),(3,3,'2026-06-21'),
(4,4,'2026-07-05'),(5,5,'2026-07-19'),(6,6,'2026-08-05'),
(7,7,'2026-09-04'),(8,8,'2026-09-13'),(9,9,'2026-09-21');

INSERT INTO case_officer (case_id, officer_id, role, assigned_on) VALUES
(1,2,'LEAD','2026-05-05'),(1,3,'ASSISTING','2026-05-05'),
(2,2,'LEAD','2026-06-12'),(2,1,'ASSISTING','2026-06-13'),
(3,5,'LEAD','2026-06-21'),(3,6,'ASSISTING','2026-06-21'),
(4,4,'LEAD','2026-07-05'),(4,6,'ASSISTING','2026-07-06'),
(5,8,'LEAD','2026-07-19'),(5,9,'ASSISTING','2026-07-19'),
(6,7,'LEAD','2026-08-05'),(6,9,'ASSISTING','2026-08-05'),
(7,2,'LEAD','2026-09-04'),(7,3,'ASSISTING','2026-09-04'),
(8,5,'LEAD','2026-09-13'),
(9,4,'LEAD','2026-09-21'),(9,5,'ASSISTING','2026-09-21'),(9,6,'ASSISTING','2026-09-22');

INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES
(1,0,'OPEN',2,'2026-05-05 10:05:00'),
(2,0,'OPEN',2,'2026-06-12 11:05:00'),
(3,0,'OPEN',5,'2026-06-21 09:05:00'),
(4,0,'OPEN',4,'2026-07-05 20:05:00'),
(5,0,'OPEN',8,'2026-07-19 12:05:00'),
(6,0,'OPEN',7,'2026-08-05 10:35:00'),
(7,0,'OPEN',2,'2026-09-04 15:05:00'),
(8,0,'OPEN',5,'2026-09-13 11:05:00'),
(9,0,'OPEN',4,'2026-09-21 09:35:00');

UPDATE case_file SET status = 'UNDER_INVESTIGATION' WHERE case_id IN (1,2,3,4,5,7,9);
INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES
(1,0,'UNDER_INVESTIGATION',2,'2026-05-06 10:00:00'),
(2,0,'UNDER_INVESTIGATION',2,'2026-06-13 10:00:00'),
(3,0,'UNDER_INVESTIGATION',5,'2026-06-22 10:00:00'),
(4,0,'UNDER_INVESTIGATION',4,'2026-07-06 10:00:00'),
(5,0,'UNDER_INVESTIGATION',8,'2026-07-20 10:00:00'),
(7,0,'UNDER_INVESTIGATION',2,'2026-09-05 10:00:00'),
(9,0,'UNDER_INVESTIGATION',4,'2026-09-22 10:00:00');

UPDATE case_file SET status = 'CHARGESHEET_FILED' WHERE case_id IN (1,2,3,5);
INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES
(1,0,'CHARGESHEET_FILED',2,'2026-07-01 10:00:00'),
(2,0,'CHARGESHEET_FILED',2,'2026-08-10 10:00:00'),
(3,0,'CHARGESHEET_FILED',5,'2026-09-25 10:00:00'),
(5,0,'CHARGESHEET_FILED',8,'2026-08-30 10:00:00');

UPDATE case_file SET status = 'IN_TRIAL' WHERE case_id IN (1,2,5);
INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES
(1,0,'IN_TRIAL',2,'2026-07-20 10:00:00'),
(2,0,'IN_TRIAL',2,'2026-09-05 10:00:00'),
(5,0,'IN_TRIAL',8,'2026-10-01 10:00:00');

INSERT INTO case_party (case_id, person_id, role, added_on) VALUES
(1,1,'VICTIM','2026-05-05'),(1,7,'ACCUSED','2026-05-15'),(1,9,'WITNESS','2026-05-08'),
(2,2,'VICTIM','2026-06-12'),(2,11,'ACCUSED','2026-06-25'),(2,10,'WITNESS','2026-06-18'),
(3,3,'VICTIM','2026-06-21'),(3,7,'ACCUSED','2026-06-28'),(3,8,'ACCUSED','2026-06-28'),(3,9,'WITNESS','2026-06-23'),
(4,4,'VICTIM','2026-07-05'),(4,12,'SUSPECT','2026-07-12'),(4,10,'WITNESS','2026-07-08'),
(5,5,'VICTIM','2026-07-19'),(5,11,'ACCUSED','2026-08-05'),(5,8,'ACCUSED','2026-08-05'),(5,14,'WITNESS','2026-07-22'),
(6,6,'VICTIM','2026-08-05'),(6,12,'SUSPECT','2026-08-10'),
(7,2,'VICTIM','2026-09-04'),(7,11,'ACCUSED','2026-09-10'),
(8,3,'VICTIM','2026-09-13'),(8,12,'SUSPECT','2026-09-18'),
(9,13,'VICTIM','2026-09-21'),(9,8,'SUSPECT','2026-09-25');

INSERT INTO evidence (evidence_id, case_id, evidence_type, description, collected_at, collected_by) VALUES
(1,1,'PHYSICAL','Recovered mobile phone','2026-05-10 10:00:00',3),
(2,1,'DOCUMENT','Purchase invoice of the phone','2026-05-06 12:00:00',2),
(3,2,'DIGITAL','Bank transaction logs and UPI screenshots','2026-06-14 11:00:00',2),
(4,2,'DIGITAL','Call detail records of the scammer number','2026-06-20 15:00:00',1),
(5,3,'PHOTO_VIDEO','CCTV footage of Varachha Main Road','2026-06-22 16:00:00',6),
(6,3,'FORENSIC','Medical report of the victim','2026-06-23 12:00:00',5),
(7,4,'PHOTO_VIDEO','CCTV footage near Mini Bazaar','2026-07-10 14:00:00',6),
(8,5,'PHYSICAL','Broken lock and crowbar','2026-07-20 11:00:00',9),
(9,5,'FORENSIC','Fingerprints lifted from the door','2026-07-21 13:00:00',8),
(10,7,'DIGITAL','Screenshots of the scam social media profile','2026-09-06 12:00:00',3),
(11,9,'DIGITAL','Ransom call recordings','2026-09-22 18:00:00',5);

INSERT INTO custody_log (evidence_id, seq_no, handed_from, handed_to, handed_at) VALUES
(1,0,3,2,'2026-05-11 09:00:00'),
(1,0,2,1,'2026-05-12 15:00:00'),
(2,0,2,1,'2026-05-07 12:00:00'),
(3,0,2,1,'2026-06-15 10:00:00'),
(3,0,1,3,'2026-06-30 10:00:00'),
(4,0,1,2,'2026-06-21 10:00:00'),
(5,0,6,5,'2026-06-24 10:00:00'),
(5,0,5,4,'2026-07-10 10:00:00'),
(6,0,5,4,'2026-06-26 10:00:00'),
(7,0,6,4,'2026-07-11 10:00:00'),
(8,0,9,8,'2026-07-21 10:00:00'),
(8,0,8,7,'2026-07-25 10:00:00'),
(9,0,8,7,'2026-07-22 10:00:00'),
(10,0,3,2,'2026-09-07 10:00:00'),
(11,0,5,4,'2026-09-23 10:00:00');

INSERT INTO hearing (hearing_id, case_id, court_id, hearing_date, outcome) VALUES
(1,1,1,'2026-07-25 10:30:00','Charges framed; accused pleaded not guilty'),
(2,1,1,'2026-09-10 11:00:00','Judgment delivered; accused convicted'),
(3,2,2,'2026-09-20 11:00:00','Witness examination started'),
(4,2,2,NOW() + INTERVAL 16 DAY,NULL),
(5,3,1,NOW() + INTERVAL 23 DAY,NULL),
(6,5,2,'2026-10-10 12:00:00','Charges framed; next date fixed'),
(7,5,2,NOW() + INTERVAL 8 DAY,NULL),
(8,5,2,NOW() + INTERVAL 43 DAY,NULL);

UPDATE case_file SET status = 'CLOSED', closed_on = '2026-09-15' WHERE case_id = 1;
INSERT INTO status_history (case_id, seq_no, new_status, changed_by, changed_at) VALUES
(1,0,'CLOSED',2,'2026-09-15 16:00:00');