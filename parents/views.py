from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Avg
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import AcademicAlert
from accounts.permissions import (
    GROUP_PARENT,
    assign_user_role,
    faculty_or_admin_required,
    get_accessible_students,
    get_parent_for_user,
    parent_required,
)
from activities.models import StudentActivity
from attendance.models import AttendanceRecord
from audit.services import log_audit
from learning.models import LearningRoadmap
from marks.models import Marks
from notifications.models import Notification
from notifications.services import notify_user
from portfolio.models import Achievement, Certificate, Project
from predictions.models import PerformancePrediction

from .forms import (
    AdminCreateParentAndLinkForm,
    AdminLinkExistingParentForm,
    ParentLinkWardForm,
    ParentProfileForm,
)
from .models import GuardianStudent, ParentProfile


@parent_required
def parent_portal(request):
    parent = get_parent_for_user(request.user)
    if request.method == 'POST' and request.POST.get('action') == 'link_ward':
        link_form = ParentLinkWardForm(request.POST)
        if link_form.is_valid():
            student = link_form.cleaned_data['student_obj']
            obj, created = GuardianStudent.objects.get_or_create(
                parent=parent,
                student=student,
                defaults={
                    'relationship': link_form.cleaned_data['relationship'],
                    'verified': False,
                },
            )
            if created:
                log_audit(
                    request.user,
                    'REQUEST_GUARDIAN_LINK',
                    f"{parent} -> {student.register_number}",
                    model_name='GuardianStudent',
                    object_id=obj.id,
                    request=request,
                )
                messages.success(
                    request,
                    f'Guardian link request submitted for {student.name}. Faculty/Admin verification is required before academic details become visible.',
                )
            else:
                messages.info(request, f'A link to {student.name} already exists ({ "Verified" if obj.verified else "Pending Verification" }).')
            return redirect('portal_parent')
    else:
        link_form = ParentLinkWardForm()

    if request.method == 'POST' and request.POST.get('action') == 'update_contact':
        contact_form = ParentProfileForm(request.POST, instance=parent)
        if contact_form.is_valid():
            contact_form.save()
            messages.success(request, 'Contact details updated.')
            return redirect('portal_parent')
    else:
        contact_form = ParentProfileForm(instance=parent)

    all_links = GuardianStudent.objects.filter(parent=parent).select_related('student')
    verified_links = [l for l in all_links if l.verified]
    pending_links = [l for l in all_links if not l.verified]

    selected_ward = None
    ward_id = request.GET.get('ward', '').strip()
    if verified_links:
        if ward_id.isdigit():
            selected_ward = next((l.student for l in verified_links if str(l.student_id) == ward_id), None)
        if not selected_ward:
            selected_ward = verified_links[0].student

    ward_data = None
    if selected_ward:
        marks_qs = Marks.objects.filter(student=selected_ward).select_related('subject').order_by('subject__subject_code')
        avg_marks = marks_qs.aggregate(v=Avg('total_marks'))['v']
        att_qs = AttendanceRecord.objects.filter(student=selected_ward)
        held = att_qs.count()
        attended = att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
        att_pct = round((attended * 100.0) / held, 1) if held else None

        predictions = PerformancePrediction.objects.filter(student=selected_ward).select_related('subject')[:6]
        alerts = AcademicAlert.objects.filter(student=selected_ward, is_resolved=False)[:6]
        approved_activities = StudentActivity.objects.filter(
            student=selected_ward,
            status=StudentActivity.STATUS_APPROVED,
        ).select_related('category')[:8]
        achievements = Achievement.objects.filter(student=selected_ward, is_verified=True)[:6]
        projects = Project.objects.filter(student=selected_ward, is_verified=True)[:4]
        certificates = Certificate.objects.filter(student=selected_ward, is_verified=True)[:4]
        active_roadmap = LearningRoadmap.objects.filter(student=selected_ward, is_active=True).prefetch_related('goals').first()

        ward_data = {
            'student': selected_ward,
            'marks_qs': marks_qs,
            'avg_marks': round(float(avg_marks), 1) if avg_marks is not None else None,
            'held': held,
            'attended': attended,
            'att_pct': att_pct,
            'att_shortage': att_pct is not None and att_pct < 75.0,
            'predictions': predictions,
            'alerts': alerts,
            'approved_activities': approved_activities,
            'achievements': achievements,
            'projects': projects,
            'certificates': certificates,
            'active_roadmap': active_roadmap,
        }

    return render(
        request,
        'parents/portal.html',
        {
            'parent': parent,
            'verified_links': verified_links,
            'pending_links': pending_links,
            'selected_ward': selected_ward,
            'ward_data': ward_data,
            'link_form': link_form,
            'contact_form': contact_form,
        },
    )


@faculty_or_admin_required
def guardian_requests(request):
    students_qs = get_accessible_students(request.user)
    create_form = AdminCreateParentAndLinkForm()
    create_form.fields['student'].queryset = students_qs
    link_existing_form = AdminLinkExistingParentForm()
    link_existing_form.fields['student'].queryset = students_qs

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'create_parent_link':
            create_form = AdminCreateParentAndLinkForm(request.POST)
            create_form.fields['student'].queryset = students_qs
            if create_form.is_valid():
                cd = create_form.cleaned_data
                parts = cd['full_name'].strip().split(' ', 1)
                user = User.objects.create_user(
                    username=cd['username'],
                    email=cd['email'],
                    password=cd['password'],
                    first_name=parts[0],
                    last_name=parts[1] if len(parts) > 1 else '',
                )
                assign_user_role(user, GROUP_PARENT)
                parent_profile, _ = ParentProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'phone': (cd.get('phone') or '').strip(),
                        'occupation': (cd.get('occupation') or '').strip(),
                    },
                )
                verified = bool(cd.get('verify_immediately'))
                link, _ = GuardianStudent.objects.update_or_create(
                    parent=parent_profile,
                    student=cd['student'],
                    defaults={
                        'relationship': cd['relationship'],
                        'verified': verified,
                        'verified_by': request.user if verified else None,
                        'verified_at': timezone.now() if verified else None,
                    },
                )
                if verified:
                    notify_user(
                        user,
                        f'Parent Account & Guardian Link Ready ({cd["student"].name})',
                        f'Your {cd["relationship"]} link to {cd["student"].name} ({cd["student"].register_number}) is verified.',
                        notification_type=Notification.TYPE_GUARDIAN,
                        link_url='/portal/parent/',
                    )
                log_audit(
                    request.user,
                    'CREATE_PARENT_GUARDIAN_LINK',
                    f"{user.username} -> {cd['student'].register_number} ({cd['relationship']})",
                    model_name='GuardianStudent',
                    object_id=link.id,
                    request=request,
                )
                messages.success(
                    request,
                    f'Created parent "{cd["full_name"]}" ({user.username}) and linked to {cd["student"].name}.',
                )
                return redirect('parents:guardian_requests')
        elif action == 'link_existing_parent':
            link_existing_form = AdminLinkExistingParentForm(request.POST)
            link_existing_form.fields['student'].queryset = students_qs
            if link_existing_form.is_valid():
                cd = link_existing_form.cleaned_data
                verified = bool(cd.get('verify_immediately'))
                link, created = GuardianStudent.objects.update_or_create(
                    parent=cd['parent'],
                    student=cd['student'],
                    defaults={
                        'relationship': cd['relationship'],
                        'verified': verified,
                        'verified_by': request.user if verified else None,
                        'verified_at': timezone.now() if verified else None,
                    },
                )
                if verified:
                    notify_user(
                        cd['parent'].user,
                        f'Guardian Link Verified for {cd["student"].name}',
                        f'Your {cd["relationship"]} link to {cd["student"].name} ({cd["student"].register_number}) is now active.',
                        notification_type=Notification.TYPE_GUARDIAN,
                        link_url='/portal/parent/',
                    )
                log_audit(
                    request.user,
                    'LINK_EXISTING_GUARDIAN',
                    f"{cd['parent'].user.username} -> {cd['student'].register_number}",
                    model_name='GuardianStudent',
                    object_id=link.id,
                    request=request,
                )
                messages.success(
                    request,
                    f'Linked {cd["parent"]} to {cd["student"].name} ({cd["relationship"]}).',
                )
                return redirect('parents:guardian_requests')

    links = GuardianStudent.objects.filter(student__in=students_qs).select_related(
        'parent__user', 'student', 'verified_by'
    ).order_by('verified', '-created_at')
    return render(
        request,
        'parents/guardian_requests.html',
        {
            'links': links,
            'create_form': create_form,
            'link_existing_form': link_existing_form,
        },
    )


@faculty_or_admin_required
@require_POST
def verify_guardian_link(request, link_id):
    link = get_object_or_404(
        GuardianStudent.objects.filter(student__in=get_accessible_students(request.user)),
        id=link_id,
    )
    action = request.POST.get('decision', 'approve')
    if action == 'approve':
        link.verified = True
        link.verified_by = request.user
        link.verified_at = timezone.now()
        link.save(update_fields=['verified', 'verified_by', 'verified_at'])
        notify_user(
            link.parent.user,
            f'Guardian link verified for {link.student.name}',
            f'Your {link.relationship} link to {link.student.name} ({link.student.register_number}) has been verified.',
            notification_type=Notification.TYPE_GUARDIAN,
            link_url='/portal/parent/',
        )
        log_audit(
            request.user,
            'VERIFY_GUARDIAN',
            f"{link.parent} -> {link.student.register_number}",
            model_name='GuardianStudent',
            object_id=link.id,
            request=request,
        )
        messages.success(request, f'Verified guardian link for {link.student.name}.')
    else:
        link.verified = False
        link.verified_by = None
        link.verified_at = None
        link.save(update_fields=['verified', 'verified_by', 'verified_at'])
        log_audit(
            request.user,
            'REVOKE_GUARDIAN',
            f"{link.parent} -> {link.student.register_number}",
            model_name='GuardianStudent',
            object_id=link.id,
            request=request,
        )
        messages.warning(request, f'Guardian link verification revoked for {link.student.name}.')
    return redirect('parents:guardian_requests')
