import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.shortcuts import redirect, render

from accounts.models import AcademicAlert
from accounts.permissions import (
    get_accessible_alerts,
    get_accessible_students,
    get_accessible_subjects,
    get_parent_for_user,
    get_primary_portal_url,
    get_student_for_user,
    is_admin_user,
    is_faculty_user,
    is_parent_user,
    is_placement_officer,
    is_student_user,
    student_required,
)
from activities.models import StudentActivity
from attendance.models import AttendanceRecord
from career_guidance.models import Recommendation, RecommendationItem
from learning.models import LearningRoadmap
from marks.models import Marks
from placements.models import Application, Internship, JobOpportunity
from portfolio.models import Achievement, Certificate, Project
from predictions.models import PerformancePrediction
from skills.models import StudentSkill


def _render_universal_dashboard(request):
    user = request.user
    if is_placement_officer(user):
        companies_count = Application.objects.values('internship__company', 'job_opportunity__company').distinct().count()
        active_interns = Internship.objects.filter(is_active=True).count()
        active_jobs = JobOpportunity.objects.filter(is_active=True).count()
        apps_qs = Application.objects.exclude(status__in=[Application.STATUS_SAVED, Application.STATUS_WITHDRAWN])
        statuses = ['Applied', 'Shortlisted', 'Interview', 'Selected']
        counts = [apps_qs.filter(status=s).count() for s in statuses]
        return render(
            request,
            'dashboard/universal_home.html',
            {
                'hero_title': 'Placement & Career Readiness Command',
                'hero_subtitle': 'Track active corporate drives, candidate pipelines, and launch CampusMind AI Placement Coach.',
                'primary_action_url': '/placements/officer/',
                'primary_action_label': 'Open Placement Office',
                'kpis': [
                    {'label': 'Active Drives', 'value': active_interns + active_jobs, 'sub': f'{active_interns} internships · {active_jobs} jobs', 'icon': '💼'},
                    {'label': 'Total Applications', 'value': apps_qs.count(), 'sub': 'Across active opportunities', 'icon': '☑', 'tone': 'emerald'},
                    {'label': 'Shortlisted / Interview', 'value': counts[1] + counts[2], 'sub': 'Candidates in pipeline', 'icon': '◷', 'tone': 'amber'},
                    {'label': 'Selected Offers', 'value': counts[3], 'sub': f'{companies_count} active hiring tracks', 'icon': '★', 'tone': 'emerald'},
                ],
                'chart_title': 'Placement Application Pipeline',
                'has_chart': sum(counts) > 0,
                'chart_labels': json.dumps(statuses),
                'chart_values': json.dumps(counts),
                'chart_dataset_label': 'Applications',
                'empty_chart_msg': 'No placement applications submitted yet.',
            },
        )

    if is_parent_user(user) and not is_student_user(user):
        pp = get_parent_for_user(user)
        wards = get_accessible_students(user)
        ward = wards.first()
        marks_qs = list(Marks.objects.filter(student=ward).select_related('subject')) if ward else []
        avg_m = round(sum(float(m.total_marks) for m in marks_qs) / len(marks_qs), 1) if marks_qs else None
        att_qs = AttendanceRecord.objects.filter(student=ward) if ward else AttendanceRecord.objects.none()
        held = att_qs.count()
        att_pct = round(att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count() * 100.0 / held, 1) if held else None
        alerts_cnt = get_accessible_alerts(user).filter(is_resolved=False).count()
        return render(
            request,
            'dashboard/universal_home.html',
            {
                'hero_title': f"Parent Dashboard ({wards.count()} Verified Ward{'s' if wards.count() != 1 else ''})",
                'hero_subtitle': (
                    f"Showing permitted academic & verified portfolio insights for {ward.name} ({ward.register_number})."
                    if ward
                    else 'Link your ward by Register Number inside Parent Portal; Faculty/Admin verification unlocks academic details.'
                ),
                'primary_action_url': '/portal/parent/',
                'primary_action_label': 'Open Parent Portal',
                'kpis': [
                    {'label': 'Verified Wards', 'value': wards.count(), 'sub': 'Approved guardian links', 'icon': '🛡'},
                    {'label': 'Ward Marks Avg', 'value': f'{avg_m}%' if avg_m is not None else '—', 'sub': ward.name if ward else 'No verified ward yet', 'icon': '◈', 'tone': 'emerald'},
                    {'label': 'Ward Attendance', 'value': f'{att_pct}%' if att_pct is not None else '—', 'sub': f'{held} sessions recorded', 'icon': '◷', 'tone': 'amber'},
                    {'label': 'Active Alerts', 'value': alerts_cnt, 'sub': 'Unresolved ward alerts', 'icon': '!', 'tone': 'rose'},
                ],
                'chart_title': f"{ward.name}'s Subject Performance" if ward else 'Subject Performance',
                'has_chart': bool(marks_qs),
                'chart_labels': json.dumps([m.subject.subject_code for m in marks_qs]),
                'chart_values': json.dumps([round(float(m.total_marks), 1) for m in marks_qs]),
                'chart_dataset_label': 'Total Marks',
                'empty_chart_msg': 'Verified ward marks will appear here once linked and approved.',
            },
        )

    student = get_student_for_user(user)
    if student:
        marks_qs = list(Marks.objects.filter(student=student).select_related('subject').order_by('subject__subject_code'))
        avg_m = round(sum(float(m.total_marks) for m in marks_qs) / len(marks_qs), 1) if marks_qs else None
        att_qs = AttendanceRecord.objects.filter(student=student)
        held = att_qs.count()
        att_pct = round(att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count() * 100.0 / held, 1) if held else None
        verified_sk = StudentSkill.objects.filter(student=student, verified=True).count()
        apps_cnt = Application.objects.filter(student=student).exclude(status__in=[Application.STATUS_SAVED, Application.STATUS_WITHDRAWN]).count()
        return render(
            request,
            'dashboard/universal_home.html',
            {
                'hero_title': f'{student.name} · {student.register_number}',
                'hero_subtitle': f'{student.department} · Year {student.year} · Semester {student.semester} — Your unified academic, skill & AI dashboard.',
                'primary_action_url': '/portal/student/',
                'primary_action_label': 'Open Full Student Portal',
                'kpis': [
                    {'label': 'Academic Average', 'value': f'{avg_m}%' if avg_m is not None else '—', 'sub': f'{len(marks_qs)} subject(s)', 'icon': '◈', 'tone': 'emerald'},
                    {'label': 'Attendance Rate', 'value': f'{att_pct}%' if att_pct is not None else '—', 'sub': f'{held} session(s)', 'icon': '◷', 'tone': 'amber'},
                    {'label': 'Verified Skills', 'value': verified_sk, 'sub': 'Evidence & Faculty verified', 'icon': '❖'},
                    {'label': 'Active Applications', 'value': apps_cnt, 'sub': 'Internships & jobs', 'icon': '💼', 'tone': 'emerald'},
                ],
                'chart_title': 'My Subject-wise Marks',
                'has_chart': bool(marks_qs),
                'chart_labels': json.dumps([m.subject.subject_code for m in marks_qs]),
                'chart_values': json.dumps([round(float(m.total_marks), 1) for m in marks_qs]),
                'chart_dataset_label': 'Total Marks',
                'empty_chart_msg': 'Your subject marks chart will appear here once marks are recorded.',
            },
        )

    return render(
        request,
        'dashboard/universal_home.html',
        {
            'hero_title': 'Welcome to GradZora & CampusMind AI',
            'hero_subtitle': 'Explore career paths, learning roadmaps, placement opportunities, and ask CampusMind AI anything about the platform.',
            'primary_action_url': '/placements/',
            'primary_action_label': 'Explore Opportunities',
            'kpis': [
                {'label': 'Active Drives', 'value': Internship.objects.filter(is_active=True).count() + JobOpportunity.objects.filter(is_active=True).count(), 'sub': 'Open internships & jobs', 'icon': '💼'},
                {'label': 'CampusMind Modes', 'value': 3, 'sub': 'Academic · Career · Placement', 'icon': '✨'},
            ],
            'chart_title': 'Platform Overview',
            'has_chart': False,
            'chart_labels': '[]',
            'chart_values': '[]',
            'chart_dataset_label': '',
            'empty_chart_msg': 'Use CampusMind AI or complete your profile to unlock personalized charts.',
        },
    )


@login_required
def home(request):
    if not (is_admin_user(request.user) or is_faculty_user(request.user)):
        return _render_universal_dashboard(request)

    students_qs = get_accessible_students(request.user)
    subjects_qs = get_accessible_subjects(request.user)
    marks_qs = Marks.objects.filter(student__in=students_qs, subject__in=subjects_qs)
    attendance_qs = AttendanceRecord.objects.filter(student__in=students_qs)
    predictions_qs = PerformancePrediction.objects.filter(student__in=students_qs, subject__in=subjects_qs)

    total_students = students_qs.count()
    total_subjects = subjects_qs.count()
    total_marks_records = marks_qs.count()
    average_marks = marks_qs.aggregate(value=Avg('total_marks'))['value'] or 0

    subject_stats = list(
        subjects_qs.filter(marks__student__in=students_qs)
        .annotate(average=Avg('marks__total_marks'), marks_count=Count('marks'))
        .filter(marks_count__gt=0)
        .order_by('-average')[:8]
    )

    top_students = (
        students_qs.annotate(average=Avg('marks__total_marks'), marks_count=Count('marks'))
        .filter(marks_count__gt=0)
        .order_by('-average')[:6]
    )

    latest_predictions = predictions_qs.select_related('student', 'subject')[:6]

    attendance_count = attendance_qs.count()
    present_count = attendance_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
    attendance_rate = round(present_count * 100 / attendance_count, 1) if attendance_count else 0

    at_risk_count = predictions_qs.filter(risk_level__iexact='High').values('student_id').distinct().count()

    # Low attendance (< 75%)
    low_attendance = []
    for student in students_qs:
        qs = attendance_qs.filter(student=student)
        held = qs.count()
        if held:
            pct = round(qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count() * 100 / held, 1)
            if pct < 75:
                low_attendance.append({'student': student, 'percentage': pct, 'held': held})
    low_attendance.sort(key=lambda x: x['percentage'])

    # Department comparison analytics
    dept_names = list(students_qs.values_list('department', flat=True).distinct().order_by('department'))
    dept_avg_marks = []
    dept_att_rates = []
    for dept in dept_names:
        d_students = students_qs.filter(department=dept)
        d_avg = Marks.objects.filter(student__in=d_students).aggregate(v=Avg('total_marks'))['v'] or 0
        d_att_qs = AttendanceRecord.objects.filter(student__in=d_students)
        d_held = d_att_qs.count()
        d_att = (
            round(d_att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count() * 100.0 / d_held, 1)
            if d_held
            else 0
        )
        dept_avg_marks.append(round(float(d_avg), 1))
        dept_att_rates.append(d_att)

    # Risk breakdown for doughnut chart (latest prediction per student+subject)
    seen_pairs = set()
    risk_dist = {'Low': 0, 'Medium': 0, 'High': 0}
    for pred in predictions_qs.order_by('-prediction_date'):
        pair = (pred.student_id, pred.subject_id)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        if pred.risk_level in risk_dist:
            risk_dist[pred.risk_level] += 1

    pending_activities = StudentActivity.objects.filter(
        student__in=students_qs, status=StudentActivity.STATUS_PENDING
    ).select_related('student', 'category')[:5]

    return render(
        request,
        'dashboard/home.html',
        {
            'total_students': total_students,
            'total_subjects': total_subjects,
            'total_marks_records': total_marks_records,
            'average_marks': average_marks,
            'top_students': top_students,
            'subject_labels': json.dumps([s.subject_code for s in subject_stats]),
            'subject_averages': json.dumps([round(float(s.average or 0), 1) for s in subject_stats]),
            'has_subject_data': bool(subject_stats),
            'dept_labels': json.dumps(dept_names),
            'dept_avg_marks': json.dumps(dept_avg_marks),
            'dept_att_rates': json.dumps(dept_att_rates),
            'has_dept_data': bool(dept_names),
            'risk_dist_json': json.dumps([risk_dist['Low'], risk_dist['Medium'], risk_dist['High']]),
            'has_risk_data': sum(risk_dist.values()) > 0,
            'attendance_count': attendance_count,
            'attendance_rate': attendance_rate,
            'at_risk_count': at_risk_count,
            'low_attendance': low_attendance[:6],
            'low_attendance_total': len(low_attendance),
            'latest_predictions': latest_predictions,
            'pending_activities': pending_activities,
            'active_placements_count': Internship.objects.filter(is_active=True).count() + JobOpportunity.objects.filter(is_active=True).count(),
        },
    )


@student_required
def student_portal(request):
    student = get_student_for_user(request.user)
    if not student:
        if is_admin_user(request.user):
            student = get_accessible_students(request.user).first()
        if not student:
            messages.warning(request, 'Your account is not yet linked to a Student record. Contact an administrator.')
            return redirect('accounts:my_profile')

    marks_qs = Marks.objects.filter(student=student).select_related('subject').order_by('subject__subject_code')
    avg_marks = marks_qs.aggregate(v=Avg('total_marks'))['v']
    att_qs = AttendanceRecord.objects.filter(student=student)
    held = att_qs.count()
    attended = att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
    att_pct = round((attended * 100.0) / held, 1) if held else None

    predictions = PerformancePrediction.objects.filter(student=student).select_related('subject')[:5]
    alerts = AcademicAlert.objects.filter(student=student, is_resolved=False)[:5]

    skills_qs = StudentSkill.objects.filter(student=student).select_related('skill')
    verified_skills_count = sum(1 for s in skills_qs if s.verified or s.source_type != StudentSkill.SOURCE_SELF)

    activities = StudentActivity.objects.filter(student=student).select_related('category')[:5]
    latest_rec = Recommendation.objects.filter(student=student).prefetch_related('items__career', 'items__course').first()
    top_career_items = (
        [i for i in latest_rec.items.all() if i.item_type == RecommendationItem.TYPE_CAREER and i.is_primary][:3]
        if latest_rec
        else []
    )
    active_roadmap = LearningRoadmap.objects.filter(student=student, is_active=True).prefetch_related('goals').first()
    active_apps = Application.objects.filter(student=student).exclude(
        status__in=[Application.STATUS_SAVED, Application.STATUS_WITHDRAWN]
    ).select_related('internship__company', 'job_opportunity__company')[:5]

    return render(
        request,
        'dashboard/student_portal.html',
        {
            'student': student,
            'marks_qs': marks_qs,
            'avg_marks': round(float(avg_marks), 1) if avg_marks is not None else None,
            'att_pct': att_pct,
            'att_held': held,
            'att_attended': attended,
            'predictions': predictions,
            'alerts': alerts,
            'verified_skills_count': verified_skills_count,
            'total_skills_count': skills_qs.count(),
            'projects_count': Project.objects.filter(student=student).count(),
            'certs_count': Certificate.objects.filter(student=student).count(),
            'achievements_count': Achievement.objects.filter(student=student, is_verified=True).count(),
            'activities': activities,
            'latest_rec': latest_rec,
            'top_career_items': top_career_items,
            'active_roadmap': active_roadmap,
            'active_apps': active_apps,
        },
    )
