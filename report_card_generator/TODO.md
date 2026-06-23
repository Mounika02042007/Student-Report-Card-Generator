# TODO — Automatic Report Card Generator (Python + MySQL)

## Step 1: Create project scaffold
- Create folder: `report_card_generator/`
- Add single-file app: `app.py`
- Add SQL schema: `schema.sql`
- Add `requirements.txt`
- Add `README.md` with setup/run instructions

## Step 2: Database layer (MySQL)
- Add connection helpers (env-based config)
- Implement schema-driven access for:
  - users, students, subjects, terms, marks, report_cards

## Step 3: Authentication + RBAC
- Implement secure login for Admin/Teacher/Student
- Use password hashing (bcrypt)
- Create session handling in Streamlit
- Enforce permissions per role

## Step 4: Report card logic
- CRUD student + marks (Admin/Teacher)
- Generate report card (Admin/Teacher)
- Record generated PDFs in DB

## Step 5: PDF generation
- Generate PDF using reportlab
- Save to `generated_reports/`
- Ensure Student can download only their own PDF

## Step 6: Streamlit UI
- Single `app.py` with:
  - login page + role selector
  - Admin dashboard
  - Teacher dashboard
  - Student dashboard
- Add download buttons for PDFs

## Step 7: Testing & demo
- Verify login flows
- Verify marks entry/update
- Verify report card generation + download

