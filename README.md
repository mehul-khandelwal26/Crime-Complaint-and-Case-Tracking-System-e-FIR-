# e-FIR: Crime Complaint and Case Tracking System

FastAPI + MySQL 8 + Jinja2/Bootstrap. B.Tech II CSE DBMS project, SVNIT.

## Setup

1. Install Python 3.11+ and MySQL 8.
2. Clone the repo and open a terminal in it:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your MySQL password and a SECRET_KEY.
4. Build the database in MySQL Workbench (File > Open SQL Script, then Ctrl+Shift+Enter
   with nothing selected). Run in this order:
   1. `sql/schema.sql` (drops and recreates efir_db)
   2. `sql/triggers.sql`
   3. `sql/triggers_part2.sql`
   4. Run `SHOW TRIGGERS;` and confirm there are 15 rows
   5. `sql/indexes.sql`
   6. `sql/views.sql`
   7. `sql/routines.sql` (stored functions and procedures)
   8. `sql/seed.sql`
   *(Optional)* Review `sql/maintenance_crud.sql` for sample UPDATE and DELETE scripts.
5. Create the demo logins: `python seed_users.py`
6. Run the app: `uvicorn main:app --reload`, then open http://127.0.0.1:8000

## Demo accounts (password: demo123)

- Admin/SHO: sho_adajan, sho_varachha, sho_athwa
- Officers: meena, kiran, anita, vikram, pooja, ravi
- Citizens: amit, priya, rohan, sneha, iqbal, kavita
