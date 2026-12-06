from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import admin_required, faculty_or_admin_required, get_accessible_subjects

from .forms import SubjectForm
from .models import Subject


@login_required
def subject_list(request):
    query = request.GET.get('search', '').strip()
    dept = request.GET.get('department', '').strip()
    semester = request.GET.get('semester', '').strip()

    subjects = get_accessible_subjects(request.user).annotate(
        marks_count=Count('marks'),
        avg_marks=Avg('marks__total_marks'),
    )

    if query:
        subjects = subjects.filter(
            Q(subject_code__icontains=query)
            | Q(subject_name__icontains=query)
            | Q(department__icontains=query)
        )
    if dept:
        subjects = subjects.filter(department__iexact=dept)
    if semester.isdigit():
        subjects = subjects.filter(semester=int(semester))

    departments = (
        get_accessible_subjects(request.user)
        .values_list('department', flat=True)
        .distinct()
        .order_by('department')
    )

    return render(
        request,
        'academics/subject_list.html',
        {
            'subjects': subjects,
            'query': query,
            'selected_dept': dept,
            'selected_sem': semester,
            'departments': departments,
        },
    )


@faculty_or_admin_required
def add_subject(request):
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject added successfully.')
            return redirect('subject_list')
    else:
        form = SubjectForm()

    return render(request, 'academics/add_subject.html', {'form': form})


@faculty_or_admin_required
def edit_subject(request, subject_id):
    subject = get_object_or_404(get_accessible_subjects(request.user), id=subject_id)
    if request.method == 'POST':
        form = SubjectForm(request.POST, instance=subject)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject updated successfully.')
            return redirect('subject_list')
    else:
        form = SubjectForm(instance=subject)

    return render(request, 'academics/edit_subject.html', {'form': form, 'subject': subject})


@admin_required
def delete_subject(request, subject_id):
    subject = get_object_or_404(Subject, id=subject_id)
    if request.method == 'POST':
        subject.delete()
        messages.success(request, 'Subject deleted successfully.')
        return redirect('subject_list')

    return render(request, 'academics/delete_subject.html', {'subject': subject})
