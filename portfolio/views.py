from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import (
    faculty_or_admin_required,
    get_accessible_students,
    get_student_for_user,
    is_admin_user,
    is_faculty_user,
)
from activities.models import StudentActivity
from audit.services import log_audit
from career_guidance.seed_catalog import ensure_curated_catalog
from skills.models import StudentSkill
from skills.services import promote_skills_from_evidence

from .forms import AchievementForm, CertificateForm, ProjectForm
from .models import Achievement, Certificate, Project


@login_required
def portfolio_home(request, student_id=None):
    ensure_curated_catalog()
    students_qs = get_accessible_students(request.user)
    own_student = get_student_for_user(request.user)

    if student_id:
        student = get_object_or_404(students_qs, id=student_id)
    elif own_student:
        student = own_student
    else:
        student = students_qs.first()

    if not student:
        messages.info(request, 'No accessible student profile found.')
        return redirect('home')

    projects = Project.objects.filter(student=student).prefetch_related('skills')
    certificates = Certificate.objects.filter(student=student).prefetch_related('skills')
    achievements = Achievement.objects.filter(student=student).select_related('linked_activity')
    approved_activities = StudentActivity.objects.filter(
        student=student, status=StudentActivity.STATUS_APPROVED
    ).select_related('category')
    skills_qs = StudentSkill.objects.filter(student=student).select_related('skill')

    can_edit = bool(own_student and own_student.id == student.id) or is_faculty_user(request.user) or is_admin_user(request.user)
    can_verify = is_faculty_user(request.user) or is_admin_user(request.user)

    return render(
        request,
        'portfolio/home.html',
        {
            'student': student,
            'students_list': students_qs,
            'projects': projects,
            'certificates': certificates,
            'achievements': achievements,
            'approved_activities': approved_activities,
            'verified_skills': [s for s in skills_qs if s.verified or s.source_type != StudentSkill.SOURCE_SELF],
            'self_skills': [s for s in skills_qs if not s.verified and s.source_type == StudentSkill.SOURCE_SELF],
            'can_edit': can_edit,
            'can_verify': can_verify,
        },
    )


@login_required
def add_project(request):
    ensure_curated_catalog()
    own_student = get_student_for_user(request.user)
    can_pick = is_faculty_user(request.user) or is_admin_user(request.user)
    accessible = get_accessible_students(request.user)

    if request.method == 'POST':
        form = ProjectForm(request.POST)
        target = own_student
        if can_pick and request.POST.get('student_id', '').isdigit():
            target = get_object_or_404(accessible, id=int(request.POST['student_id']))
        if target and form.is_valid():
            proj = form.save(commit=False)
            proj.student = target
            proj.is_verified = can_pick
            proj.save()
            form.save_m2m()
            if proj.is_verified and proj.skills.exists():
                promote_skills_from_evidence(target, proj.skills.all(), f'Verified project: {proj.title}')
            log_audit(request.user, 'ADD_PROJECT', f"{target.register_number}: {proj.title}", model_name='Project', object_id=proj.id, request=request)
            messages.success(request, 'Project added to portfolio.')
            return redirect('portfolio:student_view', student_id=target.id)
    else:
        form = ProjectForm()

    return render(
        request,
        'portfolio/add_item.html',
        {
            'form': form,
            'item_title': 'Add Portfolio Project',
            'can_pick': can_pick,
            'accessible_students': accessible,
        },
    )


@login_required
def add_certificate(request):
    ensure_curated_catalog()
    own_student = get_student_for_user(request.user)
    can_pick = is_faculty_user(request.user) or is_admin_user(request.user)
    accessible = get_accessible_students(request.user)

    if request.method == 'POST':
        form = CertificateForm(request.POST, request.FILES)
        target = own_student
        if can_pick and request.POST.get('student_id', '').isdigit():
            target = get_object_or_404(accessible, id=int(request.POST['student_id']))
        if target and form.is_valid():
            cert = form.save(commit=False)
            cert.student = target
            cert.is_verified = can_pick
            cert.save()
            form.save_m2m()
            if cert.is_verified and cert.skills.exists():
                promote_skills_from_evidence(target, cert.skills.all(), f'Verified certificate: {cert.certificate_name}')
            log_audit(request.user, 'ADD_CERTIFICATE', f"{target.register_number}: {cert.certificate_name}", model_name='Certificate', object_id=cert.id, request=request)
            messages.success(request, 'Certificate added to portfolio.')
            return redirect('portfolio:student_view', student_id=target.id)
    else:
        form = CertificateForm()

    return render(
        request,
        'portfolio/add_item.html',
        {
            'form': form,
            'item_title': 'Upload Certificate',
            'can_pick': can_pick,
            'accessible_students': accessible,
        },
    )


@faculty_or_admin_required
def add_achievement(request):
    accessible = get_accessible_students(request.user)
    if request.method == 'POST':
        form = AchievementForm(request.POST)
        sid = request.POST.get('student_id', '')
        target = get_object_or_404(accessible, id=int(sid)) if sid.isdigit() else accessible.first()
        if target and form.is_valid():
            ach = form.save(commit=False)
            ach.student = target
            ach.is_verified = True
            ach.save()
            messages.success(request, 'Verified achievement recorded.')
            return redirect('portfolio:student_view', student_id=target.id)
    else:
        form = AchievementForm()
    return render(
        request,
        'portfolio/add_item.html',
        {
            'form': form,
            'item_title': 'Record Verified Achievement',
            'can_pick': True,
            'accessible_students': accessible,
        },
    )


@faculty_or_admin_required
@require_POST
def verify_project(request, project_id):
    proj = get_object_or_404(Project.objects.filter(student__in=get_accessible_students(request.user)), id=project_id)
    proj.is_verified = True
    proj.save(update_fields=['is_verified'])
    if proj.skills.exists():
        promote_skills_from_evidence(proj.student, proj.skills.all(), f'Verified project: {proj.title}')
    log_audit(request.user, 'VERIFY_PROJECT', f"{proj.student.register_number}: {proj.title}", model_name='Project', object_id=proj.id, request=request)
    messages.success(request, f'Project "{proj.title}" verified and linked skills promoted.')
    return redirect('portfolio:student_view', student_id=proj.student_id)


@faculty_or_admin_required
@require_POST
def verify_certificate(request, cert_id):
    cert = get_object_or_404(Certificate.objects.filter(student__in=get_accessible_students(request.user)), id=cert_id)
    cert.is_verified = True
    cert.save(update_fields=['is_verified'])
    if cert.skills.exists():
        promote_skills_from_evidence(cert.student, cert.skills.all(), f'Verified certificate: {cert.certificate_name}')
    log_audit(request.user, 'VERIFY_CERTIFICATE', f"{cert.student.register_number}: {cert.certificate_name}", model_name='Certificate', object_id=cert.id, request=request)
    messages.success(request, f'Certificate "{cert.certificate_name}" verified and linked skills promoted.')
    return redirect('portfolio:student_view', student_id=cert.student_id)
