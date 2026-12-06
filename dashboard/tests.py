from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from academics.models import Subject
from accounts.models import AcademicAlert, FacultyProfile
from accounts.services import sync_academic_alerts
from attendance.models import AttendanceRecord
from marks.models import Assessment, Marks
from predictions.ml_model import generate_prediction, get_model_diagnostics
from predictions.models import PerformancePrediction
from students.models import Student


class FullSystemWorkflowTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username='admin_test',
            email='admin@example.com',
            password='StrongPassword123!',
            first_name='Admin',
            last_name='User',
        )
        FacultyProfile.objects.create(
            user=self.admin_user,
            role=FacultyProfile.ROLE_ADMIN,
            department='CSE',
        )

        self.faculty_user = User.objects.create_user(
            username='faculty_cse',
            email='fac@example.com',
            password='StrongPassword123!',
            first_name='Faculty',
            last_name='CSE',
        )
        FacultyProfile.objects.create(
            user=self.faculty_user,
            role=FacultyProfile.ROLE_FACULTY,
            department='CSE',
        )

        # Create 6 students (5 CSE, 1 ECE)
        self.students = []
        for idx in range(1, 6):
            self.students.append(
                Student.objects.create(
                    register_number=f'REG20260{idx}',
                    name=f'Student {idx}',
                    email=f's{idx}@example.com',
                    department='CSE',
                    year=3,
                    semester=5,
                    section='A',
                )
            )
        self.ece_student = Student.objects.create(
            register_number='ECE202601',
            name='ECE Student',
            email='ece1@example.com',
            department='ECE',
            year=3,
            semester=5,
            section='A',
        )

        self.sub1 = Subject.objects.create(
            subject_code='CS501',
            subject_name='Machine Learning',
            department='CSE',
            year=3,
            semester=5,
            credits=4,
            course_type='Theory',
        )
        self.sub2 = Subject.objects.create(
            subject_code='CS502',
            subject_name='Database Systems',
            department='CSE',
            year=3,
            semester=5,
            credits=3,
            course_type='Theory_Lab',
        )

        # Completed historical marks for ML training
        scores = [
            (self.students[0], self.sub1, 36, 52),
            (self.students[1], self.sub1, 30, 44),
            (self.students[2], self.sub1, 22, 30),
            (self.students[3], self.sub1, 14, 18),
            (self.students[0], self.sub2, 44, 42),
            (self.students[1], self.sub2, 35, 36),
        ]
        for stu, sub, internal, sem in scores:
            Marks.objects.create(
                student=stu,
                subject=sub,
                internal_marks=Decimal(str(internal)),
                semester_marks=Decimal(str(sem)),
            )

        # Assessments for students[4] (no Marks row yet!)
        Assessment.objects.create(
            student=self.students[4],
            subject=self.sub1,
            assessment_type='IAT1',
            assessment_name='IAT 1',
            marks_obtained=Decimal('32'),
            maximum_marks=Decimal('40'),
            assessment_date=date.today() - timedelta(days=10),
        )
        Assessment.objects.create(
            student=self.students[4],
            subject=self.sub1,
            assessment_type='IAT2',
            assessment_name='IAT 2',
            marks_obtained=Decimal('35'),
            maximum_marks=Decimal('40'),
            assessment_date=date.today() - timedelta(days=2),
        )

        # Attendance records: students[3] gets < 75% (2P, 4A -> 33.3%)
        today = date.today()
        for d_off in range(6):
            status = AttendanceRecord.PRESENT if d_off < 2 else AttendanceRecord.ABSENT
            AttendanceRecord.objects.create(
                student=self.students[3],
                subject=self.sub1,
                date=today - timedelta(days=d_off),
                status=status,
            )
            AttendanceRecord.objects.create(
                student=self.students[0],
                subject=self.sub1,
                date=today - timedelta(days=d_off),
                status=AttendanceRecord.PRESENT,
            )

    def test_auth_and_role_permissions(self):
        client = Client()
        # Unauthenticated redirects to login
        res = client.get(reverse('home'))
        self.assertEqual(res.status_code, 302)
        self.assertIn('/accounts/login/', res.url)

        # Faculty logs in -> sees CSE students, blocked from Admin faculty management
        client.login(username='faculty_cse', password='StrongPassword123!')
        res_dash = client.get(reverse('home'))
        self.assertEqual(res_dash.status_code, 200)
        res_students = client.get(reverse('student_list'))
        self.assertContains(res_students, 'Student 1')
        self.assertNotContains(res_students, 'ECE Student')

        res_fac_admin = client.get(reverse('accounts:faculty_list'))
        self.assertEqual(res_fac_admin.status_code, 302)

        # Admin logs in -> can access faculty management and sees all students
        client.logout()
        client.login(username='admin_test', password='StrongPassword123!')
        res_fac_ok = client.get(reverse('accounts:faculty_list'))
        self.assertEqual(res_fac_ok.status_code, 200)

    def test_smart_attendance_bulk_and_shortage_alerts(self):
        client = Client()
        client.login(username='faculty_cse', password='StrongPassword123!')

        # Attendance home renders calendar and 75% shortage
        res = client.get(reverse('attendance_home'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Monthly Attendance Calendar')
        self.assertContains(res, 'Student 4')

        # Bulk attendance submission
        target_date = (date.today() - timedelta(days=20)).strftime('%Y-%m-%d')
        post_data = {
            'action': 'save_bulk',
            'date': target_date,
            'subject': str(self.sub1.id),
        }
        for s in self.students:
            post_data[f'status_{s.id}'] = 'OD' if s == self.students[0] else 'P'
        res_bulk = client.post(reverse('attendance_bulk'), post_data)
        self.assertEqual(res_bulk.status_code, 302)
        self.assertTrue(
            AttendanceRecord.objects.filter(student=self.students[0], status='OD', date=target_date).exists()
        )

        # Alerts synced
        sync_academic_alerts()
        self.assertTrue(
            AcademicAlert.objects.filter(
                student=self.students[3],
                alert_type=AcademicAlert.TYPE_LOW_ATTENDANCE,
                is_resolved=False,
            ).exists()
        )

    def test_leakage_free_ai_prediction_and_diagnostics(self):
        diagnostics = get_model_diagnostics()
        self.assertTrue(diagnostics['ready'])
        self.assertIsNotNone(diagnostics['mae'])
        self.assertIsNotNone(diagnostics['rmse'])
        self.assertEqual(diagnostics['samples'], 6)

        # Predict for student[4] who does NOT have a Marks row yet (derived from assessments!)
        pred = generate_prediction(self.students[4], self.sub1)
        self.assertIsInstance(pred, PerformancePrediction)
        self.assertGreater(float(pred.predicted_marks), 0)
        self.assertTrue(bool(pred.feature_contributions))
        self.assertTrue(bool(pred.recommendations))
        self.assertIsNotNone(pred.model_mae)
        self.assertIsNotNone(pred.model_rmse)

        # Predict for at-risk student[3]
        pred_risk = generate_prediction(self.students[3], self.sub1)
        self.assertEqual(pred_risk.risk_level, 'High')

        # Prediction UI & XAI detail view
        client = Client()
        client.login(username='admin_test', password='StrongPassword123!')
        self.assertEqual(client.get(reverse('predictions:prediction_home')).status_code, 200)
        self.assertEqual(
            client.get(reverse('predictions:prediction_detail', args=[pred.id])).status_code,
            200,
        )
        # Batch scan endpoint
        res_batch = client.post(reverse('predictions:batch_predict'))
        self.assertEqual(res_batch.status_code, 302)

    def test_student_profile_and_all_reports(self):
        generate_prediction(self.students[0], self.sub1)
        client = Client()
        client.login(username='admin_test', password='StrongPassword123!')

        # Individual Student Profile
        res_profile = client.get(reverse('student_detail', args=[self.students[0].id]))
        self.assertEqual(res_profile.status_code, 200)
        self.assertContains(res_profile, 'CS501')

        # Reports Center + Downloads
        self.assertEqual(client.get(reverse('reports_home')).status_code, 200)

        res_csv = client.get(reverse('export_students_csv'))
        self.assertEqual(res_csv.status_code, 200)
        self.assertIn('text/csv', res_csv['Content-Type'])

        res_att_csv = client.get(reverse('export_attendance_csv'))
        self.assertEqual(res_att_csv.status_code, 200)

        res_pred_csv = client.get(reverse('export_predictions_csv'))
        self.assertEqual(res_pred_csv.status_code, 200)

        res_xlsx = client.get(reverse('export_students_xlsx'))
        self.assertEqual(res_xlsx.status_code, 200)
        self.assertIn('spreadsheetml', res_xlsx['Content-Type'])

        res_pdf = client.get(reverse('export_students_pdf'))
        self.assertEqual(res_pdf.status_code, 200)
        self.assertEqual(res_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(res_pdf.content.startswith(b'%PDF'))

        res_dept_pdf = client.get(reverse('export_department_pdf'))
        self.assertEqual(res_dept_pdf.status_code, 200)
        self.assertTrue(res_dept_pdf.content.startswith(b'%PDF'))

        res_stu_pdf = client.get(reverse('export_student_pdf', args=[self.students[0].id]))
        self.assertEqual(res_stu_pdf.status_code, 200)
        self.assertTrue(res_stu_pdf.content.startswith(b'%PDF'))

    def test_all_primary_routes_render_200(self):
        client = Client()
        client.login(username='admin_test', password='StrongPassword123!')
        urls = [
            reverse('home'),
            reverse('student_list'),
            reverse('add_student'),
            reverse('subject_list'),
            reverse('add_subject'),
            reverse('marks_list'),
            reverse('add_marks'),
            reverse('assessment_list'),
            reverse('add_assessment'),
            reverse('pattern_list'),
            reverse('add_pattern'),
            reverse('component_list'),
            reverse('add_component'),
            reverse('component_marks_list'),
            reverse('add_component_marks'),
            reverse('attendance_home'),
            reverse('attendance_add'),
            reverse('attendance_bulk'),
            reverse('predictions:prediction_home'),
            reverse('reports_home'),
            reverse('accounts:faculty_list'),
            reverse('accounts:faculty_create'),
            reverse('accounts:alerts_center'),
            reverse('accounts:my_profile'),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = client.get(url)
                self.assertEqual(response.status_code, 200, f'Failed on {url}')

    def test_faculty_management_and_crud_posts(self):
        client = Client()
        client.login(username='admin_test', password='StrongPassword123!')

        # Create faculty via UI
        res_create = client.post(
            reverse('accounts:faculty_create'),
            {
                'username': 'new_faculty',
                'first_name': 'Priya',
                'last_name': 'Kumar',
                'email': 'priya@example.com',
                'password': 'SafePassword123!',
                'role': FacultyProfile.ROLE_FACULTY,
                'employee_id': 'FAC109',
                'department': 'CSE',
                'designation': 'Associate Professor',
                'phone': '9876543210',
            },
        )
        self.assertEqual(res_create.status_code, 302)
        self.assertTrue(User.objects.filter(username='new_faculty').exists())

        # Create student via UI
        res_stu = client.post(
            reverse('add_student'),
            {
                'register_number': 'REG202699',
                'name': 'Arjun V',
                'email': 'arjun@example.com',
                'department': 'CSE',
                'year': 3,
                'semester': 5,
                'section': 'A',
            },
        )
        self.assertEqual(res_stu.status_code, 302)
        self.assertTrue(Student.objects.filter(register_number='REG202699').exists())

        # Setup-admin route must redirect when users already exist
        client.logout()
        res_setup = client.get(reverse('accounts:setup_initial_admin'))
        self.assertEqual(res_setup.status_code, 302)
