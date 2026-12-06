from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import (
    get_accessible_students,
    get_student_for_user,
    is_admin_user,
    is_faculty_user,
)
from audit.services import log_audit
from learning.services import create_personalised_roadmap
from notifications.models import Notification
from notifications.services import notify_user
from skills.models import StudentSkill

from .ai_engine import DISCLAIMER_TEXT, generate_career_and_course_recommendations
from .forms import StudentInterestForm
from .models import Career, Recommendation, RecommendationItem, StudentInterest
from .seed_catalog import ensure_curated_catalog


@login_required
def career_studio(request, student_id=None):
    ensure_curated_catalog()
    students_qs = get_accessible_students(request.user)
    own_student = get_student_for_user(request.user)
    is_staff_viewer = is_faculty_user(request.user) or is_admin_user(request.user)

    if student_id:
        student = get_object_or_404(students_qs, id=student_id)
    elif own_student:
        student = own_student
    else:
        sid = request.GET.get('student', '').strip()
        student = get_object_or_404(students_qs, id=int(sid)) if sid.isdigit() else students_qs.first()

    if not student:
        messages.info(request, 'No accessible student profile found for AI Career Guidance.')
        return redirect('home')

    can_edit = bool(own_student and own_student.id == student.id) or is_staff_viewer
    interest_form = StudentInterestForm()

    if request.method == 'POST' and can_edit:
        action = request.POST.get('action', '')
        if action == 'save_interest':
            interest_form = StudentInterestForm(request.POST)
            if interest_form.is_valid():
                StudentInterest.objects.update_or_create(
                    student=student,
                    interest_category=interest_form.cleaned_data['interest_category'],
                    defaults={
                        'preference': interest_form.cleaned_data['preference'],
                        'notes': interest_form.cleaned_data['notes'],
                    },
                )
                messages.success(request, 'Career interest updated.')
                return redirect('career_guidance:student_studio', student_id=student.id)
        elif action == 'delete_interest':
            iid = request.POST.get('interest_id', '')
            if iid.isdigit():
                StudentInterest.objects.filter(id=int(iid), student=student).delete()
                messages.info(request, 'Interest removed.')
            return redirect('career_guidance:student_studio', student_id=student.id)

    latest_rec = Recommendation.objects.filter(student=student).prefetch_related(
        'items__career', 'items__course'
    ).first()
    rec_history = Recommendation.objects.filter(student=student)[:6]

    primary_careers = []
    alt_careers = []
    primary_courses = []
    alt_courses = []
    if latest_rec:
        for item in latest_rec.items.all():
            if item.item_type == RecommendationItem.TYPE_CAREER:
                if item.is_primary:
                    primary_careers.append(item)
                else:
                    alt_careers.append(item)
            elif item.item_type == RecommendationItem.TYPE_COURSE:
                if item.is_primary:
                    primary_courses.append(item)
                else:
                    alt_courses.append(item)

    interests = StudentInterest.objects.filter(student=student)
    student_skills = StudentSkill.objects.filter(student=student).select_related('skill')
    verified_skills_count = sum(1 for s in student_skills if s.verified or s.source_type != StudentSkill.SOURCE_SELF)
    self_skills_count = sum(1 for s in student_skills if not s.verified and s.source_type == StudentSkill.SOURCE_SELF)

    return render(
        request,
        'career_guidance/studio.html',
        {
            'student': student,
            'students_list': students_qs if is_staff_viewer else None,
            'is_staff_viewer': is_staff_viewer,
            'can_edit': can_edit,
            'interest_form': interest_form,
            'interests': interests,
            'latest_rec': latest_rec,
            'rec_history': rec_history,
            'primary_careers': primary_careers,
            'alt_careers': alt_careers,
            'primary_courses': primary_courses,
            'alt_courses': alt_courses,
            'verified_skills_count': verified_skills_count,
            'self_skills_count': self_skills_count,
            'disclaimer': DISCLAIMER_TEXT,
            'all_careers': Career.objects.filter(is_active=True),
        },
    )


@login_required
@require_POST
def generate_recommendations(request, student_id):
    ensure_curated_catalog()
    students_qs = get_accessible_students(request.user)
    student = get_object_or_404(students_qs, id=student_id)
    own_student = get_student_for_user(request.user)
    if not (is_faculty_user(request.user) or is_admin_user(request.user) or (own_student and own_student.id == student.id)):
        messages.error(request, 'You do not have permission to generate recommendations for this student.')
        return redirect('career_guidance:studio')

    rec = generate_career_and_course_recommendations(student)
    if getattr(student, 'user_id', None):
        notify_user(
            student.user,
            'New AI Career & Course Recommendations Ready',
            f'Your personalised career and course matches ({rec.algorithm_version}) have been generated.',
            notification_type=Notification.TYPE_CAREER,
            link_url=f'/career/student/{student.id}/',
        )
    log_audit(
        request.user,
        'GENERATE_RECOMMENDATION',
        f"{student.register_number} ({rec.algorithm_version})",
        model_name='Recommendation',
        object_id=rec.id,
        request=request,
    )
    messages.success(request, f'AI Career & Course Recommendations generated for {student.name}.')
    return redirect('career_guidance:student_studio', student_id=student.id)


@login_required
@require_POST
def adopt_career_roadmap(request, student_id, career_id):
    students_qs = get_accessible_students(request.user)
    student = get_object_or_404(students_qs, id=student_id)
    career = get_object_or_404(Career, id=career_id)
    roadmap = create_personalised_roadmap(student, career)
    log_audit(
        request.user,
        'CREATE_ROADMAP',
        f"{student.register_number} -> {career.name}",
        model_name='LearningRoadmap',
        object_id=roadmap.id,
        request=request,
    )
    messages.success(request, f'Created personalised "{roadmap.title}"!')
    return redirect('learning:student_roadmap', student_id=student.id)
