from django.db.models import Avg

from accounts.models import AcademicAlert
from accounts.permissions import (
    get_accessible_alerts,
    get_accessible_students,
    get_accessible_subjects,
    get_parent_for_user,
    get_student_for_user,
    is_admin_user,
    is_faculty_user,
    is_parent_user,
    is_placement_officer,
    is_student_user,
)
from activities.models import StudentActivity
from attendance.models import AttendanceRecord
from career_guidance.models import Recommendation, RecommendationItem, StudentInterest
from learning.models import LearningRoadmap
from marks.models import Assessment, Marks
from placements.models import Application, Internship, JobOpportunity, Offer
from portfolio.models import Achievement, Certificate, Project
from predictions.models import PerformancePrediction
from skills.models import StudentSkill
from students.models import Student


def resolve_scoped_student(user, requested_student_id=None):
    """
    Strictly resolve which Student record the AI assistant may read for `user`.
    Never allows unrestricted access across students.
    """
    if not user or not user.is_authenticated:
        return None

    # Student-only users can NEVER inspect another student's data
    if is_student_user(user) and not (is_admin_user(user) or is_faculty_user(user) or is_placement_officer(user)):
        return get_student_for_user(user)

    accessible = get_accessible_students(user)
    if requested_student_id:
        try:
            sid = int(requested_student_id)
        except (TypeError, ValueError):
            sid = None
        if sid:
            found = accessible.filter(id=sid).first()
            if found:
                return found
            # Explicitly deny unauthorized student lookup by returning None
            return None

    if is_parent_user(user) and not (is_admin_user(user) or is_faculty_user(user)):
        return accessible.first()

    own = get_student_for_user(user)
    if own:
        return own
    return accessible.first()


def get_user_role_tag(user):
    if is_admin_user(user):
        return 'Administrator'
    if is_faculty_user(user):
        return 'Faculty'
    if is_placement_officer(user):
        return 'Placement Officer'
    if is_student_user(user):
        return 'Student'
    if is_parent_user(user):
        return 'Parent'
    return 'Member'


def get_scoped_student_context(user, student):
    """
    Build a deterministic, role-filtered snapshot of student data for AI grounding.
    Parents only see verified activities/portfolio items for verified linked wards.
    """
    if not student:
        return None

    # Double-check authorization
    if not get_accessible_students(user).filter(id=student.id).exists():
        return None

    parent_only = is_parent_user(user) and not (is_admin_user(user) or is_faculty_user(user))
    if parent_only:
        pp = get_parent_for_user(user)
        if not pp or not pp.ward_links.filter(student=student, verified=True).exists():
            return None

    marks_qs = list(Marks.objects.filter(student=student).select_related('subject').order_by('subject__subject_code'))
    avg_marks = round(sum(float(m.total_marks) for m in marks_qs) / len(marks_qs), 1) if marks_qs else None

    assessments_qs = list(
        Assessment.objects.filter(student=student).select_related('subject').order_by('-assessment_date')[:10]
    )

    att_qs = AttendanceRecord.objects.filter(student=student)
    held = att_qs.count()
    attended = att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
    att_pct = round((attended * 100.0) / held, 1) if held else None

    # Subject-wise attendance
    subject_att = []
    for sub in get_accessible_subjects(user).filter(
        department=student.department, year=student.year, semester=student.semester
    ):
        s_qs = att_qs.filter(subject=sub)
        s_held = s_qs.count()
        if s_held:
            s_att = s_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
            subject_att.append({
                'code': sub.subject_code,
                'name': sub.subject_name,
                'pct': round((s_att * 100.0) / s_held, 1),
                'attended': s_att,
                'held': s_held,
            })

    # Latest prediction per subject
    seen_subs = set()
    latest_preds = []
    for p in PerformancePrediction.objects.filter(student=student).select_related('subject').order_by('-prediction_date'):
        if p.subject_id in seen_subs:
            continue
        seen_subs.add(p.subject_id)
        latest_preds.append({
            'subject_code': p.subject.subject_code,
            'subject_name': p.subject.subject_name,
            'predicted_marks': float(p.predicted_marks),
            'predicted_semester_marks': float(p.predicted_semester_marks) if p.predicted_semester_marks is not None else None,
            'performance_status': p.performance_status,
            'risk_level': p.risk_level,
            'feature_contributions': p.feature_contributions or {},
            'recommendations': p.recommendations or [],
            'model_mae': float(p.model_mae) if p.model_mae is not None else None,
            'model_r2': float(p.model_r2) if p.model_r2 is not None else None,
        })

    alerts = [
        {
            'title': a.title,
            'type': a.get_alert_type_display(),
            'severity': a.severity,
            'message': a.message,
        }
        for a in AcademicAlert.objects.filter(student=student, is_resolved=False)[:6]
    ]

    skills_qs = list(StudentSkill.objects.filter(student=student).select_related('skill'))
    verified_skills = [
        {
            'name': s.skill.name,
            'proficiency': s.proficiency_level,
            'source': s.source_type,
        }
        for s in skills_qs
        if s.verified or s.source_type != StudentSkill.SOURCE_SELF
    ]
    self_skills = [
        {
            'name': s.skill.name,
            'proficiency': s.proficiency_level,
            'source': s.source_type,
        }
        for s in skills_qs
        if not s.verified and s.source_type == StudentSkill.SOURCE_SELF
    ]

    projects_qs = Project.objects.filter(student=student)
    certs_qs = Certificate.objects.filter(student=student)
    ach_qs = Achievement.objects.filter(student=student)
    act_qs = StudentActivity.objects.filter(student=student)

    if parent_only:
        projects_qs = projects_qs.filter(is_verified=True)
        certs_qs = certs_qs.filter(is_verified=True)
        ach_qs = ach_qs.filter(is_verified=True)
        act_qs = act_qs.filter(status=StudentActivity.STATUS_APPROVED)

    projects = [{'title': p.title, 'technologies': p.technologies, 'verified': p.is_verified} for p in projects_qs[:8]]
    certificates = [{'name': c.certificate_name, 'issuer': c.issuer, 'verified': c.is_verified} for c in certs_qs[:8]]
    achievements = [{'title': a.title, 'type': a.achievement_type, 'verified': a.is_verified} for a in ach_qs[:8]]
    activities = [{'title': a.title, 'status': a.status, 'level': a.level} for a in act_qs[:8]]

    interests = [
        {'category': i.interest_category, 'preference': i.preference}
        for i in StudentInterest.objects.filter(student=student)
    ]

    latest_rec = Recommendation.objects.filter(student=student).prefetch_related('items__career', 'items__course').first()
    career_recs = []
    course_recs = []
    if latest_rec:
        for item in latest_rec.items.all():
            if item.item_type == RecommendationItem.TYPE_CAREER and item.career:
                career_recs.append({
                    'name': item.career.name,
                    'score': float(item.match_score),
                    'matched_skills': item.matched_skills,
                    'missing_skills': item.missing_skills,
                    'explanation': item.explanation,
                    'is_primary': item.is_primary,
                })
            elif item.item_type == RecommendationItem.TYPE_COURSE and item.course:
                course_recs.append({
                    'name': item.course.name,
                    'provider': item.course.provider,
                    'score': float(item.match_score),
                    'missing_skills': item.missing_skills,
                    'prerequisites_needed': item.prerequisites_needed,
                })

    active_roadmap = LearningRoadmap.objects.filter(student=student, is_active=True).prefetch_related('goals').first()
    roadmap_info = None
    if active_roadmap:
        roadmap_info = {
            'title': active_roadmap.title,
            'career': active_roadmap.target_career.name,
            'completion_pct': active_roadmap.completion_percentage,
            'goals': [
                {'step': g.step_order, 'goal': g.goal, 'status': g.status}
                for g in active_roadmap.goals.all()
            ],
        }

    applications = []
    offers = []
    if not parent_only:
        for app in Application.objects.filter(student=student).select_related(
            'internship__company', 'job_opportunity__company'
        ).prefetch_related('interviews')[:10]:
            applications.append({
                'title': app.opportunity_title,
                'status': app.status,
                'interviews': [
                    {'round': iv.round, 'date': iv.date.strftime('%d %b %Y %H:%M'), 'result': iv.result}
                    for iv in app.interviews.all()
                ],
            })
        for off in Offer.objects.filter(student=student).select_related('company')[:5]:
            offers.append({
                'company': off.company.name,
                'role': off.role_title,
                'package': off.package_details,
                'status': off.status,
            })

    # Placement readiness composite score (0-100)
    readiness_parts = []
    if avg_marks is not None:
        readiness_parts.append(min(avg_marks, 100.0) * 0.35)
    if att_pct is not None:
        readiness_parts.append(min(att_pct, 100.0) * 0.15)
    readiness_parts.append(min(len(verified_skills) * 8.0, 30.0))
    verified_portfolio = sum(1 for p in projects if p['verified']) + sum(1 for c in certificates if c['verified']) + len(achievements)
    readiness_parts.append(min(verified_portfolio * 5.0, 20.0))
    readiness_score = round(min(sum(readiness_parts), 100.0), 1)

    return {
        'student': student,
        'register_number': student.register_number,
        'name': student.name,
        'department': student.department,
        'year': student.year,
        'semester': student.semester,
        'section': student.section,
        'avg_marks': avg_marks,
        'marks': [
            {
                'code': m.subject.subject_code,
                'name': m.subject.subject_name,
                'internal': float(m.internal_marks),
                'semester': float(m.semester_marks),
                'total': float(m.total_marks),
            }
            for m in marks_qs
        ],
        'assessments': [
            {
                'subject_code': a.subject.subject_code,
                'type': a.assessment_type,
                'name': a.assessment_name,
                'obtained': float(a.marks_obtained),
                'maximum': float(a.maximum_marks),
            }
            for a in assessments_qs
        ],
        'attendance_pct': att_pct,
        'attendance_held': held,
        'attendance_attended': attended,
        'subject_attendance': subject_att,
        'predictions': latest_preds,
        'alerts': alerts,
        'verified_skills': verified_skills,
        'self_skills': self_skills,
        'projects': projects,
        'certificates': certificates,
        'achievements': achievements,
        'activities': activities,
        'interests': interests,
        'career_recommendations': career_recs,
        'course_recommendations': course_recs,
        'roadmap': roadmap_info,
        'applications': applications,
        'offers': offers,
        'readiness_score': readiness_score,
        'parent_only': parent_only,
    }


def get_scoped_cohort_summary(user):
    """Aggregate summary strictly within `user`'s accessible scope."""
    students_qs = get_accessible_students(user)
    subjects_qs = get_accessible_subjects(user)
    marks_qs = Marks.objects.filter(student__in=students_qs, subject__in=subjects_qs)
    avg_marks = marks_qs.aggregate(v=Avg('total_marks'))['v']
    alerts_count = get_accessible_alerts(user).filter(is_resolved=False).count()
    active_drives = Internship.objects.filter(is_active=True).count() + JobOpportunity.objects.filter(is_active=True).count()
    return {
        'role': get_user_role_tag(user),
        'accessible_students_count': students_qs.count(),
        'accessible_subjects_count': subjects_qs.count(),
        'cohort_avg_marks': round(float(avg_marks), 1) if avg_marks is not None else None,
        'active_alerts_count': alerts_count,
        'active_placement_drives': active_drives,
    }
