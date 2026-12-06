from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import (
    faculty_or_admin_required,
    get_accessible_students,
    get_faculty_member,
    get_student_for_user,
    is_admin_user,
    is_faculty_user,
    is_parent_user,
    is_student_user,
)
from audit.services import log_audit
from career_guidance.seed_catalog import ensure_curated_catalog
from notifications.models import Notification
from notifications.services import notify_student_and_guardians
from portfolio.models import Achievement
from skills.services import promote_skills_from_evidence
from students.models import Student

from .forms import ActivityVerificationForm, StudentActivityForm
from .models import ActivityCategory, ActivityEvidence, ActivityVerification, StudentActivity


@login_required
def activity_list(request):
    ensure_curated_catalog()
    status_filter = request.GET.get('status', '').strip()
    cat_filter = request.GET.get('category', '').strip()
    query = request.GET.get('search', '').strip()

    students_qs = get_accessible_students(request.user)
    activities = StudentActivity.objects.filter(student__in=students_qs).select_related(
        'student', 'category'
    ).prefetch_related('evidences', 'skills_gained', 'verifications')

    if is_parent_user(request.user) and not (is_faculty_user(request.user) or is_admin_user(request.user)):
        activities = activities.filter(status=StudentActivity.STATUS_APPROVED)

    if status_filter in (StudentActivity.STATUS_PENDING, StudentActivity.STATUS_APPROVED, StudentActivity.STATUS_REJECTED):
        activities = activities.filter(status=status_filter)
    if cat_filter.isdigit():
        activities = activities.filter(category_id=int(cat_filter))
    if query:
        activities = activities.filter(
            Q(title__icontains=query)
            | Q(student__name__icontains=query)
            | Q(student__register_number__icontains=query)
            | Q(organizer__icontains=query)
        )

    base_qs = StudentActivity.objects.filter(student__in=students_qs)
    return render(
        request,
        'activities/list.html',
        {
            'activities': activities,
            'categories': ActivityCategory.objects.filter(is_active=True),
            'status_filter': status_filter,
            'cat_filter': cat_filter,
            'query': query,
            'pending_count': base_qs.filter(status=StudentActivity.STATUS_PENDING).count(),
            'approved_count': base_qs.filter(status=StudentActivity.STATUS_APPROVED).count(),
            'rejected_count': base_qs.filter(status=StudentActivity.STATUS_REJECTED).count(),
            'can_verify': is_faculty_user(request.user) or is_admin_user(request.user),
            'can_submit': is_student_user(request.user) or is_faculty_user(request.user) or is_admin_user(request.user),
        },
    )


@login_required
def submit_activity(request):
    ensure_curated_catalog()
    own_student = get_student_for_user(request.user)
    can_pick_student = is_faculty_user(request.user) or is_admin_user(request.user)
    if not own_student and not can_pick_student:
        messages.error(request, 'Your account is not linked to a student profile.')
        return redirect('home')

    accessible_students = get_accessible_students(request.user)

    if request.method == 'POST':
        form = StudentActivityForm(request.POST, request.FILES)
        target_student = own_student
        if can_pick_student:
            sid = request.POST.get('student_id')
            if sid and sid.isdigit():
                target_student = get_object_or_404(accessible_students, id=int(sid))
        if not target_student:
            messages.error(request, 'Please select a valid student.')
        elif form.is_valid():
            activity = form.save(commit=False)
            activity.student = target_student
            activity.status = StudentActivity.STATUS_PENDING
            activity.save()
            form.save_m2m()

            ev_file = form.cleaned_data.get('evidence_file')
            if ev_file:
                ActivityEvidence.objects.create(
                    activity=activity,
                    file=ev_file,
                    caption=form.cleaned_data.get('evidence_caption') or 'Submitted Certificate / Proof',
                )

            log_audit(
                request.user,
                'SUBMIT_ACTIVITY',
                f"{target_student.register_number}: {activity.title}",
                model_name='StudentActivity',
                object_id=activity.id,
                request=request,
            )
            messages.success(request, 'Activity submitted and queued for faculty verification.')
            return redirect('activities:detail', activity_id=activity.id)
    else:
        form = StudentActivityForm()

    return render(
        request,
        'activities/submit.html',
        {
            'form': form,
            'own_student': own_student,
            'can_pick_student': can_pick_student,
            'accessible_students': accessible_students,
        },
    )


@login_required
def activity_detail(request, activity_id):
    students_qs = get_accessible_students(request.user)
    activity = get_object_or_404(
        StudentActivity.objects.select_related('student', 'category').prefetch_related(
            'evidences', 'skills_gained', 'verifications__faculty__user', 'verifications__reviewed_by'
        ),
        id=activity_id,
        student__in=students_qs,
    )
    if is_parent_user(request.user) and not (is_faculty_user(request.user) or is_admin_user(request.user)):
        if activity.status != StudentActivity.STATUS_APPROVED:
            messages.error(request, 'Parents can only view faculty-approved activities.')
            return redirect('portal_parent')

    can_verify = is_faculty_user(request.user) or is_admin_user(request.user)
    verify_form = ActivityVerificationForm()

    if request.method == 'POST':
        if request.POST.get('action') == 'upload_evidence' and (is_student_user(request.user) or can_verify):
            ev_file = request.FILES.get('file')
            if ev_file:
                ActivityEvidence.objects.create(
                    activity=activity,
                    file=ev_file,
                    caption=request.POST.get('caption', '').strip() or 'Supporting evidence',
                )
                messages.success(request, 'Additional evidence file uploaded.')
                return redirect('activities:detail', activity_id=activity.id)
        elif can_verify:
            verify_form = ActivityVerificationForm(request.POST)
            if verify_form.is_valid():
                decision = verify_form.cleaned_data['decision']
                feedback = verify_form.cleaned_data['feedback'].strip()
                fm = get_faculty_member(request.user)

                ActivityVerification.objects.create(
                    activity=activity,
                    faculty=fm,
                    reviewed_by=request.user,
                    decision=decision,
                    feedback=feedback,
                )
                activity.status = (
                    StudentActivity.STATUS_APPROVED
                    if decision == ActivityVerification.DECISION_APPROVED
                    else StudentActivity.STATUS_REJECTED
                )
                activity.save(update_fields=['status', 'updated_at'])

                if activity.status == StudentActivity.STATUS_APPROVED:
                    Achievement.objects.update_or_create(
                        linked_activity=activity,
                        defaults={
                            'student': activity.student,
                            'title': activity.title,
                            'achievement_type': _map_category_to_achievement_type(activity.category.name),
                            'description': activity.description,
                            'date': activity.date,
                            'is_verified': True,
                        },
                    )
                    if activity.skills_gained.exists():
                        promote_skills_from_evidence(
                            activity.student,
                            activity.skills_gained.all(),
                            f'Approved activity: {activity.title}',
                        )
                    notify_student_and_guardians(
                        activity.student,
                        f'Activity Approved: {activity.title}',
                        f'"{activity.title}" ({activity.category.name}) was verified and added to the student portfolio. {feedback}',
                        notification_type=Notification.TYPE_ACTIVITY,
                        link_url=f'/activities/{activity.id}/',
                    )
                else:
                    Achievement.objects.filter(linked_activity=activity).delete()
                    notify_student_and_guardians(
                        activity.student,
                        f'Activity Needs Revision: {activity.title}',
                        f'"{activity.title}" was not approved. Reason: {feedback or "Please review and resubmit evidence."}',
                        notification_type=Notification.TYPE_ACTIVITY,
                        link_url=f'/activities/{activity.id}/',
                    )

                log_audit(
                    request.user,
                    f'VERIFY_ACTIVITY_{decision.upper()}',
                    f"{activity.student.register_number}: {activity.title}",
                    model_name='StudentActivity',
                    object_id=activity.id,
                    details=feedback,
                    request=request,
                )
                messages.success(request, f'Activity marked as {activity.status}.')
                return redirect('activities:detail', activity_id=activity.id)

    return render(
        request,
        'activities/detail.html',
        {
            'activity': activity,
            'can_verify': can_verify,
            'verify_form': verify_form,
        },
    )


def _map_category_to_achievement_type(cat_name):
    lower = cat_name.lower()
    if 'hackathon' in lower:
        return 'Hackathon'
    if 'paper' in lower or 'research' in lower:
        return 'Research'
    if 'intern' in lower:
        return 'Internship'
    if 'sport' in lower:
        return 'Sports'
    if 'cultur' in lower:
        return 'Cultural'
    if 'volunteer' in lower:
        return 'Volunteering'
    if 'competition' in lower:
        return 'Competition'
    return 'Other'
