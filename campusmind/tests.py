from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from academics.models import Subject
from accounts.permissions import (
    GROUP_FACULTY,
    GROUP_PARENT,
    GROUP_PLACEMENT,
    GROUP_STUDENT,
    assign_user_role,
    ensure_role_groups,
)
from attendance.models import AttendanceRecord
from career_guidance.seed_catalog import ensure_curated_catalog
from marks.models import Marks
from parents.models import GuardianStudent, ParentProfile
from placements.models import Company, JobOpportunity, OpportunitySkill
from predictions.ml_model import generate_prediction
from skills.models import Skill, StudentSkill
from students.models import Student

from .models import AIConversation, AIMessage, KnowledgeDocument, MockInterviewSession
from .rag_engine import classify_intent, retrieve_rag_context


class CampusMindAITests(TestCase):
    def setUp(self):
        ensure_role_groups()
        ensure_curated_catalog()

        self.faculty_user = User.objects.create_user('fac_cm', 'fac_cm@example.com', 'Pass12345!')
        assign_user_role(self.faculty_user, GROUP_FACULTY)

        self.tpo_user = User.objects.create_user('tpo_cm', 'tpo_cm@example.com', 'Pass12345!')
        assign_user_role(self.tpo_user, GROUP_PLACEMENT)

        self.stu1_user = User.objects.create_user('stu1_cm', 'stu1_cm@example.com', 'Pass12345!')
        assign_user_role(self.stu1_user, GROUP_STUDENT)
        self.student1 = Student.objects.create(
            user=self.stu1_user,
            register_number='22CM001',
            name='Asha CM',
            email='stu1_cm@example.com',
            department='CSE',
            year=3,
            semester=5,
            section='A',
        )

        self.stu2_user = User.objects.create_user('stu2_cm', 'stu2_cm@example.com', 'Pass12345!')
        assign_user_role(self.stu2_user, GROUP_STUDENT)
        self.student2 = Student.objects.create(
            user=self.stu2_user,
            register_number='22CM002',
            name='Secret Student Two',
            email='stu2_cm@example.com',
            department='CSE',
            year=3,
            semester=5,
            section='A',
        )

        self.parent_user = User.objects.create_user('par_cm', 'par_cm@example.com', 'Pass12345!')
        assign_user_role(self.parent_user, GROUP_PARENT)
        self.parent_profile = ParentProfile.objects.create(user=self.parent_user, phone='9876500001')

        # Unverified link to student2, verified link to student1
        GuardianStudent.objects.create(parent=self.parent_profile, student=self.student1, relationship='Father', verified=True)
        GuardianStudent.objects.create(parent=self.parent_profile, student=self.student2, relationship='Guardian', verified=False)

        self.sub = Subject.objects.create(
            subject_code='CS901',
            subject_name='Database Systems',
            department='CSE',
            year=3,
            semester=5,
            credits=4,
            course_type='Theory',
        )
        # Training rows for predictions
        for idx, (m_int, m_sem) in enumerate([(35, 50), (28, 40), (18, 22)]):
            extra = Student.objects.create(
                register_number=f'22TR00{idx}',
                name=f'Train {idx}',
                email=f'tr{idx}@example.com',
                department='CSE',
                year=3,
                semester=5,
                section='A',
            )
            Marks.objects.create(student=extra, subject=self.sub, internal_marks=Decimal(m_int), semester_marks=Decimal(m_sem))

        Marks.objects.create(student=self.student1, subject=self.sub, internal_marks=Decimal('36'), semester_marks=Decimal('52'))
        Marks.objects.create(student=self.student2, subject=self.sub, internal_marks=Decimal('15'), semester_marks=Decimal('20'))
        AttendanceRecord.objects.create(student=self.student1, subject=self.sub, date=date.today(), status='P')
        generate_prediction(self.student1, self.sub)

        sk_py = Skill.objects.get(name='Python')
        StudentSkill.objects.create(student=self.student1, skill=sk_py, proficiency_level='Advanced', source_type='Faculty-Assessed', verified=True)

        comp = Company.objects.create(name='Acme Tech', industry='Software')
        self.job = JobOpportunity.objects.create(
            company=comp,
            job_role='Backend Engineer',
            package='8 LPA',
            min_marks_pct=Decimal('65.00'),
            deadline=date.today() + timedelta(days=20),
            created_by=self.tpo_user,
        )
        OpportunitySkill.objects.create(job_opportunity=self.job, skill=sk_py, importance='Required')

    def test_trained_intent_classifier_and_rag_retrieval(self):
        intent_proj, _ = classify_intent('How does this project work and why is parent portal empty?', mode='academic')
        self.assertEqual(intent_proj, 'project_help')

        intent_pred, _ = classify_intent('Explain my AI performance prediction and risk level', mode='academic')
        self.assertEqual(intent_pred, 'prediction_explain')

        docs = retrieve_rag_context('Explain 1NF 2NF 3NF database normalization and B+ tree indexing', mode='academic')
        self.assertTrue(len(docs) > 0)
        self.assertTrue(KnowledgeDocument.objects.exists())

    def test_three_ai_modes_and_mock_interview_and_resume_match(self):
        self.client.force_login(self.stu1_user)

        # Open CampusMind UI
        resp = self.client.get(reverse('campusmind:home'))
        self.assertEqual(resp.status_code, 200)

        # 1. Academic mode + prediction explanation (AJAX)
        r1 = self.client.post(
            reverse('campusmind:send'),
            {'message': 'Explain my AI performance prediction and marks', 'mode': 'academic'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertTrue(d1['ok'])
        self.assertIn('Asha CM', d1['assistant_content'])
        self.assertIn('CS901', d1['assistant_content'])

        # 2. Career mode + roadmap generation
        r2 = self.client.post(
            reverse('campusmind:send'),
            {'message': 'Generate a personalized learning roadmap for Backend Developer', 'mode': 'career', 'conversation_id': d1['conversation_id']},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(r2.status_code, 200)
        self.assertIn('Roadmap', r2.json()['assistant_content'])

        # 3. Placement mode + mock interview start & evaluate
        self.client.post(reverse('campusmind:mock_start'), {'interview_type': 'Technical', 'target_role': 'Backend Developer'})
        session = MockInterviewSession.objects.filter(user=self.stu1_user).first()
        self.assertIsNotNone(session)
        sample_answer = (
            'Django uses Groups and permission decorators for role-based access, and avoids N+1 ORM queries '
            'by using select_related for ForeignKey joins and prefetch_related for ManyToMany relations.'
            if 'Django' in session.question_text
            else 'Normalization reduces redundancy across 1NF, 2NF, 3NF and B+ tree indexes speed up SQL queries while adding write overhead on inserts.'
        )
        self.client.post(
            reverse('campusmind:mock_evaluate', args=[session.id]),
            {'user_answer': sample_answer},
        )
        session.refresh_from_db()
        self.assertIsNotNone(session.score)
        self.assertGreater(float(session.score), 30.0)

        # 4. Resume vs Job analysis
        self.client.post(
            reverse('campusmind:resume_analyze'),
            {'opportunity_ref': f'job:{self.job.id}', 'resume_text': 'Experienced in Python, SQL, and Django REST APIs.'},
        )
        self.assertIn('campusmind_resume_result', self.client.session)

    def test_security_role_isolation_in_campusmind(self):
        # Student 1 tries to spoof Student 2's ID -> MUST stay locked to Student 1
        self.client.force_login(self.stu1_user)
        resp = self.client.post(
            reverse('campusmind:send'),
            {'message': 'Show my marks', 'mode': 'academic', 'student_id': str(self.student2.id)},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        data = resp.json()
        self.assertNotIn('Secret Student Two', data['assistant_content'])
        self.assertIn('Asha CM', data['assistant_content'])
        self.client.logout()

        # Parent tries to query unverified ward (student2) -> MUST be blocked
        self.client.force_login(self.parent_user)
        resp_p = self.client.post(
            reverse('campusmind:send'),
            {'message': 'Show marks', 'mode': 'academic', 'student_id': str(self.student2.id)},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertNotIn('Secret Student Two', resp_p.json()['assistant_content'])

    def test_universal_dashboard_and_friend_registration(self):
        # Every role can load / (Dashboard) with 200 OK
        for user in (self.stu1_user, self.parent_user, self.tpo_user, self.faculty_user):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse('home')).status_code, 200)
            self.client.logout()

        # Friend creates a Faculty account via self-registration and uses Dashboard + CampusMind AI
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'reg_role': 'staff',
                'role_type': 'Faculty',
                'full_name': 'Friend Mentor',
                'email': 'friend@example.com',
                'department': 'CSE',
                'designation': 'Assistant Professor',
                'username': 'friend_fac',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
            },
        )
        self.assertRedirects(resp, reverse('home'))
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('campusmind:home')).status_code, 200)

    def test_admin_create_parent_link_and_create_faculty_with_mentees(self):
        from accounts.permissions import GROUP_ADMIN
        from faculty.models import FacultyMember, StudentAssignment

        admin_user = User.objects.create_user('adm_new', 'adm_new@example.com', 'Pass12345!')
        assign_user_role(admin_user, GROUP_ADMIN)
        self.client.force_login(admin_user)

        # 1. Create new Parent & link directly to student2 as Verified
        resp_p = self.client.post(
            reverse('parents:guardian_requests'),
            {
                'action': 'create_parent_link',
                'full_name': 'Lakshmi Rao',
                'username': 'lakshmi_p',
                'email': 'lakshmi@example.com',
                'phone': '9888000111',
                'occupation': 'Doctor',
                'password': 'StrongPassword123!',
                'student': self.student2.id,
                'relationship': 'Mother',
                'verify_immediately': 'on',
            },
        )
        self.assertRedirects(resp_p, reverse('parents:guardian_requests'))
        link = GuardianStudent.objects.get(parent__user__username='lakshmi_p', student=self.student2)
        self.assertTrue(link.verified)

        # 2. Link existing parent (par_cm) to student2 and mark verified
        resp_e = self.client.post(
            reverse('parents:guardian_requests'),
            {
                'action': 'link_existing_parent',
                'parent': self.parent_profile.id,
                'student': self.student2.id,
                'relationship': 'Guardian',
                'verify_immediately': 'on',
            },
        )
        self.assertRedirects(resp_e, reverse('parents:guardian_requests'))
        self.assertTrue(GuardianStudent.objects.get(parent=self.parent_profile, student=self.student2).verified)

        # 3. Create new Faculty & assign multiple students as mentees
        resp_f = self.client.post(
            reverse('faculty:assignments'),
            {
                'action': 'create_faculty_mentees',
                'full_name': 'Dr. Anand Kumar',
                'username': 'dr_anand',
                'email': 'anand@example.com',
                'employee_id': 'FAC-901',
                'department': 'CSE',
                'designation': 'Professor',
                'phone': '9777000111',
                'password': 'StrongPassword123!',
                'assigned_subjects': [self.sub.id],
                'mentees': [self.student1.id, self.student2.id],
                'academic_year': '2026-2027',
                'notes': 'Batch A mentor',
            },
        )
        self.assertRedirects(resp_f, reverse('faculty:assignments'))
        fm = FacultyMember.objects.get(user__username='dr_anand')
        self.assertEqual(StudentAssignment.objects.filter(faculty=fm, is_active=True).count(), 2)
        self.assertEqual(fm.assigned_subjects.count(), 1)
