from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db.models import Q
from django.shortcuts import redirect

from academics.models import Subject
from students.models import Student

from .models import AcademicAlert, FacultyProfile


GROUP_ADMIN = 'Administrator'
GROUP_FACULTY = 'Faculty'
GROUP_STUDENT = 'Student'
GROUP_PARENT = 'Parent'
GROUP_PLACEMENT = 'Placement Officer'

ALL_ROLE_GROUPS = [
    GROUP_ADMIN,
    GROUP_FACULTY,
    GROUP_STUDENT,
    GROUP_PARENT,
    GROUP_PLACEMENT,
]


def ensure_role_groups():
    """Create canonical Django Groups idempotently."""
    groups = {}
    for name in ALL_ROLE_GROUPS:
        grp, _ = Group.objects.get_or_create(name=name)
        groups[name] = grp
    return groups


def assign_user_role(user, group_name):
    """Assign a user to a canonical Django Group and sync legacy FacultyProfile if applicable."""
    groups = ensure_role_groups()
    grp = groups.get(group_name)
    if grp and not user.groups.filter(id=grp.id).exists():
        user.groups.add(grp)

    if group_name == GROUP_ADMIN:
        if not user.is_staff or not user.is_superuser:
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=['is_staff', 'is_superuser'])
        FacultyProfile.objects.update_or_create(
            user=user,
            defaults={'role': FacultyProfile.ROLE_ADMIN, 'designation': 'System Administrator'},
        )
    elif group_name == GROUP_FACULTY:
        FacultyProfile.objects.get_or_create(
            user=user,
            defaults={'role': FacultyProfile.ROLE_FACULTY, 'designation': 'Assistant Professor'},
        )


def get_or_create_profile(user):
    """
    Preserve FacultyProfile access for Admin/Faculty users without falsely turning
    Student/Parent/Placement-only users into Faculty.
    """
    if not user or not user.is_authenticated:
        return None
    existing = FacultyProfile.objects.filter(user=user).first()
    if existing:
        if user.is_superuser and existing.role != FacultyProfile.ROLE_ADMIN:
            existing.role = FacultyProfile.ROLE_ADMIN
            existing.save(update_fields=['role'])
        return existing

    # Only auto-provision FacultyProfile for superusers, staff, or explicit Admin/Faculty group members
    group_names = set(user.groups.values_list('name', flat=True))
    is_non_faculty_only = bool(group_names & {GROUP_STUDENT, GROUP_PARENT, GROUP_PLACEMENT}) and not (
        group_names & {GROUP_ADMIN, GROUP_FACULTY}
    )
    if is_non_faculty_only and not user.is_superuser and not user.is_staff:
        return None

    profile, _ = FacultyProfile.objects.get_or_create(
        user=user,
        defaults={
            'role': FacultyProfile.ROLE_ADMIN if user.is_superuser else FacultyProfile.ROLE_FACULTY,
            'designation': 'System Administrator' if user.is_superuser else 'Faculty Member',
        },
    )
    return profile


def get_faculty_member(user):
    if not user or not user.is_authenticated:
        return None
    from faculty.models import FacultyMember

    fm = FacultyMember.objects.filter(user=user).first()
    if fm:
        return fm
    if is_faculty_user(user) or is_admin_user(user):
        prof = get_or_create_profile(user)
        fm, _ = FacultyMember.objects.get_or_create(
            user=user,
            defaults={
                'employee_id': prof.employee_id if prof else None,
                'department': prof.department if prof else '',
                'designation': prof.designation if prof else 'Faculty Member',
                'phone': prof.phone if prof else '',
            },
        )
        return fm
    return None


def get_student_for_user(user):
    if not user or not user.is_authenticated:
        return None
    stu = Student.objects.filter(user=user).first()
    if stu:
        return stu
    if user.email and user.groups.filter(name=GROUP_STUDENT).exists():
        stu = Student.objects.filter(email__iexact=user.email, user__isnull=True).first()
        if stu:
            stu.user = user
            stu.save(update_fields=['user'])
            return stu
    return None


def get_parent_for_user(user):
    if not user or not user.is_authenticated:
        return None
    from parents.models import ParentProfile

    pp = ParentProfile.objects.filter(user=user).first()
    if pp:
        return pp
    if user.groups.filter(name=GROUP_PARENT).exists():
        pp, _ = ParentProfile.objects.get_or_create(user=user)
        return pp
    return None


def get_user_roles(user):
    if not user or not user.is_authenticated:
        return []
    roles = list(user.groups.values_list('name', flat=True))
    if user.is_superuser and GROUP_ADMIN not in roles:
        roles.insert(0, GROUP_ADMIN)
    if Student.objects.filter(user=user).exists() and GROUP_STUDENT not in roles:
        roles.append(GROUP_STUDENT)
    from parents.models import ParentProfile
    if ParentProfile.objects.filter(user=user).exists() and GROUP_PARENT not in roles:
        roles.append(GROUP_PARENT)
    from faculty.models import FacultyMember
    if FacultyMember.objects.filter(user=user).exists() and GROUP_FACULTY not in roles and GROUP_ADMIN not in roles:
        roles.append(GROUP_FACULTY)
    if not roles:
        prof = FacultyProfile.objects.filter(user=user).first()
        if prof:
            roles.append(GROUP_ADMIN if prof.is_admin else GROUP_FACULTY)
    return roles


def is_admin_user(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.groups.filter(name=GROUP_ADMIN).exists():
        return True
    prof = FacultyProfile.objects.filter(user=user).first()
    return bool(prof and prof.role == FacultyProfile.ROLE_ADMIN)


def is_faculty_user(user):
    if not user or not user.is_authenticated:
        return False
    if is_admin_user(user) or user.groups.filter(name=GROUP_FACULTY).exists():
        return True
    from faculty.models import FacultyMember
    if FacultyMember.objects.filter(user=user).exists():
        return True
    prof = FacultyProfile.objects.filter(user=user).first()
    return bool(prof and prof.role == FacultyProfile.ROLE_FACULTY)


def is_student_user(user):
    if not user or not user.is_authenticated:
        return False
    return user.groups.filter(name=GROUP_STUDENT).exists() or Student.objects.filter(user=user).exists()


def is_parent_user(user):
    if not user or not user.is_authenticated:
        return False
    from parents.models import ParentProfile
    return user.groups.filter(name=GROUP_PARENT).exists() or ParentProfile.objects.filter(user=user).exists()


def is_placement_officer(user):
    if not user or not user.is_authenticated:
        return False
    if is_admin_user(user) or user.groups.filter(name=GROUP_PLACEMENT).exists():
        return True
    from faculty.models import FacultyMember
    return FacultyMember.objects.filter(user=user, is_placement_coordinator=True).exists()


def get_primary_portal_url(user):
    if not user or not user.is_authenticated:
        return 'accounts:login'
    if is_admin_user(user) or is_faculty_user(user):
        return 'home'
    if is_placement_officer(user):
        return 'placements:officer_portal'
    if is_student_user(user):
        return 'portal_student'
    if is_parent_user(user):
        return 'portal_parent'
    return 'home'


def get_accessible_subjects(user):
    qs = Subject.objects.all().order_by('department', 'year', 'semester', 'subject_code')
    if is_admin_user(user) or is_placement_officer(user):
        return qs
    if is_student_user(user) and not is_faculty_user(user):
        stu = get_student_for_user(user)
        if not stu:
            return qs.none()
        return qs.filter(department=stu.department, year=stu.year, semester=stu.semester)
    if is_parent_user(user) and not is_faculty_user(user):
        wards = get_accessible_students(user)
        if not wards.exists():
            return qs.none()
        q = Q()
        for w in wards:
            q |= Q(department=w.department, year=w.year, semester=w.semester)
        return qs.filter(q).distinct()

    profile = get_or_create_profile(user)
    fm = get_faculty_member(user)
    if not profile and not fm:
        return qs.none()
    assigned_ids = set(profile.assigned_subjects.values_list('id', flat=True)) if profile else set()
    if fm:
        assigned_ids.update(fm.assigned_subjects.values_list('id', flat=True))
    if assigned_ids:
        return qs.filter(id__in=assigned_ids)
    dept = (fm.department if fm and fm.department else (profile.department if profile else ''))
    if dept:
        return qs.filter(department__iexact=dept)
    return qs


def get_accessible_students(user):
    qs = Student.objects.all().order_by('register_number')
    if is_admin_user(user) or is_placement_officer(user):
        return qs
    if is_faculty_user(user):
        profile = get_or_create_profile(user)
        fm = get_faculty_member(user)
        q = Q()
        has_scope = False
        if fm:
            mentee_ids = list(fm.student_assignments.filter(is_active=True).values_list('student_id', flat=True))
            if mentee_ids:
                q |= Q(id__in=mentee_ids)
                has_scope = True
        assigned_subs = []
        if profile:
            assigned_subs.extend(list(profile.assigned_subjects.all()))
        if fm:
            assigned_subs.extend(list(fm.assigned_subjects.all()))
        if assigned_subs:
            for sub in assigned_subs:
                q |= Q(department=sub.department, year=sub.year, semester=sub.semester)
            has_scope = True
        if has_scope:
            return qs.filter(q).distinct()
        dept = (fm.department if fm and fm.department else (profile.department if profile else ''))
        if dept:
            return qs.filter(department__iexact=dept)
        return qs

    if is_student_user(user):
        stu = get_student_for_user(user)
        return qs.filter(id=stu.id) if stu else qs.none()

    if is_parent_user(user):
        pp = get_parent_for_user(user)
        if not pp:
            return qs.none()
        ward_ids = list(pp.ward_links.filter(verified=True).values_list('student_id', flat=True))
        return qs.filter(id__in=ward_ids) if ward_ids else qs.none()

    return qs.none()


def get_accessible_alerts(user):
    qs = AcademicAlert.objects.select_related('student', 'subject').all()
    if is_admin_user(user):
        return qs
    students = get_accessible_students(user)
    return qs.filter(student__in=students)


def admin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_admin_user(request.user):
            messages.error(request, 'Administrator permission is required for this action.')
            return redirect(get_primary_portal_url(request.user))
        return view_func(request, *args, **kwargs)
    return _wrapped


def faculty_or_admin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (is_admin_user(request.user) or is_faculty_user(request.user)):
            messages.error(request, 'Faculty or Administrator permission is required.')
            return redirect(get_primary_portal_url(request.user))
        return view_func(request, *args, **kwargs)
    return _wrapped


def student_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (is_student_user(request.user) or is_admin_user(request.user)):
            messages.error(request, 'Student portal access is required.')
            return redirect(get_primary_portal_url(request.user))
        return view_func(request, *args, **kwargs)
    return _wrapped


def parent_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (is_parent_user(request.user) or is_admin_user(request.user)):
            messages.error(request, 'Parent / Guardian portal access is required.')
            return redirect(get_primary_portal_url(request.user))
        return view_func(request, *args, **kwargs)
    return _wrapped


def placement_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (is_placement_officer(request.user) or is_admin_user(request.user)):
            messages.error(request, 'Placement Officer permission is required.')
            return redirect(get_primary_portal_url(request.user))
        return view_func(request, *args, **kwargs)
    return _wrapped
