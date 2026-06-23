# Automatic Report Card Generator (Python + MySQL + Role-based Dashboard)

This project uses a **single Streamlit file** (`app.py`) that provides role-based dashboards:
- Admin: manage students/teachers, enter/update marks, generate report cards
- Teacher: enter/update marks, generate report cards
- Student: view marks, view/download own PDF report card

## Prerequisites
- Python 3.10+
- MySQL server

## Setup
1. Create a database in MySQL (example: `report_cards_db`).
2. Run schema:
   - Open `schema.sql` in your MySQL client and execute it.

3. Configure environment variables (create a `.env` file next to `app.py`):
- `MYSQL_HOST`
- `MYSQL_PORT` (default 3306)
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `MYSQL_DATABASE`

Example `.env`:
```
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=yourpassword
MYSQL_DATABASE=report_cards_db
```

## Install dependencies
```bash
pip install -r requirements.txt
```

## Run
```bash
streamlit run app.py
```

## Seed data
After creating the tables, you need to create at least:
- one admin account (username + password)
- optionally teachers/students (or create through the UI)

If no admin exists, the UI will suggest creating one.

