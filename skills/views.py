from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import (
    admin_required,
    faculty_or_admin_required,
    get_accessible_students,
    get_faculty_member,
    get_student_for_user,
    is_admin_user,
    is_faculty_user,
    is_student_user,
)
from audit.services import log_audit
from career_guidance.seed_catalog import ensure_curated_catalog
from notifications.models import Notification
from notifications.services import notify_user

from .forms import SkillAssessmentForm, SkillCatalogForm, SkillDeclareForm
from .models import Skill, SkillAssessment, StudentSkill
from .services import promote_skill_from_assessment


@login_required
def skills_hub(request):
    ensure_curated_catalog()
    students_qs = get_accessible_students(request.user)
    own_student = get_student_for_user(request.user)
    can_assess = is_faculty_user(request.user) or is_admin_user(request.user)

    declare_form = SkillDeclareForm()
    assess_form = SkillAssessmentForm()
    assess_form.fields['student'].queryset = students_qs

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'declare_skill' and own_student:
            declare_form = SkillDeclareForm(request.POST)
            if declare_form.is_valid():
                skill = declare_form.cleaned_data['skill']
                existing = StudentSkill.objects.filter(student=own_student, skill=skill).first()
                if existing and existing.verified:
                    existing.proficiency_level = declare_form.cleaned_data['proficiency_level']
                    existing.save(update_fields=['proficiency_level', 'updated_at'])
                    messages.info(request, f'Updated proficiency for verified skill {skill.name}.')
                else:
                    StudentSkill.objects.update_or_create(
                        student=own_student,
                        skill=skill,
                        defaults={
                            'proficiency_level': declare_form.cleaned_data['proficiency_level'],
                            'source_type': StudentSkill.SOURCE_SELF,
                            'verified': False,
                            'evidence_note': declare_form.cleaned_data['evidence_note'] or 'Self-declared by student',
                        },
                    )
                    messages.success(
                        request,
                        f'Added {skill.name} as Self-Declared. Link a project/certificate or request faculty assessment to verify it.',
                    )
                return redirect('skills:hub')
        elif action == 'assess_skill' and can_assess:
            assess_form = SkillAssessmentForm(request.POST)
            assess_form.fields['student'].queryset = students_qs
            if assess_form.is_valid():
                assessment = assess_form.save(commit=False)
                assessment.evaluator = get_faculty_member(request.user)
                assessment.evaluated_by = request.user
                assessment.save()
                promote_skill_from_assessment(assessment)

                if getattr(assessment.student, 'user_id', None):
                    notify_user(
                        assessment.student.user,
                        f'Skill Assessed: {assessment.skill.name}',
                        f'Faculty evaluated your {assessment.skill.name} skill at {assessment.score}/100 ({assessment.proficiency_level}).',
                        notification_type=Notification.TYPE_CAREER,
                        link_url='/skills/',
                    )
                log_audit(
                    request.user,
                    'ASSESS_SKILL',
                    f"{assessment.student.register_number} - {assessment.skill.name}: {assessment.score}/100",
                    model_name='SkillAssessment',
                    object_id=assessment.id,
                    request=request,
                )
                messages.success(
                    request,
                    f'Recorded faculty assessment for {assessment.student.name} in {assessment.skill.name}.',
                )
                return redirect('skills:hub')

    selected_student_id = request.GET.get('student', '').strip()
    if own_student and not can_assess:
        target_student = own_student
    elif selected_student_id.isdigit():
        target_student = get_object_or_404(students_qs, id=int(selected_student_id))
    else:
        target_student = own_student or students_qs.first()

    student_skills = (
        StudentSkill.objects.filter(student=target_student).select_related('skill')
        if target_student
        else StudentSkill.objects.none()
    )
    faculty_skills = [s for s in student_skills if s.source_type == StudentSkill.SOURCE_FACULTY]
    evidence_skills = [s for s in student_skills if s.source_type == StudentSkill.SOURCE_EVIDENCE]
    self_skills = [s for s in student_skills if s.source_type == StudentSkill.SOURCE_SELF]

    recent_assessments = SkillAssessment.objects.filter(student__in=students_qs).select_related(
        'student', 'skill', 'evaluator__user'
    )[:20]

    return render(
        request,
        'skills/hub.html',
        {
            'target_student': target_student,
            'students_list': students_qs,
            'faculty_skills': faculty_skills,
            'evidence_skills': evidence_skills,
            'self_skills': self_skills,
            'recent_assessments': recent_assessments,
            'declare_form': declare_form,
            'assess_form': assess_form,
            'can_assess': can_assess,
            'is_own_student': bool(own_student),
            'all_skills': Skill.objects.all(),
        },
    )


@admin_required
def skill_catalog(request):
    ensure_curated_catalog()
    if request.method == 'POST':
        form = SkillCatalogForm(request.POST)
        if form.is_valid():
            sk = form.save()
            messages.success(request, f'Added skill "{sk.name}" to catalog.')
            return redirect('skills:catalog')
    else:
        form = SkillCatalogForm()
    return render(
        request,
        'skills/catalog.html',
        {
            'skills_list': Skill.objects.all(),
            'form': form,
        },
    )
