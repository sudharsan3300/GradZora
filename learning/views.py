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
from career_guidance.models import Career
from career_guidance.seed_catalog import ensure_curated_catalog

from .forms import RoadmapGoalForm
from .models import LearningResource, LearningRoadmap, RoadmapGoal, StudentProgress
from .services import create_personalised_roadmap


@login_required
def roadmap_home(request, student_id=None):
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
        messages.info(request, 'No accessible student profile found.')
        return redirect('home')

    can_edit = bool(own_student and own_student.id == student.id) or is_staff_viewer

    if request.method == 'POST' and can_edit:
        action = request.POST.get('action', '')
        if action == 'create_roadmap':
            cid = request.POST.get('career_id', '')
            if cid.isdigit():
                career = get_object_or_404(Career, id=int(cid))
                roadmap = create_personalised_roadmap(student, career)
                log_audit(request.user, 'CREATE_ROADMAP', f"{student.register_number} -> {career.name}", model_name='LearningRoadmap', object_id=roadmap.id, request=request)
                messages.success(request, f'Generated personalised {career.name} roadmap.')
                return redirect('learning:student_roadmap', student_id=student.id)
        elif action == 'add_goal':
            rid = request.POST.get('roadmap_id', '')
            if rid.isdigit():
                roadmap = get_object_or_404(LearningRoadmap, id=int(rid), student=student)
                g_form = RoadmapGoalForm(request.POST)
                if g_form.is_valid():
                    goal = g_form.save(commit=False)
                    goal.roadmap = roadmap
                    goal.step_order = roadmap.goals.count() + 1
                    goal.save()
                    messages.success(request, 'Added custom milestone to roadmap.')
                return redirect('learning:student_roadmap', student_id=student.id)

    active_roadmap = LearningRoadmap.objects.filter(
        student=student, is_active=True
    ).select_related('target_career').prefetch_related('goals__skill').first()
    other_roadmaps = LearningRoadmap.objects.filter(student=student, is_active=False).select_related('target_career')[:5]

    # Gather relevant resources (filtered to roadmap skills if roadmap exists)
    if active_roadmap:
        skill_ids = [g.skill_id for g in active_roadmap.goals.all() if g.skill_id]
        resources_qs = LearningResource.objects.filter(skill_id__in=skill_ids).select_related('skill') if skill_ids else LearningResource.objects.select_related('skill').all()[:10]
    else:
        resources_qs = LearningResource.objects.select_related('skill').all()[:10]

    progress_map = {
        sp.resource_id: sp
        for sp in StudentProgress.objects.filter(student=student)
    }
    resource_rows = [
        {
            'resource': r,
            'progress': progress_map.get(r.id),
            'pct': progress_map[r.id].progress_percentage if r.id in progress_map else 0,
        }
        for r in resources_qs
    ]

    return render(
        request,
        'learning/roadmap.html',
        {
            'student': student,
            'students_list': students_qs if is_staff_viewer else None,
            'is_staff_viewer': is_staff_viewer,
            'can_edit': can_edit,
            'active_roadmap': active_roadmap,
            'other_roadmaps': other_roadmaps,
            'resource_rows': resource_rows,
            'goal_form': RoadmapGoalForm(),
            'careers': Career.objects.filter(is_active=True),
        },
    )


@login_required
@require_POST
def update_goal_status(request, goal_id):
    goal = get_object_or_404(RoadmapGoal.objects.select_related('roadmap__student'), id=goal_id)
    student = goal.roadmap.student
    own_student = get_student_for_user(request.user)
    if not (is_faculty_user(request.user) or is_admin_user(request.user) or (own_student and own_student.id == student.id)):
        messages.error(request, 'Permission denied.')
        return redirect('learning:roadmap_home')

    new_status = request.POST.get('status', '')
    if new_status in dict(RoadmapGoal.STATUS_CHOICES):
        goal.status = new_status
        goal.save(update_fields=['status'])
        messages.success(request, f'Updated "{goal.goal}" to {new_status}.')
    return redirect('learning:student_roadmap', student_id=student.id)


@login_required
@require_POST
def update_resource_progress(request, student_id, resource_id):
    students_qs = get_accessible_students(request.user)
    student = get_object_or_404(students_qs, id=student_id)
    resource = get_object_or_404(LearningResource, id=resource_id)
    own_student = get_student_for_user(request.user)
    if not (is_faculty_user(request.user) or is_admin_user(request.user) or (own_student and own_student.id == student.id)):
        messages.error(request, 'Permission denied.')
        return redirect('learning:roadmap_home')

    try:
        pct = max(0, min(100, int(request.POST.get('progress_percentage', 0))))
    except ValueError:
        pct = 0
    notes = request.POST.get('notes', '').strip()
    StudentProgress.objects.update_or_create(
        student=student,
        resource=resource,
        defaults={'progress_percentage': pct, 'notes': notes[:220]},
    )
    messages.success(request, f'Progress saved for {resource.title} ({pct}%).')
    return redirect('learning:student_roadmap', student_id=student.id)
