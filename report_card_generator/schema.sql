-- MySQL schema for Automatic Report Card Generator
-- Run in your MySQL client (set database name first if needed).

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  role ENUM('admin','teacher','student') NOT NULL,
  username VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARBINARY(60) NULL,
  -- For teachers/students we store their external identifiers
  teacher_id VARCHAR(50) NULL UNIQUE,
  student_id INT NULL UNIQUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
  student_id INT AUTO_INCREMENT PRIMARY KEY,
  roll_no VARCHAR(50) NOT NULL UNIQUE,
  first_name VARCHAR(100) NOT NULL,
  last_name VARCHAR(100) NOT NULL,
  date_of_birth DATE NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS teachers (
  teacher_id VARCHAR(50) PRIMARY KEY,
  first_name VARCHAR(100) NOT NULL,
  last_name VARCHAR(100) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subjects (
  subject_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS terms (
  term_id INT AUTO_INCREMENT PRIMARY KEY,
  term_name VARCHAR(50) NOT NULL,  -- e.g., Term 1, Term 2
  academic_year VARCHAR(20) NOT NULL, -- e.g., 2025-2026
  UNIQUE(term_name, academic_year)
);

CREATE TABLE IF NOT EXISTS marks (
  id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT NOT NULL,
  subject_id INT NOT NULL,
  term_id INT NOT NULL,
  marks_obtained DECIMAL(6,2) NOT NULL DEFAULT 0,
  max_marks DECIMAL(6,2) NOT NULL DEFAULT 100,
  -- optional remarks
  teacher_remark VARCHAR(255) NULL,
  updated_by_user INT NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(student_id, subject_id, term_id),
  CONSTRAINT fk_marks_student FOREIGN KEY (student_id) REFERENCES students(student_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_marks_subject FOREIGN KEY (subject_id) REFERENCES subjects(subject_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_marks_term FOREIGN KEY (term_id) REFERENCES terms(term_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_marks_updated_by FOREIGN KEY (updated_by_user) REFERENCES users(id)
    ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS report_cards (
  id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT NOT NULL,
  term_id INT NOT NULL,
  generated_by_user INT NOT NULL,
  generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  pdf_path VARCHAR(500) NOT NULL,
  total_obtained DECIMAL(10,2) NOT NULL DEFAULT 0,
  total_max DECIMAL(10,2) NOT NULL DEFAULT 0,
  percentage DECIMAL(6,2) NOT NULL DEFAULT 0,
  UNIQUE(student_id, term_id),
  CONSTRAINT fk_report_student FOREIGN KEY (student_id) REFERENCES students(student_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_report_term FOREIGN KEY (term_id) REFERENCES terms(term_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_report_generated_by FOREIGN KEY (generated_by_user) REFERENCES users(id)
    ON DELETE RESTRICT
);

