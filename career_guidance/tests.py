from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import Subject
from accounts.permissions import (
    GROUP_ADMIN,
    GROUP_FACULTY,
    GROUP_PARENT,
    GROUP_PLACEMENT,
    GROUP_STUDENT,
    assign_user_role,
    ensure_role_groups,
)
from activities.models import ActivityCategory, ActivityVerification, StudentActivity
from audit.models import AuditLog
from career_guidance.models import Career, Recommendation, RecommendationItem, StudentInterest
from career_guidance.seed_catalog import ensure_curated_catalog
from learning.models import LearningRoadmap, RoadmapGoal
from marks.models import Marks
from notifications.models import Notification
from parents.models import GuardianStudent, ParentProfile
from placements.models import Application, Company, Internship
from portfolio.models import Achievement, Project
from skills.models import Skill, SkillAssessment, StudentSkill
from students.models import Student


class FullSystemPortalsAndAIIntegrationTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        ensure_curated_catalog()

        # Users across all 5 Django Group roles
        self.admin_user = User.objects.create_user('admin1', 'admin@example.com', 'Pass12345!')
        assign_user_role(self.admin_user, GROUP_ADMIN)

        self.faculty_user = User.objects.create_user('faculty1', 'faculty@example.com', 'Pass12345!', first_name='Prof', last_name='Rao')
        assign_user_role(self.faculty_user, GROUP_FACULTY)

        self.placement_user = User.objects.create_user('tpo1', 'tpo@example.com', 'Pass12345!', first_name='Placement', last_name='Officer')
        assign_user_role(self.placement_user, GROUP_PLACEMENT)

        self.student_user = User.objects.create_user('stu1', 'stu1@example.com', 'Pass12345!', first_name='Asha', last_name='Kumar')
        assign_user_role(self.student_user, GROUP_STUDENT)
        self.student1 = Student.objects.create(
            user=self.student_user,
            register_number='22CS001',
            name='Asha Kumar',
            email='stu1@example.com',
            department='CSE',
            year=3,
            semester=5,
            section='A',
        )
        self.student2 = Student.objects.create(
            register_number='22CS002',
            name='Bala Nair',
            email='stu2@example.com',
            department='CSE',
            year=3,
            semester=5,
            section='A',
        )

        self.parent_user = User.objects.create_user('parent1', 'parent1@example.com', 'Pass12345!', first_name='Ramesh', last_name='Kumar')
        assign_user_role(self.parent_user, GROUP_PARENT)
        self.parent_profile = ParentProfile.objects.create(user=self.parent_user, phone='9876543210')

        self.subject = Subject.objects.create(
            subject_code='CS3501',
            subject_name='Database Management Systems',
            department='CSE',
            year=3,
            semester=5,
            credits=4,
            course_type='Theory',
        )
        Marks.objects.create(
            student=self.student1,
            subject=self.subject,
            internal_marks=Decimal('36'),
            semester_marks=Decimal('52'),
        )

    def test_universal_login_routes_each_role_to_own_portal(self):
        # Student login -> /portal/student/
        resp = self.client.post(reverse('accounts:login'), {'username': 'stu1', 'password': 'Pass12345!'})
        self.assertRedirects(resp, reverse('portal_student'))
        self.client.logout()

        # Parent login -> /portal/parent/
        resp = self.client.post(reverse('accounts:login'), {'username': 'parent1', 'password': 'Pass12345!'})
        self.assertRedirects(resp, reverse('portal_parent'))
        self.client.logout()

        # Placement officer login -> /placements/officer/
        resp = self.client.post(reverse('accounts:login'), {'username': 'tpo1', 'password': 'Pass12345!'})
        self.assertRedirects(resp, reverse('placements:officer_portal'))
        self.client.logout()

        # Faculty login -> /
        resp = self.client.post(reverse('accounts:login'), {'username': 'faculty1', 'password': 'Pass12345!'})
        self.assertRedirects(resp, reverse('home'))

    def test_student_and_parent_self_registration(self):
        # Register new student linking to unclaimed student2
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'reg_role': 'student',
                'register_number': '22CS002',
                'full_name': 'Bala Nair',
                'email': 'stu2@example.com',
                'department': 'CSE',
                'year': 3,
                'semester': 5,
                'section': 'A',
                'username': 'bala22',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
            },
        )
        self.assertRedirects(resp, reverse('portal_student'))
        self.student2.refresh_from_db()
        self.assertEqual(self.student2.user.username, 'bala22')
        self.client.logout()

        # Register new parent linking to 22CS001 (starts unverified)
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'reg_role': 'parent',
                'full_name': 'Meena Nair',
                'email': 'meena@example.com',
                'phone': '9998887776',
                'occupation': 'Engineer',
                'student_register_number': '22CS001',
                'relationship': 'Mother',
                'username': 'meena_p',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
            },
        )
        self.assertRedirects(resp, reverse('portal_parent'))
        link = GuardianStudent.objects.get(parent__user__username='meena_p', student=self.student1)
        self.assertFalse(link.verified)

    def test_activity_submission_and_faculty_verification_workflow(self):
        cat = ActivityCategory.objects.get(name='Hackathons')
        py_skill = Skill.objects.get(name='Python')

        # Student submits activity + evidence
        self.client.force_login(self.student_user)
        cert_file = SimpleUploadedFile('winner.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        resp = self.client.post(
            reverse('activities:submit'),
            {
                'title': 'Smart India Hackathon Finalist',
                'category': cat.id,
                'date': '2026-10-15',
                'organizer': 'MoE Innovation Cell',
                'level': 'National',
                'description': 'Built an explainable AI API backend.',
                'skills_gained': [py_skill.id],
                'evidence_file': cert_file,
                'evidence_caption': 'Finalist Certificate',
            },
        )
        activity = StudentActivity.objects.get(student=self.student1)
        self.assertRedirects(resp, reverse('activities:detail', args=[activity.id]))
        self.assertEqual(activity.status, StudentActivity.STATUS_PENDING)
        self.assertEqual(activity.evidences.count(), 1)

        # Faculty approves activity -> promotes skill + creates verified Achievement + sends notification
        self.client.force_login(self.faculty_user)
        resp = self.client.post(
            reverse('activities:detail', args=[activity.id]),
            {'decision': ActivityVerification.DECISION_APPROVED, 'feedback': 'Verified certificate and demo.'},
        )
        self.assertRedirects(resp, reverse('activities:detail', args=[activity.id]))
        activity.refresh_from_db()
        self.assertEqual(activity.status, StudentActivity.STATUS_APPROVED)
        self.assertTrue(Achievement.objects.filter(linked_activity=activity, is_verified=True).exists())
        ss = StudentSkill.objects.get(student=self.student1, skill=py_skill)
        self.assertTrue(ss.verified)
        self.assertEqual(ss.source_type, StudentSkill.SOURCE_EVIDENCE)
        self.assertTrue(Notification.objects.filter(recipient=self.student_user, notification_type=Notification.TYPE_ACTIVITY).exists())
        self.assertTrue(AuditLog.objects.filter(action='VERIFY_ACTIVITY_APPROVED').exists())

    def test_skill_verification_distinction_and_ai_career_recommendation_and_roadmap(self):
        sql_skill = Skill.objects.get(name='SQL & Database Management')
        django_skill = Skill.objects.get(name='Django & REST APIs')
        ml_skill = Skill.objects.get(name='Machine Learning')

        # Faculty assesses SQL (Faculty-Assessed)
        self.client.force_login(self.faculty_user)
        self.client.post(
            reverse('skills:hub'),
            {
                'action': 'assess_skill',
                'student': self.student1.id,
                'skill': sql_skill.id,
                'score': '88',
                'remarks': 'Strong relational design',
            },
        )
        self.assertTrue(SkillAssessment.objects.filter(student=self.student1, skill=sql_skill).exists())
        sql_ss = StudentSkill.objects.get(student=self.student1, skill=sql_skill)
        self.assertEqual(sql_ss.source_type, StudentSkill.SOURCE_FACULTY)
        self.assertTrue(sql_ss.verified)

        # Student self-declares Machine Learning (Self-Declared, unverified)
        self.client.force_login(self.student_user)
        self.client.post(
            reverse('skills:hub'),
            {
                'action': 'declare_skill',
                'skill': ml_skill.id,
                'proficiency_level': StudentSkill.PROFICIENCY_BEGINNER,
                'evidence_note': 'Reading articles',
            },
        )
        ml_ss = StudentSkill.objects.get(student=self.student1, skill=ml_skill)
        self.assertFalse(ml_ss.verified)
        self.assertEqual(ml_ss.source_type, StudentSkill.SOURCE_SELF)

        # Add StudentInterest in Backend Engineering & Python verified project
        StudentInterest.objects.create(student=self.student1, interest_category='Backend Engineering', preference=5)
        proj = Project.objects.create(
            student=self.student1,
            title='REST API Student Tracker',
            description='Built with Python and Django',
            technologies='Python, Django, MySQL',
            is_verified=True,
        )
        proj.skills.add(Skill.objects.get(name='Python'), django_skill)

        # Generate AI Career & Course Recommendations
        resp = self.client.post(reverse('career_guidance:generate', args=[self.student1.id]))
        self.assertRedirects(resp, reverse('career_guidance:student_studio', args=[self.student1.id]))

        rec = Recommendation.objects.filter(student=self.student1).first()
        self.assertIsNotNone(rec)
        career_items = list(rec.items.filter(item_type=RecommendationItem.TYPE_CAREER).order_by('rank'))
        course_items = list(rec.items.filter(item_type=RecommendationItem.TYPE_COURSE).order_by('rank'))
        self.assertGreaterEqual(len(career_items), 3)
        self.assertGreaterEqual(len(course_items), 3)
        self.assertEqual(career_items[0].career.name, 'Backend Developer')
        self.assertTrue(career_items[0].explanation)
        self.assertTrue(any(m['verified'] for m in career_items[0].matched_skills))

        # Build Personalised Learning Roadmap from Career Recommendation
        backend_career = Career.objects.get(name='Backend Developer')
        resp = self.client.post(reverse('career_guidance:adopt_roadmap', args=[self.student1.id, backend_career.id]))
        self.assertRedirects(resp, reverse('learning:student_roadmap', args=[self.student1.id]))
        roadmap = LearningRoadmap.objects.filter(student=self.student1, target_career=backend_career, is_active=True).first()
        self.assertIsNotNone(roadmap)
        self.assertGreater(roadmap.goals.count(), 0)
        goal = roadmap.goals.first()
        self.client.post(reverse('learning:update_goal_status', args=[goal.id]), {'status': RoadmapGoal.STATUS_COMPLETED})
        goal.refresh_from_db()
        self.assertEqual(goal.status, RoadmapGoal.STATUS_COMPLETED)

    def test_parent_guardian_isolation_and_multi_ward_support(self):
        # Unverified link cannot access student1
        GuardianStudent.objects.create(parent=self.parent_profile, student=self.student1, relationship='Father', verified=False)
        self.client.force_login(self.parent_user)
        resp = self.client.get(reverse('student_detail', args=[self.student1.id]))
        self.assertEqual(resp.status_code, 404)

        # Faculty verifies link for both student1 and student2 (multi-ward)
        link2 = GuardianStudent.objects.create(parent=self.parent_profile, student=self.student2, relationship='Father', verified=False)
        link1 = GuardianStudent.objects.get(parent=self.parent_profile, student=self.student1)
        self.client.force_login(self.faculty_user)
        self.client.post(reverse('parents:verify_guardian', args=[link1.id]), {'decision': 'approve'})
        self.client.post(reverse('parents:verify_guardian', args=[link2.id]), {'decision': 'approve'})

        self.client.force_login(self.parent_user)
        resp = self.client.get(reverse('portal_parent'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Asha Kumar')
        self.assertContains(resp, 'Bala Nair')

    def test_placement_lifecycle_and_expired_opportunity_guard(self):
        company = Company.objects.create(name='Acme Cloud Labs', industry='Cloud')
        active_intern = Internship.objects.create(
            company=company,
            role='Backend Intern',
            duration='6 Months',
            deadline=date.today() + timedelta(days=15),
            created_by=self.placement_user,
        )
        expired_intern = Internship.objects.create(
            company=company,
            role='Expired Intern',
            duration='3 Months',
            deadline=date.today() - timedelta(days=2),
            created_by=self.placement_user,
        )

        self.client.force_login(self.student_user)
        # Cannot apply to expired internship
        self.client.post(
            reverse('placements:apply'),
            {'kind': 'internship', 'opportunity_id': expired_intern.id, 'action': 'apply'},
        )
        self.assertFalse(Application.objects.filter(student=self.student1, internship=expired_intern).exists())

        # Apply to active internship
        self.client.post(
            reverse('placements:apply'),
            {'kind': 'internship', 'opportunity_id': active_intern.id, 'action': 'apply'},
        )
        app = Application.objects.get(student=self.student1, internship=active_intern)
        self.assertEqual(app.status, Application.STATUS_APPLIED)

        # Placement Officer shortlists, schedules interview, and issues offer
        self.client.force_login(self.placement_user)
        self.client.post(
            reverse('placements:manage_application', args=[app.id]),
            {'action': 'update_status', 'status': Application.STATUS_SHORTLISTED},
        )
        self.client.post(
            reverse('placements:manage_application', args=[app.id]),
            {
                'action': 'schedule_interview',
                'round': 'Technical Round 1',
                'date': (timezone.now() + timedelta(days=2)).strftime('%Y-%m-%dT%H:%M'),
                'mode': 'Online',
                'result': 'Scheduled',
            },
        )
        self.client.post(
            reverse('placements:manage_application', args=[app.id]),
            {
                'action': 'issue_offer',
                'offer_type': 'Internship',
                'role_title': 'Backend Intern',
                'package_details': '25,000/month',
                'offer_date': date.today().strftime('%Y-%m-%d'),
                'status': 'Issued',
            },
        )
        app.refresh_from_db()
        self.assertEqual(app.status, Application.STATUS_SELECTED)

    def test_student_cannot_access_admin_audit_or_faculty_marks_entry(self):
        self.client.force_login(self.student_user)
        resp_audit = self.client.get(reverse('audit:log_list'))
        self.assertRedirects(resp_audit, reverse('portal_student'))
        resp_marks = self.client.get(reverse('add_marks'))
        self.assertRedirects(resp_marks, reverse('portal_student'))


class SeedDemoCommandTests(TestCase):
    def test_seed_demo_is_idempotent_and_all_portals_render(self):
        from io import StringIO
        from django.core.management import call_command
        from accounts.models import AcademicAlert
        from attendance.models import AttendanceRecord
        from placements.models import Interview, JobOpportunity, Offer
        from predictions.models import PerformancePrediction

        out1 = StringIO()
        call_command('seed_demo', stdout=out1)
        counts_first = (
            Student.objects.count(),
            Subject.objects.count(),
            Marks.objects.count(),
            AttendanceRecord.objects.count(),
            PerformancePrediction.objects.count(),
            StudentActivity.objects.count(),
            Project.objects.count(),
            Recommendation.objects.count(),
            LearningRoadmap.objects.count(),
            Company.objects.count(),
            JobOpportunity.objects.count(),
            Application.objects.count(),
        )

        # Running a second time must not duplicate records or fail
        out2 = StringIO()
        call_command('seed_demo', stdout=out2)
        counts_second = (
            Student.objects.count(),
            Subject.objects.count(),
            Marks.objects.count(),
            AttendanceRecord.objects.count(),
            PerformancePrediction.objects.count(),
            StudentActivity.objects.count(),
            Project.objects.count(),
            Recommendation.objects.count(),
            LearningRoadmap.objects.count(),
            Company.objects.count(),
            JobOpportunity.objects.count(),
            Application.objects.count(),
        )
        self.assertEqual(counts_first, counts_second)
        self.assertGreaterEqual(Student.objects.count(), 5)
        self.assertGreaterEqual(PerformancePrediction.objects.count(), 1)
        self.assertGreaterEqual(AcademicAlert.objects.count(), 1)
        self.assertGreaterEqual(Interview.objects.count(), 1)
        self.assertGreaterEqual(Offer.objects.count(), 1)

        # Verify every portal renders 200 OK with populated data
        portal_checks = [
            ('admin_demo', [reverse('home'), reverse('faculty:portal'), reverse('audit:log_list')]),
            ('faculty_demo', [reverse('home'), reverse('faculty:portal'), reverse('activities:list')]),
            ('student_demo', [
                reverse('portal_student'),
                reverse('career_guidance:studio'),
                reverse('learning:roadmap_home'),
                reverse('skills:hub'),
                reverse('portfolio:home'),
                reverse('placements:board'),
                reverse('placements:my_applications'),
            ]),
            ('parent_demo', [reverse('portal_parent')]),
            ('tpo_demo', [reverse('placements:officer_portal'), reverse('placements:readiness')]),
        ]
        for username, urls in portal_checks:
            self.assertTrue(self.client.login(username=username, password='Demo@1234'))
            for url in urls:
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200, f'{username} failed on {url}')
