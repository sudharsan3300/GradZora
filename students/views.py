import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from academics.models import Subject
from accounts.models import AcademicAlert
from accounts.permissions import admin_required, faculty_or_admin_required, get_accessible_students
from attendance.models import AttendanceRecord
from marks.models import COURSE_MARK_LIMITS, Assessment, Marks, StudentComponentMark
from predictions.models import PerformancePrediction

from .forms import StudentForm
from .models import Student


def _compute_grade(total):
    if total >= 90:
        return 'O'
    if total >= 80:
        return 'A+'
    if total >= 70:
        return 'A'
    if total >= 60:
        return 'B+'
    if total >= 50:
        return 'B'
    return 'RA'


@login_required
def student_list(request):
    query = request.GET.get('search', '').strip()
    dept = request.GET.get('department', '').strip()
    year = request.GET.get('year', '').strip()

    base_qs = get_accessible_students(request.user)
    students = base_qs.annotate(
        avg_marks=Avg('marks__total_marks'),
        subjects_recorded=Count('marks', distinct=True),
    )

    if query:
        students = students.filter(
            Q(register_number__icontains=query)
            | Q(name__icontains=query)
            | Q(email__icontains=query)
            | Q(department__icontains=query)
        )
    if dept:
        students = students.filter(department__iexact=dept)
    if year.isdigit():
        students = students.filter(year=int(year))

    # Attach live attendance % and latest risk per student cleanly
    student_rows = []
    for stu in students:
        att_qs = AttendanceRecord.objects.filter(student=stu)
        held = att_qs.count()
        att_pct = (
            round(
                att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
                * 100.0
                / held,
                1,
            )
            if held
            else None
        )
        latest_pred = PerformancePrediction.objects.filter(student=stu).order_by('-prediction_date').first()
        student_rows.append(
            {
                'student': stu,
                'avg_marks': round(float(stu.avg_marks), 1) if stu.avg_marks is not None else None,
                'attendance_pct': att_pct,
                'shortage': att_pct is not None and att_pct < 75.0,
                'latest_risk': latest_pred.risk_level if latest_pred else None,
            }
        )

    departments = base_qs.values_list('department', flat=True).distinct().order_by('department')
    years = base_qs.values_list('year', flat=True).distinct().order_by('year')

    return render(
        request,
        'students/student_list.html',
        {
            'student_rows': student_rows,
            'students': students,
            'query': query,
            'selected_dept': dept,
            'selected_year': year,
            'departments': departments,
            'years': years,
        },
    )


@login_required
def student_detail(request, student_id):
    student = get_object_or_404(get_accessible_students(request.user), id=student_id)

    cohort_subjects = Subject.objects.filter(
        department=student.department,
        year=student.year,
        semester=student.semester,
    ).order_by('subject_code')

    marks_qs = Marks.objects.filter(student=student).select_related('subject').order_by('subject__subject_code')
    marks_by_subject = {m.subject_id: m for m in marks_qs}

    assessments_qs = Assessment.objects.filter(student=student).select_related('subject').order_by('assessment_date', 'id')
    component_marks_qs = StudentComponentMark.objects.filter(student=student).select_related(
        'component', 'component__pattern', 'component__pattern__subject'
    )

    attendance_qs = AttendanceRecord.objects.filter(student=student).select_related('subject').order_by('-date')
    total_held = attendance_qs.count()
    present_count = attendance_qs.filter(status=AttendanceRecord.PRESENT).count()
    od_count = attendance_qs.filter(status=AttendanceRecord.OD).count()
    absent_count = attendance_qs.filter(status=AttendanceRecord.ABSENT).count()
    leave_count = attendance_qs.filter(status=AttendanceRecord.LEAVE).count()
    attended_total = present_count + od_count
    overall_attendance_pct = round((attended_total * 100.0) / total_held, 1) if total_held else None

    # Classes needed to reach 75% or safe margin
    attendance_guidance = 'No attendance sessions recorded yet.'
    if total_held > 0:
        if overall_attendance_pct < 75.0:
            needed = 0
            while ((attended_total + needed) / (total_held + needed)) < 0.75:
                needed += 1
            attendance_guidance = f'Shortage Alert: Attend {needed} consecutive session(s) to reach 75%.'
        else:
            can_miss = 0
            while ((attended_total) / (total_held + can_miss + 1)) >= 0.75:
                can_miss += 1
            attendance_guidance = (
                f'Compliant (>=75%). Can miss up to {can_miss} upcoming session(s) safely.'
                if can_miss > 0
                else 'On the 75% boundary — avoid missing the next session.'
            )

    predictions_qs = PerformancePrediction.objects.filter(student=student).select_related('subject').order_by('-prediction_date')
    latest_pred_by_subject = {}
    for p in predictions_qs:
        if p.subject_id not in latest_pred_by_subject:
            latest_pred_by_subject[p.subject_id] = p

    # Build unified subject breakdown across cohort subjects + any extra marked subjects
    subject_map = {s.id: s for s in cohort_subjects}
    for m in marks_qs:
        subject_map.setdefault(m.subject_id, m.subject)

    subject_breakdown = []
    for sub_id, sub in subject_map.items():
        m = marks_by_subject.get(sub_id)
        limits = COURSE_MARK_LIMITS.get(sub.course_type, {'internal': 40, 'semester': 60})
        sub_att_qs = attendance_qs.filter(subject=sub)
        s_held = sub_att_qs.count()
        s_att = sub_att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
        s_pct = round((s_att * 100.0) / s_held, 1) if s_held else None
        pred = latest_pred_by_subject.get(sub_id)

        subject_breakdown.append(
            {
                'subject': sub,
                'mark': m,
                'internal_max': float(limits['internal']),
                'semester_max': float(limits['semester']),
                'grade': _compute_grade(float(m.total_marks)) if m else '—',
                'att_held': s_held,
                'att_present': s_att,
                'att_pct': s_pct,
                'att_shortage': s_pct is not None and s_pct < 75.0,
                'prediction': pred,
            }
        )

    # Academic summary metrics
    total_marks_values = [float(m.total_marks) for m in marks_qs]
    overall_avg = round(sum(total_marks_values) / len(total_marks_values), 2) if total_marks_values else None
    passed_count = sum(1 for v in total_marks_values if v >= 50)
    failed_count = sum(1 for v in total_marks_values if v < 50)

    # Strengths and Weaknesses analysis
    strengths = []
    weaknesses = []
    if marks_qs.exists():
        sorted_marks = sorted(marks_qs, key=lambda x: float(x.total_marks), reverse=True)
        for m in sorted_marks[:2]:
            if float(m.total_marks) >= 70:
                strengths.append(f'Strong performance in {m.subject.subject_name} ({m.total_marks}/100, Grade {_compute_grade(float(m.total_marks))}).')
        for m in sorted(marks_qs, key=lambda x: float(x.total_marks)):
            if float(m.total_marks) < 60:
                weaknesses.append(f'Needs improvement in {m.subject.subject_name} ({m.total_marks}/100).')

    if overall_attendance_pct is not None:
        if overall_attendance_pct >= 85:
            strengths.append(f'Consistent attendance record at {overall_attendance_pct}% ({attended_total}/{total_held} sessions).')
        elif overall_attendance_pct < 75:
            weaknesses.append(f'Attendance below 75% threshold ({overall_attendance_pct}%). {attendance_guidance}')

    for row in subject_breakdown:
        if row['att_shortage']:
            weaknesses.append(f"Subject attendance shortage in {row['subject'].subject_code} ({row['att_pct']}%).")

    if not strengths and marks_qs.exists():
        best = max(marks_qs, key=lambda x: float(x.total_marks))
        strengths.append(f'Highest current score in {best.subject.subject_name} ({best.total_marks}/100).')

    # Chart payloads
    chart_subject_labels = [row['subject'].subject_code for row in subject_breakdown]
    chart_internal = [float(row['mark'].internal_marks) if row['mark'] else 0 for row in subject_breakdown]
    chart_semester = [float(row['mark'].semester_marks) if row['mark'] else 0 for row in subject_breakdown]
    chart_predicted = [float(row['prediction'].predicted_marks) if row['prediction'] else None for row in subject_breakdown]

    assessment_labels = [f"{a.subject.subject_code}: {a.assessment_name}" for a in assessments_qs]
    assessment_scores = [
        round((float(a.marks_obtained) * 100.0) / float(a.maximum_marks), 1) if a.maximum_marks else 0
        for a in assessments_qs
    ]

    active_alerts = AcademicAlert.objects.filter(student=student, is_resolved=False).order_by('-updated_at')

    return render(
        request,
        'students/student_detail.html',
        {
            'student': student,
            'subject_breakdown': subject_breakdown,
            'marks_qs': marks_qs,
            'assessments_qs': assessments_qs,
            'component_marks_qs': component_marks_qs,
            'attendance_recent': attendance_qs[:20],
            'total_held': total_held,
            'present_count': present_count,
            'od_count': od_count,
            'absent_count': absent_count,
            'leave_count': leave_count,
            'overall_attendance_pct': overall_attendance_pct,
            'attendance_guidance': attendance_guidance,
            'overall_avg': overall_avg,
            'passed_count': passed_count,
            'failed_count': failed_count,
            'strengths': strengths,
            'weaknesses': weaknesses,
            'predictions_qs': predictions_qs[:10],
            'active_alerts': active_alerts,
            'chart_subject_labels': json.dumps(chart_subject_labels),
            'chart_internal': json.dumps(chart_internal),
            'chart_semester': json.dumps(chart_semester),
            'chart_predicted': json.dumps(chart_predicted),
            'assessment_labels': json.dumps(assessment_labels),
            'assessment_scores': json.dumps(assessment_scores),
        },
    )


@faculty_or_admin_required
def add_student(request):
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            stu = form.save()
            messages.success(request, f'Student {stu.name} added successfully.')
            return redirect('student_detail', student_id=stu.id)
    else:
        form = StudentForm()

    return render(request, 'students/add_student.html', {'form': form})


@faculty_or_admin_required
def edit_student(request, student_id):
    student = get_object_or_404(get_accessible_students(request.user), id=student_id)
    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, f'Student {student.name} updated successfully.')
            return redirect('student_detail', student_id=student.id)
    else:
        form = StudentForm(instance=student)

    return render(request, 'students/edit_student.html', {'form': form, 'student': student})


@admin_required
def delete_student(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    if request.method == 'POST':
        name = student.name
        student.delete()
        messages.success(request, f'Student {name} removed.')
        return redirect('student_list')

    return render(request, 'students/delete_student.html', {'student': student})
