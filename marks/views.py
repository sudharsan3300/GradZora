from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import admin_required, faculty_or_admin_required, get_accessible_students, get_accessible_subjects

from .forms import (
    AssessmentComponentForm,
    AssessmentForm,
    AssessmentPatternForm,
    MarksForm,
    StudentComponentMarkForm,
)
from .models import (
    Assessment,
    AssessmentComponent,
    AssessmentPattern,
    Marks,
    StudentComponentMark,
)


# =====================================
# 1. MARKS MANAGEMENT
# =====================================


@login_required
def marks_list(request):
    query = request.GET.get('search', '').strip()
    dept = request.GET.get('department', '').strip()

    allowed_students = get_accessible_students(request.user)
    allowed_subjects = get_accessible_subjects(request.user)

    marks = Marks.objects.select_related('student', 'subject').filter(
        student__in=allowed_students,
        subject__in=allowed_subjects,
    ).order_by('student__register_number', 'subject__subject_code')

    if query:
        marks = marks.filter(
            Q(student__name__icontains=query)
            | Q(student__register_number__icontains=query)
            | Q(subject__subject_name__icontains=query)
            | Q(subject__subject_code__icontains=query)
        )
    if dept:
        marks = marks.filter(student__department__iexact=dept)

    departments = allowed_students.values_list('department', flat=True).distinct().order_by('department')

    return render(
        request,
        'marks/marks_list.html',
        {
            'marks': marks,
            'query': query,
            'selected_dept': dept,
            'departments': departments,
        },
    )


@faculty_or_admin_required
def add_marks(request):
    if request.method == 'POST':
        form = MarksForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Marks saved successfully.')
            return redirect('marks_list')
    else:
        form = MarksForm()

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'marks/marks_add.html', {'form': form})


@faculty_or_admin_required
def edit_marks(request, marks_id):
    mark = get_object_or_404(
        Marks.objects.filter(
            student__in=get_accessible_students(request.user),
            subject__in=get_accessible_subjects(request.user),
        ),
        id=marks_id,
    )
    if request.method == 'POST':
        form = MarksForm(request.POST, instance=mark)
        if form.is_valid():
            form.save()
            messages.success(request, 'Marks updated successfully.')
            return redirect('marks_list')
    else:
        form = MarksForm(instance=mark)

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'marks/marks_edit.html', {'form': form, 'mark': mark})


@admin_required
def delete_marks(request, marks_id):
    mark = get_object_or_404(Marks, id=marks_id)
    if request.method == 'POST':
        mark.delete()
        messages.success(request, 'Marks record deleted.')
        return redirect('marks_list')

    return render(request, 'marks/marks_delete.html', {'mark': mark})


# =====================================
# 2. ASSESSMENT MANAGEMENT
# =====================================


@login_required
def assessment_list(request):
    query = request.GET.get('search', '').strip()
    assessments = Assessment.objects.select_related('student', 'subject').filter(
        student__in=get_accessible_students(request.user),
        subject__in=get_accessible_subjects(request.user),
    ).order_by('-assessment_date')

    if query:
        assessments = assessments.filter(
            Q(student__name__icontains=query)
            | Q(student__register_number__icontains=query)
            | Q(subject__subject_name__icontains=query)
            | Q(assessment_name__icontains=query)
        )

    return render(request, 'marks/assessment_list.html', {'assessments': assessments, 'query': query})


@faculty_or_admin_required
def add_assessment(request):
    if request.method == 'POST':
        form = AssessmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Assessment saved successfully.')
            return redirect('assessment_list')
    else:
        form = AssessmentForm()

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'marks/assessment_add.html', {'form': form})


@faculty_or_admin_required
def edit_assessment(request, assessment_id):
    assessment = get_object_or_404(
        Assessment.objects.filter(
            student__in=get_accessible_students(request.user),
            subject__in=get_accessible_subjects(request.user),
        ),
        id=assessment_id,
    )
    if request.method == 'POST':
        form = AssessmentForm(request.POST, instance=assessment)
        if form.is_valid():
            form.save()
            messages.success(request, 'Assessment updated successfully.')
            return redirect('assessment_list')
    else:
        form = AssessmentForm(instance=assessment)

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'marks/assessment_edit.html', {'form': form, 'assessment': assessment})


@admin_required
def delete_assessment(request, assessment_id):
    assessment = get_object_or_404(Assessment, id=assessment_id)
    if request.method == 'POST':
        assessment.delete()
        messages.success(request, 'Assessment deleted.')
        return redirect('assessment_list')

    return render(request, 'marks/assessment_delete.html', {'assessment': assessment})


# =====================================
# 3. ASSESSMENT PATTERN MANAGEMENT
# =====================================


@login_required
def pattern_list(request):
    patterns = AssessmentPattern.objects.select_related('subject').prefetch_related('components').filter(
        subject__in=get_accessible_subjects(request.user)
    )
    return render(request, 'marks/pattern_list.html', {'patterns': patterns})


@faculty_or_admin_required
def add_pattern(request):
    if request.method == 'POST':
        form = AssessmentPatternForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Assessment pattern created.')
            return redirect('pattern_list')
    else:
        form = AssessmentPatternForm()

    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'marks/pattern_add.html', {'form': form})


# =====================================
# 4. ASSESSMENT COMPONENT MANAGEMENT
# =====================================


@login_required
def component_list(request):
    components = AssessmentComponent.objects.select_related('pattern', 'pattern__subject').filter(
        pattern__subject__in=get_accessible_subjects(request.user)
    )
    return render(request, 'marks/component_list.html', {'components': components})


@faculty_or_admin_required
def add_component(request):
    if request.method == 'POST':
        form = AssessmentComponentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Assessment component added.')
            return redirect('component_list')
    else:
        form = AssessmentComponentForm()

    form.fields['pattern'].queryset = AssessmentPattern.objects.filter(
        subject__in=get_accessible_subjects(request.user)
    )
    return render(request, 'marks/component_add.html', {'form': form})


# =====================================
# 5. STUDENT COMPONENT MARKS
# =====================================


@login_required
def component_marks_list(request):
    query = request.GET.get('search', '').strip()
    records = StudentComponentMark.objects.select_related(
        'student',
        'component',
        'component__pattern',
        'component__pattern__subject',
    ).filter(
        student__in=get_accessible_students(request.user),
        component__pattern__subject__in=get_accessible_subjects(request.user),
    )

    if query:
        records = records.filter(
            Q(student__name__icontains=query)
            | Q(student__register_number__icontains=query)
            | Q(component__component_name__icontains=query)
            | Q(component__pattern__subject__subject_name__icontains=query)
        )

    return render(request, 'marks/component_marks_list.html', {'records': records, 'query': query})


@faculty_or_admin_required
def add_component_marks(request):
    if request.method == 'POST':
        form = StudentComponentMarkForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Component marks saved.')
            return redirect('component_marks_list')
    else:
        form = StudentComponentMarkForm()

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['component'].queryset = AssessmentComponent.objects.filter(
        pattern__subject__in=get_accessible_subjects(request.user)
    )
    return render(request, 'marks/component_marks_add.html', {'form': form})
