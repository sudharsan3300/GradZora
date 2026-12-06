AI-POWERED STUDENT PERFORMANCE, CAREER GUIDANCE & PLACEMENT SYSTEM (v4.0)
Django 5.2.19 + MySQL + Explainable Scikit-Learn + Chart.js + ReportLab + OpenPyXL

IMPORTANT DATABASE NOTE
-----------------------
This package preserves your existing MySQL database (`student_performance_db`) and all
existing tables & student records. Do NOT drop, reset, or flush your MySQL database.
All new modules use additive migrations (including a nullable `user` link on `students_student`).

WINDOWS SETUP (PowerShell)
--------------------------
1. Open PowerShell in the `StudentPerformanceSystem` folder (next to `manage.py`):
   cd <your-folder>\StudentPerformanceSystem
2. Activate your virtual environment:
   .\venv\Scripts\Activate.ps1
3. Ensure dependencies are installed:
   pip install -r requirements.txt
4. Configure `.env` (copy `.env.example` to `.env`) OR set environment variables:
   $env:DB_ENGINE = "mysql"   # or "sqlite" for quick local demo
   $env:DB_NAME = "student_performance_db"
   $env:DB_USER = "sps_user"
   $env:DB_PASSWORD = "YOUR_MYSQL_PASSWORD"
   $env:DB_HOST = "127.0.0.1"
   $env:DB_PORT = "3306"
5. Apply ONLY the additive migrations (does NOT delete existing data):
   python manage.py migrate
6. Seed canonical Django role groups & curated Career/Skill/Course catalog:
   python manage.py seed_catalog
7. Run the server:
   python manage.py runserver
8. Open http://127.0.0.1:8000/
   - Unified Login works for ALL users: Administrators, Faculty, Students, Parents/Guardians, and Placement Officers.
   - Students & Parents can self-register via `/accounts/register/` (links automatically by Register Number).
   - If no users exist yet, click "Create the initial Administrator account" on the login page.

FEATURES & PORTALS INCLUDED
---------------------------
1. Unified Auth & Role-Based Portals (Django Groups & Permissions):
   - Administrator & Faculty Portal (`/`, `/faculty/portal/`)
   - Student Portal (`/portal/student/`)
   - Parent / Guardian Portal (`/portal/parent/`, multi-ward & verified guardian links)
   - Placement Officer Portal (`/placements/officer/`)
2. Preserved Academic & Smart Attendance Modules:
   - Students, Subjects, Marks, IAT/Components, Smart Attendance (`/attendance/`), Explainable AI Predictions (`/predictions/`), and Report Studio (`/reports/`)
3. Activities & Verification Workflow (`/activities/`):
   - Student submission with certificate evidence upload -> Faculty approval/rejection -> Auto-populates verified Portfolio & Evidence-Verified Skills
4. Skills & Verified Portfolio (`/skills/`, `/portfolio/`):
   - Separates Self-Declared, Faculty-Assessed, and Evidence-Verified skills; Projects, Certificates, Achievements
5. AI-Based Personalised Career & Course Recommendation (`/career/`):
   - Hybrid XAI SkillGraph + TF-IDF cosine similarity + Academic performance matching
   - Explains why recommended, matched vs missing skills, prerequisites needed, and alternative paths
6. Personalised Learning Roadmap (`/learning/`):
   - One-click roadmap milestones + curated resources + student progress tracker
7. Internship, Job & Placement Management (`/placements/`):
   - Companies, Internships, Job Opportunities, Skill-Match %, Application Pipeline (Saved -> Applied -> Shortlisted -> Interview -> Selected/Rejected/Withdrawn), Interviews & Offers
8. Notification Center (`/notifications/`) & Audit Trail (`/audit/`)
