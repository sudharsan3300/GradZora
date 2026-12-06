from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from academics.models import Subject
from accounts.models import FacultyProfile
from accounts.permissions import (
    GROUP_ADMIN,
    GROUP_FACULTY,
    GROUP_PARENT,
    GROUP_PLACEMENT,
    GROUP_STUDENT,
    assign_user_role,
    ensure_role_groups,
)
from accounts.services import sync_academic_alerts
from activities.models import ActivityCategory, ActivityVerification, StudentActivity
from attendance.models import AttendanceRecord
from audit.services import log_audit
from career_guidance.ai_engine import generate_career_and_course_recommendations
from career_guidance.models import Career, Recommendation, StudentInterest
from career_guidance.seed_catalog import ensure_curated_catalog
from campusmind.knowledge_seed import ensure_campusmind_knowledge
from faculty.models import FacultyMember, StudentAssignment
from learning.models import LearningResource, LearningRoadmap, StudentProgress
from learning.services import create_personalised_roadmap
from marks.models import Assessment, Marks
from notifications.models import Notification
from notifications.services import notify_user
from parents.models import GuardianStudent, ParentProfile
from placements.models import (
    Application,
    Company,
    Internship,
    Interview,
    JobOpportunity,
    Offer,
    OpportunitySkill,
)
from portfolio.models import Achievement, Certificate, Project
from predictions.ml_model import run_batch_predictions
from predictions.models import PerformancePrediction
from skills.models import Skill, SkillAssessment, StudentSkill
from skills.services import promote_skill_from_assessment, promote_skills_from_evidence
from students.models import Student


DEMO_PASSWORD = 'Demo@1234'


class Command(BaseCommand):
    help = (
        'Idempotently populate realistic demo data across all portals '
        '(Admin, Faculty, Student, Parent, Placement) without erasing existing data.'
    )

    @transaction.atomic
    def handle(self, *args, **options):
        ensure_role_groups()
        ensure_curated_catalog()
        ensure_campusmind_knowledge()

        users = self._seed_users()
        subjects = self._seed_subjects()
        self._assign_faculty_subjects(users, subjects)
        students = self._seed_students(users)
        self._seed_mentee_assignments(users, students)
        self._seed_guardian_links(users, students)
        self._seed_marks_and_assessments(students, subjects)
        self._seed_attendance(students, subjects)
        self._seed_predictions_and_alerts(students, subjects)
        self._seed_activities_skills_portfolio(users, students)
        self._seed_career_and_learning(students)
        self._seed_placements(users, students)
        self._seed_notifications_and_audit(users)

        self.stdout.write(self.style.SUCCESS('\nDemo dataset seeded successfully across all portals!'))
        self.stdout.write('Sample Login Credentials (password for all demo accounts: Demo@1234):')
        self.stdout.write('  - Administrator     : admin_demo')
        self.stdout.write('  - Faculty (CSE)     : faculty_demo')
        self.stdout.write('  - Faculty (ECE)     : faculty_ece')
        self.stdout.write('  - Placement Officer : tpo_demo')
        self.stdout.write('  - Student (22CS001) : student_demo')
        self.stdout.write('  - Student (22CS002) : student_rahul')
        self.stdout.write('  - Student (22EC001) : student_divya')
        self.stdout.write('  - Parent / Guardian : parent_demo')

    def _get_or_create_user(self, username, email, first_name, last_name, role_group):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
            },
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        assign_user_role(user, role_group)
        return user

    def _seed_users(self):
        admin_user = self._get_or_create_user(
            'admin_demo', 'admin.demo@sps.edu', 'Arvind', 'Rao', GROUP_ADMIN
        )
        FacultyProfile.objects.update_or_create(
            user=admin_user,
            defaults={
                'role': FacultyProfile.ROLE_ADMIN,
                'employee_id': 'ADM-001',
                'department': 'Administration',
                'designation': 'Dean of Academics',
                'phone': '9840000001',
            },
        )
        FacultyMember.objects.update_or_create(
            user=admin_user,
            defaults={
                'employee_id': 'ADM-001',
                'department': 'Administration',
                'designation': 'Dean of Academics',
                'phone': '9840000001',
            },
        )

        faculty_cse = self._get_or_create_user(
            'faculty_demo', 'priya.nair@sps.edu', 'Priya', 'Nair', GROUP_FACULTY
        )
        FacultyProfile.objects.update_or_create(
            user=faculty_cse,
            defaults={
                'role': FacultyProfile.ROLE_FACULTY,
                'employee_id': 'FAC-CSE-101',
                'department': 'CSE',
                'designation': 'Associate Professor',
                'phone': '9840000101',
            },
        )
        fm_cse, _ = FacultyMember.objects.update_or_create(
            user=faculty_cse,
            defaults={
                'employee_id': 'FAC-CSE-101',
                'department': 'CSE',
                'designation': 'Associate Professor',
                'phone': '9840000101',
            },
        )

        faculty_ece = self._get_or_create_user(
            'faculty_ece', 'karthik.s@sps.edu', 'Karthik', 'Subramanian', GROUP_FACULTY
        )
        FacultyProfile.objects.update_or_create(
            user=faculty_ece,
            defaults={
                'role': FacultyProfile.ROLE_FACULTY,
                'employee_id': 'FAC-ECE-102',
                'department': 'ECE',
                'designation': 'Assistant Professor',
                'phone': '9840000102',
            },
        )
        fm_ece, _ = FacultyMember.objects.update_or_create(
            user=faculty_ece,
            defaults={
                'employee_id': 'FAC-ECE-102',
                'department': 'ECE',
                'designation': 'Assistant Professor',
                'phone': '9840000102',
            },
        )

        tpo_user = self._get_or_create_user(
            'tpo_demo', 'meera.tpo@sps.edu', 'Meera', 'Krishnan', GROUP_PLACEMENT
        )
        FacultyMember.objects.update_or_create(
            user=tpo_user,
            defaults={
                'employee_id': 'TPO-201',
                'department': 'Training & Placement',
                'designation': 'Placement Officer',
                'phone': '9840000201',
                'is_placement_coordinator': True,
            },
        )

        stu_asha = self._get_or_create_user(
            'student_demo', 'asha.22cs001@sps.edu', 'Asha', 'Kumar', GROUP_STUDENT
        )
        stu_rahul = self._get_or_create_user(
            'student_rahul', 'rahul.22cs002@sps.edu', 'Rahul', 'Verma', GROUP_STUDENT
        )
        stu_divya = self._get_or_create_user(
            'student_divya', 'divya.22ec001@sps.edu', 'Divya', 'Menon', GROUP_STUDENT
        )

        parent_user = self._get_or_create_user(
            'parent_demo', 'suresh.parent@sps.edu', 'Suresh', 'Kumar', GROUP_PARENT
        )
        parent_profile, _ = ParentProfile.objects.update_or_create(
            user=parent_user,
            defaults={
                'phone': '9840000901',
                'occupation': 'Senior Systems Engineer',
                'contact_details': 'Chennai, Tamil Nadu',
            },
        )

        return {
            'admin': admin_user,
            'faculty_cse': faculty_cse,
            'faculty_ece': faculty_ece,
            'fm_cse': fm_cse,
            'fm_ece': fm_ece,
            'tpo': tpo_user,
            'stu_asha': stu_asha,
            'stu_rahul': stu_rahul,
            'stu_divya': stu_divya,
            'parent_user': parent_user,
            'parent_profile': parent_profile,
        }

    def _seed_subjects(self):
        subject_specs = [
            ('CS3501', 'Database Management Systems', 'CSE', 3, 5, 4, 'Theory'),
            ('CS3502', 'Machine Learning Foundations', 'CSE', 3, 5, 4, 'Theory_Lab'),
            ('CS3503', 'Computer Networks', 'CSE', 3, 5, 3, 'Theory'),
            ('CS3504', 'Full-Stack Web Laboratory', 'CSE', 3, 5, 2, 'Laboratory'),
            ('EC3501', 'Embedded Systems & IoT', 'ECE', 3, 5, 4, 'Theory_Lab'),
            ('EC3502', 'Digital Signal Processing', 'ECE', 3, 5, 4, 'Theory'),
        ]
        subjects = {}
        for code, name, dept, year, sem, credits, ctype in subject_specs:
            sub, _ = Subject.objects.get_or_create(
                subject_code=code,
                defaults={
                    'subject_name': name,
                    'department': dept,
                    'year': year,
                    'semester': sem,
                    'credits': credits,
                    'course_type': ctype,
                },
            )
            subjects[code] = sub
        return subjects

    def _assign_faculty_subjects(self, users, subjects):
        cse_subs = [subjects[c] for c in ('CS3501', 'CS3502', 'CS3503', 'CS3504')]
        ece_subs = [subjects[c] for c in ('EC3501', 'EC3502')]

        users['faculty_cse'].faculty_profile.assigned_subjects.set(cse_subs)
        users['fm_cse'].assigned_subjects.set(cse_subs)

        users['faculty_ece'].faculty_profile.assigned_subjects.set(ece_subs)
        users['fm_ece'].assigned_subjects.set(ece_subs)

    def _seed_students(self, users):
        specs = [
            ('22CS001', 'Asha Kumar', 'asha.22cs001@sps.edu', 'CSE', 3, 5, 'A', date(2005, 4, 14), users['stu_asha']),
            ('22CS002', 'Rahul Verma', 'rahul.22cs002@sps.edu', 'CSE', 3, 5, 'A', date(2005, 8, 22), users['stu_rahul']),
            ('22CS003', 'Sneha Iyer', 'sneha.22cs003@sps.edu', 'CSE', 3, 5, 'B', date(2005, 2, 9), None),
            ('22EC001', 'Divya Menon', 'divya.22ec001@sps.edu', 'ECE', 3, 5, 'A', date(2005, 6, 30), users['stu_divya']),
            ('22EC002', 'Vikram Raj', 'vikram.22ec002@sps.edu', 'ECE', 3, 5, 'A', date(2005, 11, 5), None),
        ]
        students = {}
        for reg, name, email, dept, year, sem, sec, dob, usr in specs:
            stu, created = Student.objects.get_or_create(
                register_number=reg,
                defaults={
                    'user': usr,
                    'name': name,
                    'email': email,
                    'department': dept,
                    'year': year,
                    'semester': sem,
                    'section': sec,
                    'date_of_birth': dob,
                },
            )
            if not created and usr and stu.user_id is None:
                stu.user = usr
                stu.save(update_fields=['user'])
            students[reg] = stu
        return students

    def _seed_mentee_assignments(self, users, students):
        mapping = [
            (users['fm_cse'], '22CS001', 'High-achieving Backend & AI track mentee'),
            (users['fm_cse'], '22CS002', 'Attendance & Networks support watch'),
            (users['fm_cse'], '22CS003', 'Full-Stack project showcase lead'),
            (users['fm_ece'], '22EC001', 'IoT lab hardware lead'),
            (users['fm_ece'], '22EC002', 'Regular academic mentoring'),
        ]
        for fm, reg, note in mapping:
            StudentAssignment.objects.get_or_create(
                faculty=fm,
                student=students[reg],
                academic_year='2026-2027',
                defaults={'notes': note, 'is_active': True},
            )

    def _seed_guardian_links(self, users, students):
        now = timezone.now()
        # Verified multi-ward links for parent_demo (Asha & Divya)
        for reg, rel in [('22CS001', 'Father'), ('22EC001', 'Guardian')]:
            GuardianStudent.objects.get_or_create(
                parent=users['parent_profile'],
                student=students[reg],
                defaults={
                    'relationship': rel,
                    'verified': True,
                    'verified_by': users['admin'],
                    'verified_at': now,
                },
            )
        # One pending guardian link so Faculty/Admin sees an actionable item in Guardian Links
        GuardianStudent.objects.get_or_create(
            parent=users['parent_profile'],
            student=students['22CS002'],
            defaults={
                'relationship': 'Other',
                'verified': False,
            },
        )

    def _seed_marks_and_assessments(self, students, subjects):
        # (reg, code, internal, semester, iat1_obt/max, iat2_obt/max)
        records = [
            # Asha (High performer)
            ('22CS001', 'CS3501', Decimal('36'), Decimal('52'), Decimal('35'), Decimal('40'), Decimal('37'), Decimal('40')),
            ('22CS001', 'CS3502', Decimal('45'), Decimal('44'), Decimal('43'), Decimal('50'), Decimal('46'), Decimal('50')),
            ('22CS001', 'CS3503', Decimal('33'), Decimal('47'), Decimal('32'), Decimal('40'), Decimal('34'), Decimal('40')),
            ('22CS001', 'CS3504', Decimal('55'), Decimal('36'), Decimal('52'), Decimal('60'), Decimal('56'), Decimal('60')),
            # Rahul (Moderate / At-Risk in CS3503)
            ('22CS002', 'CS3501', Decimal('22'), Decimal('32'), Decimal('20'), Decimal('40'), Decimal('23'), Decimal('40')),
            ('22CS002', 'CS3502', Decimal('25'), Decimal('31'), Decimal('24'), Decimal('50'), Decimal('26'), Decimal('50')),
            ('22CS002', 'CS3503', Decimal('16'), Decimal('24'), Decimal('14'), Decimal('40'), Decimal('17'), Decimal('40')),
            ('22CS002', 'CS3504', Decimal('38'), Decimal('24'), Decimal('35'), Decimal('60'), Decimal('40'), Decimal('60')),
            # Sneha (Strong Full-Stack)
            ('22CS003', 'CS3501', Decimal('34'), Decimal('48'), Decimal('33'), Decimal('40'), Decimal('35'), Decimal('40')),
            ('22CS003', 'CS3502', Decimal('40'), Decimal('39'), Decimal('38'), Decimal('50'), Decimal('41'), Decimal('50')),
            ('22CS003', 'CS3503', Decimal('30'), Decimal('43'), Decimal('29'), Decimal('40'), Decimal('31'), Decimal('40')),
            ('22CS003', 'CS3504', Decimal('56'), Decimal('37'), Decimal('55'), Decimal('60'), Decimal('57'), Decimal('60')),
            # Divya (Strong ECE)
            ('22EC001', 'EC3501', Decimal('46'), Decimal('43'), Decimal('44'), Decimal('50'), Decimal('47'), Decimal('50')),
            ('22EC001', 'EC3502', Decimal('34'), Decimal('49'), Decimal('33'), Decimal('40'), Decimal('35'), Decimal('40')),
            # Vikram (Average ECE)
            ('22EC002', 'EC3501', Decimal('28'), Decimal('29'), Decimal('26'), Decimal('50'), Decimal('29'), Decimal('50')),
            ('22EC002', 'EC3502', Decimal('21'), Decimal('30'), Decimal('20'), Decimal('40'), Decimal('22'), Decimal('40')),
        ]
        today = timezone.localdate()
        for reg, code, int_m, sem_m, iat1, iat1_max, iat2, iat2_max in records:
            stu = students[reg]
            sub = subjects[code]
            if not Marks.objects.filter(student=stu, subject=sub).exists():
                Marks.objects.create(
                    student=stu,
                    subject=sub,
                    internal_marks=int_m,
                    semester_marks=sem_m,
                )
            Assessment.objects.get_or_create(
                student=stu,
                subject=sub,
                assessment_type='IAT1',
                assessment_name=f'{code} IAT-1',
                defaults={
                    'marks_obtained': iat1,
                    'maximum_marks': iat1_max,
                    'assessment_date': today - timedelta(days=45),
                },
            )
            Assessment.objects.get_or_create(
                student=stu,
                subject=sub,
                assessment_type='IAT2',
                assessment_name=f'{code} IAT-2',
                defaults={
                    'marks_obtained': iat2,
                    'maximum_marks': iat2_max,
                    'assessment_date': today - timedelta(days=18),
                },
            )

    def _seed_attendance(self, students, subjects):
        today = timezone.localdate()
        # Pattern of 12 sessions per student-subject
        patterns = {
            '22CS001': ['P', 'P', 'P', 'OD', 'P', 'P', 'P', 'A', 'P', 'P', 'P', 'P'],  # 91.7%
            '22CS002': ['P', 'A', 'P', 'A', 'P', 'A', 'P', 'P', 'A', 'P', 'P', 'P'],  # 66.7% (<75%)
            '22CS003': ['P', 'P', 'OD', 'P', 'P', 'P', 'A', 'P', 'P', 'P', 'P', 'P'],  # 91.7%
            '22EC001': ['P', 'P', 'P', 'P', 'OD', 'P', 'P', 'A', 'P', 'P', 'P', 'P'],  # 91.7%
            '22EC002': ['P', 'A', 'P', 'P', 'A', 'P', 'P', 'A', 'P', 'P', 'P', 'A'],  # 66.7% (<75%)
        }
        dept_subjects = {
            'CSE': ['CS3501', 'CS3502', 'CS3503', 'CS3504'],
            'ECE': ['EC3501', 'EC3502'],
        }
        for reg, stu in students.items():
            pat = patterns[reg]
            for s_idx, code in enumerate(dept_subjects[stu.department]):
                sub = subjects[code]
                for day_idx, status in enumerate(pat):
                    rec_date = today - timedelta(days=(day_idx + 1) * 2 + s_idx)
                    AttendanceRecord.objects.get_or_create(
                        student=stu,
                        subject=sub,
                        date=rec_date,
                        defaults={
                            'status': status,
                            'remarks': 'OD for Hackathon' if status == 'OD' else '',
                        },
                    )

    def _seed_predictions_and_alerts(self, students, subjects):
        stu_qs = Student.objects.filter(id__in=[s.id for s in students.values()])
        sub_qs = Subject.objects.filter(id__in=[s.id for s in subjects.values()])
        if not PerformancePrediction.objects.filter(student__in=stu_qs).exists():
            run_batch_predictions(stu_qs, sub_qs)
        sync_academic_alerts()

    def _seed_activities_skills_portfolio(self, users, students):
        cat_hack = ActivityCategory.objects.get(name='Hackathons')
        cat_work = ActivityCategory.objects.get(name='Workshops')
        cat_paper = ActivityCategory.objects.get(name='Paper presentations')
        cat_comp = ActivityCategory.objects.get(name='Technical competitions')

        sk_python = Skill.objects.get(name='Python')
        sk_django = Skill.objects.get(name='Django & REST APIs')
        sk_sql = Skill.objects.get(name='SQL & Database Management')
        sk_git = Skill.objects.get(name='Git & GitHub')
        sk_cloud = Skill.objects.get(name='Docker & Cloud Basics')
        sk_ml = Skill.objects.get(name='Machine Learning')
        sk_react = Skill.objects.get(name='React')
        sk_js = Skill.objects.get(name='JavaScript')
        sk_html = Skill.objects.get(name='HTML & CSS')
        sk_iot = Skill.objects.get(name='Embedded C & IoT')
        sk_linux = Skill.objects.get(name='Networking & Linux')

        today = timezone.localdate()

        # 1. Asha (22CS001) - Approved activities + 1 Pending activity
        act_sih, created = StudentActivity.objects.get_or_create(
            student=students['22CS001'],
            title='Smart India Hackathon National Finalist',
            defaults={
                'category': cat_hack,
                'date': today - timedelta(days=40),
                'organizer': 'Ministry of Education Innovation Cell',
                'level': 'National',
                'description': 'Built an AI-driven campus placement and skill-gap recommendation prototype in 36 hours.',
                'status': StudentActivity.STATUS_APPROVED,
            },
        )
        if created:
            act_sih.skills_gained.set([sk_python, sk_django, sk_sql])
            ActivityVerification.objects.create(
                activity=act_sih,
                faculty=users['fm_cse'],
                reviewed_by=users['faculty_cse'],
                decision=ActivityVerification.DECISION_APPROVED,
                feedback='Verified national hackathon participation certificate.',
            )
            promote_skills_from_evidence(students['22CS001'], [sk_python, sk_django, sk_sql], f'Approved activity: {act_sih.title}')

        act_aws, created = StudentActivity.objects.get_or_create(
            student=students['22CS001'],
            title='Cloud Containers & CI/CD Bootcamp',
            defaults={
                'category': cat_work,
                'date': today - timedelta(days=25),
                'organizer': 'CSE Cloud Club',
                'level': 'College',
                'description': 'Hands-on Docker containerization and Linux deployment workshop.',
                'status': StudentActivity.STATUS_APPROVED,
            },
        )
        if created:
            act_aws.skills_gained.set([sk_cloud, sk_git])
            ActivityVerification.objects.create(
                activity=act_aws,
                faculty=users['fm_cse'],
                reviewed_by=users['faculty_cse'],
                decision=ActivityVerification.DECISION_APPROVED,
                feedback='Attendance and lab completion confirmed.',
            )
            promote_skills_from_evidence(students['22CS001'], [sk_cloud, sk_git], f'Approved workshop: {act_aws.title}')

        act_pending, created = StudentActivity.objects.get_or_create(
            student=students['22CS001'],
            title='IEEE Paper Presentation on Explainable Academic AI',
            defaults={
                'category': cat_paper,
                'date': today - timedelta(days=5),
                'organizer': 'IEEE Student Chapter',
                'level': 'National',
                'description': 'Presented findings on transparent linear regression risk scoring for undergraduate cohorts.',
                'status': StudentActivity.STATUS_PENDING,
            },
        )
        if created:
            act_pending.skills_gained.set([sk_ml])

        # Rahul (22CS002) - 1 Pending activity
        act_rahul, created = StudentActivity.objects.get_or_create(
            student=students['22CS002'],
            title='Intra-College Debugging Sprint',
            defaults={
                'category': cat_comp,
                'date': today - timedelta(days=7),
                'organizer': 'CSE Coding Club',
                'level': 'College',
                'description': 'Solved 4 algorithmic debugging challenges in Python.',
                'status': StudentActivity.STATUS_PENDING,
            },
        )
        if created:
            act_rahul.skills_gained.set([sk_python])

        # Divya (22EC001) - 1 Approved activity
        act_divya, created = StudentActivity.objects.get_or_create(
            student=students['22EC001'],
            title='State IoT Smart Energy Challenge Winner',
            defaults={
                'category': cat_comp,
                'date': today - timedelta(days=30),
                'organizer': 'State Engineering Consortium',
                'level': 'State',
                'description': 'Designed an ESP32 telemetry node monitoring real-time power factor over MQTT.',
                'status': StudentActivity.STATUS_APPROVED,
            },
        )
        if created:
            act_divya.skills_gained.set([sk_iot, sk_linux])
            ActivityVerification.objects.create(
                activity=act_divya,
                faculty=users['fm_ece'],
                reviewed_by=users['faculty_ece'],
                decision=ActivityVerification.DECISION_APPROVED,
                feedback='Verified winner trophy and project demo.',
            )
            promote_skills_from_evidence(students['22EC001'], [sk_iot, sk_linux], f'Approved competition: {act_divya.title}')

        # 2. Faculty Skill Assessments
        assessments_spec = [
            (students['22CS001'], sk_python, Decimal('90'), users['fm_cse'], users['faculty_cse'], 'Strong clean Python & OOP coding.'),
            (students['22CS001'], sk_sql, Decimal('84'), users['fm_cse'], users['faculty_cse'], 'Excellent relational normalization and complex joins.'),
            (students['22CS002'], sk_python, Decimal('62'), users['fm_cse'], users['faculty_cse'], 'Good fundamentals; practice file & exception handling.'),
            (students['22CS003'], sk_js, Decimal('88'), users['fm_cse'], users['faculty_cse'], 'Strong async JS and component architecture.'),
            (students['22EC001'], sk_iot, Decimal('91'), users['fm_ece'], users['faculty_ece'], 'Outstanding microcontroller & sensor interfacing.'),
        ]
        for stu, sk, score, fm, usr, remarks in assessments_spec:
            if not SkillAssessment.objects.filter(student=stu, skill=sk).exists():
                sa = SkillAssessment.objects.create(
                    student=stu,
                    skill=sk,
                    score=score,
                    evaluator=fm,
                    evaluated_by=usr,
                    remarks=remarks,
                )
                promote_skill_from_assessment(sa)

        # Self-declared skills for contrast
        for stu, sk, prof, note in [
            (students['22CS001'], sk_ml, StudentSkill.PROFICIENCY_INTERMEDIATE, 'Completed scikit-learn regression mini-project'),
            (students['22CS001'], sk_react, StudentSkill.PROFICIENCY_BEGINNER, 'Building UI components in weekend study'),
            (students['22CS002'], sk_html, StudentSkill.PROFICIENCY_BEGINNER, 'Self-paced frontend basics'),
        ]:
            StudentSkill.objects.get_or_create(
                student=stu,
                skill=sk,
                defaults={
                    'proficiency_level': prof,
                    'source_type': StudentSkill.SOURCE_SELF,
                    'verified': False,
                    'evidence_note': note,
                },
            )

        # Evidence-verified skills for Sneha
        promote_skills_from_evidence(students['22CS003'], [sk_react, sk_html, sk_git], 'Verified Full-Stack Portfolio Project')
        promote_skills_from_evidence(students['22EC001'], [sk_python], 'Verified IoT Telemetry Python Backend')

        # 3. Portfolio: Projects, Certificates, Achievements
        proj1, created = Project.objects.get_or_create(
            student=students['22CS001'],
            title='Campus Placement & Skill Tracker',
            defaults={
                'description': 'Full-stack Django + MySQL portal tracking student skills, internships, and interview rounds.',
                'technologies': 'Python, Django, MySQL, Chart.js',
                'repository_url': 'https://github.com/demo-student/campus-placement-tracker',
                'live_url': 'https://placement-tracker.demo.local',
                'is_verified': True,
            },
        )
        if created:
            proj1.skills.set([sk_python, sk_django, sk_sql, sk_git])

        proj2, created = Project.objects.get_or_create(
            student=students['22CS001'],
            title='Attendance Risk Early-Warning Notebook',
            defaults={
                'description': 'Exploratory analysis and linear regression model flagging attendance shortages early.',
                'technologies': 'Python, Scikit-Learn, Pandas',
                'repository_url': 'https://github.com/demo-student/attendance-risk-ml',
                'is_verified': False,
            },
        )
        if created:
            proj2.skills.set([sk_python, sk_ml])

        proj3, created = Project.objects.get_or_create(
            student=students['22CS003'],
            title='Interactive Course Planner SPA',
            defaults={
                'description': 'Responsive React web application for planning semester credits and study schedules.',
                'technologies': 'React, JavaScript, HTML, CSS',
                'repository_url': 'https://github.com/demo-student/course-planner-spa',
                'is_verified': True,
            },
        )
        if created:
            proj3.skills.set([sk_react, sk_js, sk_html])

        proj4, created = Project.objects.get_or_create(
            student=students['22EC001'],
            title='ESP32 Smart Campus Energy Monitor',
            defaults={
                'description': 'Low-power IoT sensor node publishing classroom energy usage over MQTT to a Python collector.',
                'technologies': 'Embedded C, ESP32, MQTT, Python',
                'repository_url': 'https://github.com/demo-student/esp32-energy-monitor',
                'is_verified': True,
            },
        )
        if created:
            proj4.skills.set([sk_iot, sk_python, sk_linux])

        cert1, created = Certificate.objects.get_or_create(
            student=students['22CS001'],
            certificate_name='Python & Django REST Backend Specialization',
            defaults={
                'issuer': 'Coursera / Meta',
                'issue_date': today - timedelta(days=60),
                'credential_id': 'META-DJ-2026-001',
                'is_verified': True,
            },
        )
        if created:
            cert1.skills.set([sk_python, sk_django, sk_sql])

        Certificate.objects.get_or_create(
            student=students['22CS003'],
            certificate_name='Modern Frontend Engineering with React',
            defaults={
                'issuer': 'freeCodeCamp',
                'issue_date': today - timedelta(days=50),
                'credential_id': 'FCC-REACT-8841',
                'is_verified': True,
            },
        )

        Achievement.objects.get_or_create(
            student=students['22CS001'],
            title='Smart India Hackathon 2026 — National Finalist',
            defaults={
                'achievement_type': 'Hackathon',
                'description': 'Selected among top 5 teams nationwide in the EdTech problem statement.',
                'date': today - timedelta(days=40),
                'linked_activity': act_sih,
                'is_verified': True,
            },
        )
        Achievement.objects.get_or_create(
            student=students['22CS001'],
            title='Department Topper — Semester 4',
            defaults={
                'achievement_type': 'Academic',
                'description': 'Secured 9.2 SGPA in Semester 4 examinations.',
                'date': today - timedelta(days=90),
                'is_verified': True,
            },
        )
        Achievement.objects.get_or_create(
            student=students['22EC001'],
            title='1st Prize — State IoT Smart Energy Challenge',
            defaults={
                'achievement_type': 'Competition',
                'description': 'Awarded 1st place for real-time telemetry and low-cost hardware design.',
                'date': today - timedelta(days=30),
                'linked_activity': act_divya,
                'is_verified': True,
            },
        )

    def _seed_career_and_learning(self, students):
        interests_map = {
            '22CS001': [
                ('Backend Engineering', 5, 'Enjoy designing APIs and relational schemas'),
                ('Data Science & AI', 4, 'Interested in explainable ML pipelines'),
            ],
            '22CS002': [
                ('Full-Stack Web', 4, 'Building practical web utilities'),
            ],
            '22CS003': [
                ('Full-Stack Web', 5, 'Love interactive UI and React'),
                ('UI/UX & Product', 4, 'Focus on accessible frontend design'),
            ],
            '22EC001': [
                ('Embedded & IoT', 5, 'Hardware + cloud telemetry'),
                ('Cloud & DevOps', 4, 'Linux servers and containers'),
            ],
        }
        for reg, items in interests_map.items():
            stu = students[reg]
            for cat, pref, notes in items:
                StudentInterest.objects.get_or_create(
                    student=stu,
                    interest_category=cat,
                    defaults={'preference': pref, 'notes': notes},
                )
            if not Recommendation.objects.filter(student=stu).exists():
                generate_career_and_course_recommendations(stu)

        roadmap_targets = [
            ('22CS001', 'Backend Developer'),
            ('22CS003', 'Full-Stack Web Developer'),
            ('22EC001', 'Cloud & DevOps Engineer'),
        ]
        for reg, career_name in roadmap_targets:
            stu = students[reg]
            career = Career.objects.filter(name=career_name).first()
            if career and not LearningRoadmap.objects.filter(student=stu, is_active=True).exists():
                create_personalised_roadmap(stu, career)

        # Sample learning resource progress for Asha
        for res in LearningResource.objects.all()[:2]:
            StudentProgress.objects.get_or_create(
                student=students['22CS001'],
                resource=res,
                defaults={
                    'progress_percentage': 100 if 'Python' in res.skill.name else 60,
                    'notes': 'Completed exercises and notes.',
                },
            )

    def _seed_placements(self, users, students):
        today = timezone.localdate()
        sk_python = Skill.objects.get(name='Python')
        sk_django = Skill.objects.get(name='Django & REST APIs')
        sk_sql = Skill.objects.get(name='SQL & Database Management')
        sk_react = Skill.objects.get(name='React')
        sk_js = Skill.objects.get(name='JavaScript')
        sk_iot = Skill.objects.get(name='Embedded C & IoT')
        sk_linux = Skill.objects.get(name='Networking & Linux')

        zoho, _ = Company.objects.get_or_create(
            name='Zoho Corp',
            defaults={
                'website': 'https://www.zoho.com',
                'industry': 'Software & SaaS',
                'location': 'Chennai',
                'contact_email': 'campus@zoho.demo',
                'description': 'Product engineering company building enterprise cloud suites.',
            },
        )
        freshworks, _ = Company.objects.get_or_create(
            name='Freshworks',
            defaults={
                'website': 'https://www.freshworks.com',
                'industry': 'Cloud & Customer Experience',
                'location': 'Chennai',
                'contact_email': 'university@freshworks.demo',
                'description': 'Global SaaS leader in customer engagement and IT service software.',
            },
        )
        bosch, _ = Company.objects.get_or_create(
            name='Bosch Global Software',
            defaults={
                'website': 'https://www.bosch-softwaretechnologies.com',
                'industry': 'Embedded & Mobility Tech',
                'location': 'Bengaluru',
                'contact_email': 'careers@bosch.demo',
                'description': 'Automotive software, IoT telemetry, and connected mobility engineering.',
            },
        )

        intern_zoho, created = Internship.objects.get_or_create(
            company=zoho,
            role='Python Backend Developer Intern',
            defaults={
                'duration': '6 Months',
                'stipend': '25,000 / month',
                'eligibility': 'CSE / IT (>= 65% avg)',
                'min_marks_pct': Decimal('65.00'),
                'department_filter': 'CSE',
                'deadline': today + timedelta(days=30),
                'description': 'Build REST APIs, database queries, and automated tests with our backend team.',
                'is_active': True,
                'created_by': users['tpo'],
            },
        )
        if created:
            for sk in (sk_python, sk_django, sk_sql):
                OpportunitySkill.objects.create(internship=intern_zoho, skill=sk, importance='Required')

        intern_bosch, created = Internship.objects.get_or_create(
            company=bosch,
            role='Embedded & IoT Firmware Intern',
            defaults={
                'duration': '6 Months',
                'stipend': '22,000 / month',
                'eligibility': 'ECE / CSE (>= 60% avg)',
                'min_marks_pct': Decimal('60.00'),
                'department_filter': 'ECE, CSE',
                'deadline': today + timedelta(days=40),
                'description': 'Work on microcontroller telemetry, Linux gateways, and sensor protocols.',
                'is_active': True,
                'created_by': users['tpo'],
            },
        )
        if created:
            for sk in (sk_iot, sk_linux, sk_python):
                OpportunitySkill.objects.create(internship=intern_bosch, skill=sk, importance='Required')

        job_fresh, created = JobOpportunity.objects.get_or_create(
            company=freshworks,
            job_role='Full-Stack Software Engineer',
            defaults={
                'package': '8.5 LPA',
                'eligibility': 'CSE / IT (>= 70% avg)',
                'min_marks_pct': Decimal('70.00'),
                'department_filter': 'CSE',
                'deadline': today + timedelta(days=45),
                'description': 'Develop responsive React interfaces backed by scalable REST microservices.',
                'is_active': True,
                'created_by': users['tpo'],
            },
        )
        if created:
            for sk in (sk_react, sk_js, sk_python, sk_sql):
                OpportunitySkill.objects.create(job_opportunity=job_fresh, skill=sk, importance='Required')

        job_zoho, created = JobOpportunity.objects.get_or_create(
            company=zoho,
            job_role='Member Technical Staff (Backend)',
            defaults={
                'package': '9.0 LPA',
                'eligibility': 'All Circuits (>= 70% avg)',
                'min_marks_pct': Decimal('70.00'),
                'department_filter': 'CSE, ECE',
                'deadline': today + timedelta(days=35),
                'description': 'Core product backend systems, SQL performance tuning, and distributed services.',
                'is_active': True,
                'created_by': users['tpo'],
            },
        )
        if created:
            for sk in (sk_python, sk_sql, sk_django):
                OpportunitySkill.objects.create(job_opportunity=job_zoho, skill=sk, importance='Required')

        # Sample Applications, Interview & Offer
        app_asha, created = Application.objects.get_or_create(
            student=students['22CS001'],
            internship=intern_zoho,
            defaults={
                'status': Application.STATUS_INTERVIEW,
                'cover_note': 'Built a Django + MySQL placement tracker and reached SIH finals.',
            },
        )
        if created:
            Interview.objects.create(
                application=app_asha,
                round='Technical Round 1',
                date=timezone.now() + timedelta(days=4),
                mode='Online',
                meeting_link='https://meet.demo.local/zoho-tech-r1',
                result=Interview.RESULT_SCHEDULED,
                feedback='Shortlisted based on verified Python & SQL scores.',
            )

        app_sneha, created = Application.objects.get_or_create(
            student=students['22CS003'],
            job_opportunity=job_fresh,
            defaults={
                'status': Application.STATUS_SELECTED,
                'cover_note': 'React & JavaScript portfolio with verified projects.',
            },
        )
        if created:
            Interview.objects.create(
                application=app_sneha,
                round='Final HR & Architecture Round',
                date=timezone.now() - timedelta(days=3),
                mode='In-Person',
                result=Interview.RESULT_CLEARED,
                feedback='Excellent React architecture knowledge.',
            )
            Offer.objects.create(
                student=students['22CS003'],
                company=freshworks,
                application=app_sneha,
                offer_type='Full-Time',
                role_title='Full-Stack Software Engineer',
                package_details='8.5 LPA',
                status='Issued',
            )

        Application.objects.get_or_create(
            student=students['22EC001'],
            internship=intern_bosch,
            defaults={
                'status': Application.STATUS_SHORTLISTED,
                'cover_note': 'Winner of State IoT Smart Energy Challenge with ESP32 telemetry.',
            },
        )

    def _seed_notifications_and_audit(self, users):
        if not Notification.objects.filter(recipient=users['stu_asha']).exists():
            notify_user(
                users['stu_asha'],
                'Interview Scheduled: Zoho Corp — Python Backend Developer Intern',
                'Technical Round 1 scheduled in 4 days (Online). Review your Backend Developer roadmap!',
                notification_type=Notification.TYPE_PLACEMENT,
                link_url='/placements/my-applications/',
            )
            notify_user(
                users['stu_asha'],
                'AI Career Recommendations Ready',
                'Your Hybrid-XAI Career Studio generated personalised matches including Backend Developer.',
                notification_type=Notification.TYPE_CAREER,
                link_url='/career/',
            )
        if not Notification.objects.filter(recipient=users['parent_user']).exists():
            notify_user(
                users['parent_user'],
                'Guardian Link Verified for Asha Kumar',
                'You can now track Asha Kumar’s marks, attendance, verified portfolio, and learning roadmap.',
                notification_type=Notification.TYPE_GUARDIAN,
                link_url='/portal/parent/',
            )
        if not Notification.objects.filter(recipient=users['faculty_cse']).exists():
            notify_user(
                users['faculty_cse'],
                'Pending Activity & Guardian Verifications',
                '2 student activities and 1 guardian link request are awaiting your review in Mentoring Hub.',
                notification_type=Notification.TYPE_ACTIVITY,
                link_url='/faculty/portal/',
            )

        log_audit(
            users['admin'],
            'SEED_DEMO',
            'Populated demo dataset across all portals',
            model_name='System',
            details='Ran python manage.py seed_demo',
        )
