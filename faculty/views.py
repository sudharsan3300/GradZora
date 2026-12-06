from django.contrib import messages
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import FacultyProfile
from accounts.permissions import (
    GROUP_FACULTY,
    admin_required,
    assign_user_role,
    faculty_or_admin_required,
    get_accessible_students,
    get_faculty_member,
    is_admin_user,
)
from activities.models import StudentActivity
from audit.services import log_audit
from parents.models import GuardianStudent

from .forms import BulkMenteeAssignmentForm, CreateFacultyWithMenteesForm
from .models import FacultyMember, StudentAssignment


@faculty_or_admin_required
def faculty_portal(request):
    fm = get_faculty_member(request.user)
    students_qs = get_accessible_students(request.user)
    mentees = StudentAssignment.objects.filter(
        faculty=fm, is_active=True
    ).select_related('student') if fm else StudentAssignment.objects.none()

    pending_activities = StudentActivity.objects.filter(
        status=StudentActivity.STATUS_PENDING,
        student__in=students_qs,
    ).select_related('student', 'category').prefetch_related('evidences')[:12]

    pending_guardians = GuardianStudent.objects.filter(
        verified=False,
        student__in=students_qs,
    ).select_related('parent__user', 'student')[:12]

    return render(
        request,
        'faculty/portal.html',
        {
            'faculty_member': fm,
            'mentees': mentees,
            'accessible_count': students_qs.count(),
            'pending_activities': pending_activities,
            'pending_guardians': pending_guardians,
        },
    )


@faculty_or_admin_required
def assignment_list(request):
    fm = get_faculty_member(request.user)
    is_admin = is_admin_user(request.user)
    if is_admin:
        assignments = StudentAssignment.objects.select_related('faculty__user', 'student').all()
    elif fm:
        assignments = StudentAssignment.objects.select_related('faculty__user', 'student').filter(faculty=fm)
    else:
        assignments = StudentAssignment.objects.none()

    assign_form = BulkMenteeAssignmentForm(initial={'faculty': fm} if fm else None)
    if not is_admin and fm:
        assign_form.fields['faculty'].queryset = FacultyMember.objects.filter(id=fm.id)
    create_faculty_form = CreateFacultyWithMenteesForm() if is_admin else None
    active_tab = 'assign'

    if request.method == 'POST':
        action = request.POST.get('action', 'assign_mentees')
        if action == 'create_faculty_mentees':
            if not is_admin:
                messages.error(request, 'Administrator permission is required to create new faculty accounts.')
                return redirect('faculty:assignments')
            active_tab = 'create'
            create_faculty_form = CreateFacultyWithMenteesForm(request.POST)
            if create_faculty_form.is_valid():
                cd = create_faculty_form.cleaned_data
                parts = cd['full_name'].strip().split(' ', 1)
                user = User.objects.create_user(
                    username=cd['username'],
                    email=cd['email'],
                    password=cd['password'],
                    first_name=parts[0],
                    last_name=parts[1] if len(parts) > 1 else '',
                )
                assign_user_role(user, GROUP_FACULTY)
                dept = (cd.get('department') or '').strip()
                desig = (cd.get('designation') or '').strip() or 'Assistant Professor'
                phone = (cd.get('phone') or '').strip()
                emp_id = cd.get('employee_id')

                prof, _ = FacultyProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'role': FacultyProfile.ROLE_FACULTY,
                        'employee_id': emp_id,
                        'department': dept,
                        'designation': desig,
                        'phone': phone,
                    },
                )
                new_fm, _ = FacultyMember.objects.update_or_create(
                    user=user,
                    defaults={
                        'employee_id': emp_id,
                        'department': dept,
                        'designation': desig,
                        'phone': phone,
                    },
                )
                if cd['assigned_subjects']:
                    prof.assigned_subjects.set(cd['assigned_subjects'])
                    new_fm.assigned_subjects.set(cd['assigned_subjects'])

                assigned_cnt = 0
                for stu in cd['mentees']:
                    _, created = StudentAssignment.objects.update_or_create(
                        faculty=new_fm,
                        student=stu,
                        academic_year=cd['academic_year'],
                        defaults={'notes': cd.get('notes') or '', 'is_active': True},
                    )
                    if created:
                        assigned_cnt += 1

                log_audit(
                    request.user,
                    'CREATE_FACULTY_AND_MENTEES',
                    f"{user.username} ({dept}) -> {cd['mentees'].count()} mentee(s)",
                    model_name='FacultyMember',
                    object_id=new_fm.id,
                    request=request,
                )
                messages.success(
                    request,
                    f'Created faculty "{cd["full_name"]}" ({user.username}) and assigned {cd["mentees"].count()} mentee(s).',
                )
                return redirect('faculty:assignments')
        else:
            assign_form = BulkMenteeAssignmentForm(request.POST)
            if not is_admin and fm:
                assign_form.fields['faculty'].queryset = FacultyMember.objects.filter(id=fm.id)
            if assign_form.is_valid():
                cd = assign_form.cleaned_data
                target_faculty = cd['faculty'] if is_admin else fm
                count = 0
                for stu in cd['students']:
                    StudentAssignment.objects.update_or_create(
                        faculty=target_faculty,
                        student=stu,
                        academic_year=cd['academic_year'],
                        defaults={'notes': cd.get('notes') or '', 'is_active': True},
                    )
                    count += 1
                log_audit(
                    request.user,
                    'ASSIGN_MENTEES',
                    f"{target_faculty} -> {count} student(s)",
                    model_name='StudentAssignment',
                    request=request,
                )
                messages.success(request, f'Assigned {count} student(s) to {target_faculty}.')
                return redirect('faculty:assignments')

    return render(
        request,
        'faculty/assignments.html',
        {
            'assignments': assignments,
            'assign_form': assign_form,
            'create_faculty_form': create_faculty_form,
            'active_tab': active_tab,
        },
    )


@admin_required
@require_POST
def assignment_delete(request, assignment_id):
    obj = get_object_or_404(StudentAssignment, id=assignment_id)
    desc = str(obj)
    obj.delete()
    log_audit(request.user, 'DELETE_ASSIGNMENT', desc, model_name='StudentAssignment', object_id=assignment_id, request=request)
    messages.success(request, 'Mentee assignment removed.')
    return redirect('faculty:assignments')
