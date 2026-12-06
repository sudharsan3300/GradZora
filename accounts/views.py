from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from audit.services import log_audit
from faculty.models import FacultyMember
from parents.models import GuardianStudent, ParentProfile
from students.models import Student

from .forms import (
    FacultyCreateForm,
    FacultyEditForm,
    InitialAdminSetupForm,
    MyProfileForm,
    ParentSelfRegisterForm,
    StaffSelfRegisterForm,
    StudentSelfRegisterForm,
    StyledAuthenticationForm,
)
from .models import AcademicAlert, FacultyProfile
from .permissions import (
    GROUP_ADMIN,
    GROUP_FACULTY,
    GROUP_PARENT,
    GROUP_PLACEMENT,
    GROUP_STUDENT,
    admin_required,
    assign_user_role,
    ensure_role_groups,
    get_accessible_alerts,
    get_faculty_member,
    get_or_create_profile,
    get_parent_for_user,
    get_primary_portal_url,
    get_student_for_user,
    get_user_roles,
    is_admin_user,
    is_faculty_user,
    is_parent_user,
    is_student_user,
)
from .services import sync_academic_alerts


def login_view(request):
    if request.user.is_authenticated:
        return redirect(get_primary_portal_url(request.user))

    has_users = User.objects.exists()
    if request.method == 'POST':
        form = StyledAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            ensure_role_groups()
            if is_admin_user(user) or is_faculty_user(user):
                get_or_create_profile(user)
                get_faculty_member(user)
            log_audit(user, 'LOGIN', f'User {user.username} signed in', model_name='User', object_id=user.id, request=request)
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}.')
            next_url = request.POST.get('next') or request.GET.get('next')
            return redirect(next_url or get_primary_portal_url(user))
    else:
        form = StyledAuthenticationForm(request)

    return render(
        request,
        'accounts/login.html',
        {
            'form': form,
            'has_users': has_users,
            'next': request.GET.get('next', ''),
        },
    )


def register_view(request):
    """Self-service registration for Students, Parents/Guardians, Faculty, and Placement Officers."""
    if request.user.is_authenticated:
        return redirect(get_primary_portal_url(request.user))

    ensure_role_groups()
    active_tab = request.POST.get('reg_role') or request.GET.get('role') or 'student'
    if active_tab not in ('student', 'parent', 'staff'):
        active_tab = 'student'

    student_form = StudentSelfRegisterForm()
    parent_form = ParentSelfRegisterForm()
    staff_form = StaffSelfRegisterForm()

    if request.method == 'POST':
        if active_tab == 'student':
            student_form = StudentSelfRegisterForm(request.POST)
            if student_form.is_valid():
                cd = student_form.cleaned_data
                parts = cd['full_name'].strip().split(' ', 1)
                user = User.objects.create_user(
                    username=cd['username'],
                    email=cd['email'].strip(),
                    password=cd['password'],
                    first_name=parts[0],
                    last_name=parts[1] if len(parts) > 1 else '',
                )
                assign_user_role(user, GROUP_STUDENT)

                existing_student = Student.objects.filter(
                    register_number__iexact=cd['register_number'].strip()
                ).first()
                if existing_student and existing_student.user_id is None:
                    existing_student.user = user
                    existing_student.save(update_fields=['user'])
                    stu = existing_student
                else:
                    stu = Student.objects.create(
                        user=user,
                        register_number=cd['register_number'].strip(),
                        name=cd['full_name'].strip(),
                        email=cd['email'].strip(),
                        department=cd['department'].strip(),
                        year=cd['year'],
                        semester=cd['semester'],
                        section=cd['section'].strip(),
                    )
                login(request, user)
                log_audit(user, 'REGISTER_STUDENT', f"{stu.register_number} - {stu.name}", model_name='Student', object_id=stu.id, request=request)
                messages.success(request, f'Welcome, {stu.name}! Your Student Portal & Dashboard are ready.')
                return redirect('portal_student')
        elif active_tab == 'staff':
            staff_form = StaffSelfRegisterForm(request.POST)
            if staff_form.is_valid():
                cd = staff_form.cleaned_data
                parts = cd['full_name'].strip().split(' ', 1)
                user = User.objects.create_user(
                    username=cd['username'],
                    email=cd['email'].strip(),
                    password=cd['password'],
                    first_name=parts[0],
                    last_name=parts[1] if len(parts) > 1 else '',
                )
                role_choice = cd['role_type']
                dept = (cd.get('department') or '').strip()
                desig = (cd.get('designation') or '').strip()
                if role_choice == StaffSelfRegisterForm.ROLE_PLACEMENT:
                    assign_user_role(user, GROUP_PLACEMENT)
                    FacultyMember.objects.update_or_create(
                        user=user,
                        defaults={
                            'department': dept or 'Training & Placement',
                            'designation': desig or 'Placement Officer',
                            'is_placement_coordinator': True,
                        },
                    )
                    dest = 'placements:officer_portal'
                else:
                    assign_user_role(user, GROUP_FACULTY)
                    FacultyProfile.objects.update_or_create(
                        user=user,
                        defaults={
                            'role': FacultyProfile.ROLE_FACULTY,
                            'department': dept,
                            'designation': desig or 'Assistant Professor',
                        },
                    )
                    FacultyMember.objects.update_or_create(
                        user=user,
                        defaults={
                            'department': dept,
                            'designation': desig or 'Assistant Professor',
                        },
                    )
                    dest = 'home'
                login(request, user)
                log_audit(user, 'REGISTER_STAFF', f"{user.username} ({role_choice})", model_name='User', object_id=user.id, request=request)
                messages.success(request, f'Welcome, {user.get_full_name() or user.username}! Your {role_choice} Dashboard is ready.')
                return redirect(dest)
        else:
            parent_form = ParentSelfRegisterForm(request.POST)
            if parent_form.is_valid():
                cd = parent_form.cleaned_data
                parts = cd['full_name'].strip().split(' ', 1)
                user = User.objects.create_user(
                    username=cd['username'],
                    email=cd['email'].strip(),
                    password=cd['password'],
                    first_name=parts[0],
                    last_name=parts[1] if len(parts) > 1 else '',
                )
                assign_user_role(user, GROUP_PARENT)
                parent = ParentProfile.objects.create(
                    user=user,
                    phone=cd['phone'].strip(),
                    occupation=(cd.get('occupation') or '').strip(),
                )
                reg = (cd.get('student_register_number') or '').strip()
                if reg:
                    stu = Student.objects.filter(register_number__iexact=reg).first()
                    if stu:
                        GuardianStudent.objects.get_or_create(
                            parent=parent,
                            student=stu,
                            defaults={'relationship': cd['relationship'], 'verified': False},
                        )
                login(request, user)
                log_audit(user, 'REGISTER_PARENT', f"{user.username}", model_name='ParentProfile', object_id=parent.id, request=request)
                messages.success(request, 'Parent/Guardian account created! Faculty/Admin verification will unlock linked ward data.')
                return redirect('portal_parent')

    return render(
        request,
        'accounts/register.html',
        {
            'student_form': student_form,
            'parent_form': parent_form,
            'staff_form': staff_form,
            'active_tab': active_tab,
        },
    )


def setup_initial_admin(request):
    """Allow creating the very first Admin account only when the user table is empty."""
    if User.objects.exists():
        messages.info(request, 'An administrator account already exists. Please sign in.')
        return redirect('accounts:login')

    ensure_role_groups()
    if request.method == 'POST':
        form = InitialAdminSetupForm(request.POST)
        if form.is_valid():
            parts = form.cleaned_data['full_name'].strip().split(' ', 1)
            first_name = parts[0]
            last_name = parts[1] if len(parts) > 1 else ''
            user = User.objects.create_superuser(
                username=form.cleaned_data['username'].strip(),
                email=form.cleaned_data['email'].strip(),
                password=form.cleaned_data['password'],
                first_name=first_name,
                last_name=last_name,
            )
            assign_user_role(user, GROUP_ADMIN)
            dept = form.cleaned_data.get('department') or 'Administration'
            FacultyProfile.objects.update_or_create(
                user=user,
                defaults={'role': FacultyProfile.ROLE_ADMIN, 'department': dept, 'designation': 'System Administrator'},
            )
            FacultyMember.objects.update_or_create(
                user=user,
                defaults={'department': dept, 'designation': 'System Administrator', 'is_placement_coordinator': True},
            )
            login(request, user)
            messages.success(request, 'Initial administrator account created successfully.')
            return redirect('home')
    else:
        form = InitialAdminSetupForm()

    return render(request, 'accounts/setup_admin.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('accounts:login')


@login_required
def my_profile(request):
    user = request.user
    roles = get_user_roles(user)
    profile = get_or_create_profile(user) if (is_admin_user(user) or is_faculty_user(user)) else None
    fm = get_faculty_member(user) if (is_admin_user(user) or is_faculty_user(user)) else None
    parent = get_parent_for_user(user) if is_parent_user(user) else None
    student = get_student_for_user(user) if is_student_user(user) else None

    initial = {
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email,
        'phone': (fm.phone if fm else (profile.phone if profile else (parent.phone if parent else ''))),
        'department': (fm.department if fm else (profile.department if profile else (student.department if student else ''))),
        'designation': (fm.designation if fm else (profile.designation if profile else (parent.occupation if parent else ''))),
    }

    if request.method == 'POST':
        form = MyProfileForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            user.first_name = cd['first_name']
            user.last_name = cd['last_name']
            user.email = cd['email']
            user.save(update_fields=['first_name', 'last_name', 'email'])
            if profile:
                profile.phone = cd['phone']
                profile.department = cd['department']
                profile.designation = cd['designation']
                profile.save()
            if fm:
                fm.phone = cd['phone']
                fm.department = cd['department']
                fm.designation = cd['designation']
                fm.save()
            if parent:
                parent.phone = cd['phone']
                parent.occupation = cd['designation']
                parent.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:my_profile')
    else:
        form = MyProfileForm(initial=initial)

    return render(
        request,
        'accounts/my_profile.html',
        {
            'form': form,
            'profile': profile,
            'roles': roles,
            'student_profile': student,
            'parent_profile': parent,
        },
    )


@admin_required
def faculty_list(request):
    ensure_role_groups()
    for u in User.objects.all():
        if u.is_superuser or u.is_staff:
            get_or_create_profile(u)

    query = request.GET.get('search', '').strip()
    role_filter = request.GET.get('role', '').strip()

    profiles = FacultyProfile.objects.select_related('user').prefetch_related('assigned_subjects').order_by('role', 'user__username')
    if query:
        profiles = profiles.filter(
            Q(user__username__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__email__icontains=query)
            | Q(department__icontains=query)
            | Q(employee_id__icontains=query)
        )
    if role_filter in (FacultyProfile.ROLE_ADMIN, FacultyProfile.ROLE_FACULTY):
        profiles = profiles.filter(role=role_filter)

    all_users = User.objects.prefetch_related('groups').order_by('username')
    if query:
        all_users = all_users.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )

    return render(
        request,
        'accounts/faculty_list.html',
        {
            'profiles': profiles,
            'all_users': all_users,
            'query': query,
            'role_filter': role_filter,
            'total_admins': FacultyProfile.objects.filter(role=FacultyProfile.ROLE_ADMIN).count(),
            'total_faculty': FacultyProfile.objects.filter(role=FacultyProfile.ROLE_FACULTY).count(),
            'total_students_users': Group.objects.filter(name=GROUP_STUDENT).first().user_set.count() if Group.objects.filter(name=GROUP_STUDENT).exists() else 0,
            'total_parent_users': Group.objects.filter(name=GROUP_PARENT).first().user_set.count() if Group.objects.filter(name=GROUP_PARENT).exists() else 0,
            'total_placement_users': Group.objects.filter(name=GROUP_PLACEMENT).first().user_set.count() if Group.objects.filter(name=GROUP_PLACEMENT).exists() else 0,
        },
    )


@admin_required
def faculty_create(request):
    ensure_role_groups()
    if request.method == 'POST':
        form = FacultyCreateForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            role_group = cd['role_group']
            user = User.objects.create_user(
                username=cd['username'],
                email=cd['email'],
                password=cd['password'],
                first_name=cd['first_name'],
                last_name=cd['last_name'],
                is_staff=(role_group == GROUP_ADMIN),
                is_superuser=(role_group == GROUP_ADMIN),
            )
            assign_user_role(user, role_group)

            if role_group in (GROUP_ADMIN, GROUP_FACULTY, GROUP_PLACEMENT):
                if cd.get('is_placement_coordinator'):
                    assign_user_role(user, GROUP_PLACEMENT)
                prof, _ = FacultyProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'role': FacultyProfile.ROLE_ADMIN if role_group == GROUP_ADMIN else FacultyProfile.ROLE_FACULTY,
                        'employee_id': cd['employee_id'],
                        'department': cd['department'].strip(),
                        'designation': cd['designation'].strip() or ('Placement Officer' if role_group == GROUP_PLACEMENT else 'Assistant Professor'),
                        'phone': cd['phone'].strip(),
                    },
                )
                fm, _ = FacultyMember.objects.update_or_create(
                    user=user,
                    defaults={
                        'employee_id': cd['employee_id'],
                        'department': cd['department'].strip(),
                        'designation': prof.designation,
                        'phone': cd['phone'].strip(),
                        'is_placement_coordinator': (role_group == GROUP_PLACEMENT or cd.get('is_placement_coordinator')),
                    },
                )
                if cd['assigned_subjects']:
                    prof.assigned_subjects.set(cd['assigned_subjects'])
                    fm.assigned_subjects.set(cd['assigned_subjects'])
            elif role_group == GROUP_STUDENT and cd.get('linked_student'):
                stu = cd['linked_student']
                stu.user = user
                stu.save(update_fields=['user'])
            elif role_group == GROUP_PARENT:
                ParentProfile.objects.get_or_create(
                    user=user,
                    defaults={'phone': cd['phone'].strip()},
                )

            log_audit(request.user, 'CREATE_USER', f"{user.username} ({role_group})", model_name='User', object_id=user.id, request=request)
            messages.success(request, f'Account created for {user.get_full_name() or user.username} [{role_group}].')
            return redirect('accounts:faculty_list')
    else:
        form = FacultyCreateForm()

    return render(request, 'accounts/faculty_form.html', {'form': form, 'is_edit': False})


@admin_required
def faculty_edit(request, profile_id):
    profile = get_object_or_404(FacultyProfile.objects.select_related('user'), id=profile_id)
    if request.method == 'POST':
        form = FacultyEditForm(request.POST, instance=profile)
        if form.is_valid():
            prof = form.save(commit=False)
            user = prof.user
            user.first_name = form.cleaned_data['first_name']
            user.last_name = form.cleaned_data['last_name']
            user.email = form.cleaned_data['email']
            user.is_active = form.cleaned_data['is_active']
            user.is_staff = (prof.role == FacultyProfile.ROLE_ADMIN)
            user.is_superuser = (prof.role == FacultyProfile.ROLE_ADMIN)
            if form.cleaned_data['new_password']:
                user.set_password(form.cleaned_data['new_password'])
            user.save()
            prof.save()
            form.save_m2m()

            assign_user_role(user, GROUP_ADMIN if prof.role == FacultyProfile.ROLE_ADMIN else GROUP_FACULTY)
            is_po = form.cleaned_data.get('is_placement_coordinator', False)
            fm, _ = FacultyMember.objects.update_or_create(
                user=user,
                defaults={
                    'employee_id': prof.employee_id,
                    'department': prof.department,
                    'designation': prof.designation,
                    'phone': prof.phone,
                    'is_placement_coordinator': is_po,
                },
            )
            fm.assigned_subjects.set(prof.assigned_subjects.all())
            po_grp = Group.objects.filter(name=GROUP_PLACEMENT).first()
            if po_grp:
                if is_po:
                    user.groups.add(po_grp)
                else:
                    user.groups.remove(po_grp)

            log_audit(request.user, 'EDIT_USER', f"{user.username}", model_name='User', object_id=user.id, request=request)
            messages.success(request, f'Updated account for {user.username}.')
            return redirect('accounts:faculty_list')
    else:
        form = FacultyEditForm(instance=profile)

    return render(
        request,
        'accounts/faculty_form.html',
        {'form': form, 'is_edit': True, 'target_profile': profile},
    )


@admin_required
@require_POST
def faculty_toggle_active(request, profile_id):
    profile = get_object_or_404(FacultyProfile.objects.select_related('user'), id=profile_id)
    if profile.user_id == request.user.id:
        messages.warning(request, 'You cannot deactivate your own active session account.')
        return redirect('accounts:faculty_list')
    profile.user.is_active = not profile.user.is_active
    profile.user.save(update_fields=['is_active'])
    state = 'activated' if profile.user.is_active else 'deactivated'
    log_audit(request.user, f'USER_{state.upper()}', profile.user.username, model_name='User', object_id=profile.user_id, request=request)
    messages.success(request, f'Account {profile.user.username} {state}.')
    return redirect('accounts:faculty_list')


@login_required
def alerts_center(request):
    if request.GET.get('sync') == '1':
        sync_academic_alerts()
        messages.success(request, 'Alerts synchronized with latest attendance and AI predictions.')
        return redirect('accounts:alerts_center')

    alert_type = request.GET.get('type', '').strip()
    status_filter = request.GET.get('status', 'active').strip()

    alerts = get_accessible_alerts(request.user)
    if status_filter == 'active':
        alerts = alerts.filter(is_resolved=False)
    elif status_filter == 'resolved':
        alerts = alerts.filter(is_resolved=True)

    if alert_type:
        alerts = alerts.filter(alert_type=alert_type)

    base_qs = get_accessible_alerts(request.user)
    return render(
        request,
        'accounts/alerts_center.html',
        {
            'alerts': alerts,
            'alert_type': alert_type,
            'status_filter': status_filter,
            'active_count': base_qs.filter(is_resolved=False).count(),
            'attendance_alert_count': base_qs.filter(is_resolved=False, alert_type=AcademicAlert.TYPE_LOW_ATTENDANCE).count(),
            'risk_alert_count': base_qs.filter(
                is_resolved=False,
                alert_type__in=[AcademicAlert.TYPE_HIGH_RISK, AcademicAlert.TYPE_MODERATE_RISK],
            ).count(),
        },
    )


@login_required
@require_POST
def mark_alert_read(request, alert_id):
    alert = get_object_or_404(get_accessible_alerts(request.user), id=alert_id)
    alert.is_read = True
    alert.save(update_fields=['is_read'])
    return redirect(request.POST.get('next') or 'accounts:alerts_center')


@login_required
@require_POST
def resolve_alert(request, alert_id):
    alert = get_object_or_404(get_accessible_alerts(request.user), id=alert_id)
    alert.is_resolved = True
    alert.is_read = True
    alert.save(update_fields=['is_resolved', 'is_read'])
    messages.success(request, 'Alert marked as resolved.')
    return redirect(request.POST.get('next') or 'accounts:alerts_center')


@login_required
@require_POST
def mark_all_alerts_read(request):
    get_accessible_alerts(request.user).filter(is_read=False).update(is_read=True)
    messages.success(request, 'All notifications marked as read.')
    return redirect(request.POST.get('next') or 'accounts:alerts_center')
