import csv
from datetime import datetime
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.permissions import get_accessible_students, get_accessible_subjects
from attendance.models import AttendanceRecord
from marks.models import Assessment, Marks
from predictions.models import PerformancePrediction


def _filter_students_and_marks(request):
    dept = request.GET.get('department', '').strip()
    year = request.GET.get('year', '').strip()
    semester = request.GET.get('semester', '').strip()

    students = get_accessible_students(request.user)
    subjects = get_accessible_subjects(request.user)

    if dept:
        students = students.filter(department__iexact=dept)
        subjects = subjects.filter(department__iexact=dept)
    if year.isdigit():
        students = students.filter(year=int(year))
        subjects = subjects.filter(year=int(year))
    if semester.isdigit():
        students = students.filter(semester=int(semester))
        subjects = subjects.filter(semester=int(semester))

    marks = Marks.objects.select_related('student', 'subject').filter(
        student__in=students,
        subject__in=subjects,
    ).order_by('student__register_number', 'subject__subject_code')

    return students, subjects, marks, {'department': dept, 'year': year, 'semester': semester}


@login_required
def reports_home(request):
    students, subjects, marks, filters = _filter_students_and_marks(request)
    all_students = get_accessible_students(request.user).order_by('register_number')
    departments = all_students.values_list('department', flat=True).distinct().order_by('department')
    years = all_students.values_list('year', flat=True).distinct().order_by('year')
    semesters = all_students.values_list('semester', flat=True).distinct().order_by('semester')

    attendance_count = AttendanceRecord.objects.filter(student__in=students).count()
    prediction_count = PerformancePrediction.objects.filter(student__in=students).count()

    return render(
        request,
        'reports/home.html',
        {
            'students_list': students.order_by('register_number'),
            'departments': departments,
            'years': years,
            'semesters': semesters,
            'filters': filters,
            'student_count': students.count(),
            'marks_count': marks.count(),
            'attendance_count': attendance_count,
            'prediction_count': prediction_count,
        },
    )


@login_required
def export_students_csv(request):
    students, subjects, marks, _ = _filter_students_and_marks(request)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_performance_report.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            'Register Number',
            'Name',
            'Department',
            'Year',
            'Semester',
            'Subject Code',
            'Subject Name',
            'Internal Marks',
            'Semester Marks',
            'Total Marks',
        ]
    )
    for m in marks:
        writer.writerow(
            [
                m.student.register_number,
                m.student.name,
                m.student.department,
                m.student.year,
                m.student.semester,
                m.subject.subject_code,
                m.subject.subject_name,
                m.internal_marks,
                m.semester_marks,
                m.total_marks,
            ]
        )
    return response


@login_required
def export_attendance_csv(request):
    students, _, _, _ = _filter_students_and_marks(request)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="attendance_report.csv"'
    writer = csv.writer(response)
    writer.writerow(['Register Number', 'Student', 'Department', 'Subject', 'Date', 'Status', 'Remarks'])
    rows = AttendanceRecord.objects.select_related('student', 'subject').filter(student__in=students).order_by(
        '-date', 'student__register_number'
    )
    for a in rows:
        writer.writerow(
            [
                a.student.register_number,
                a.student.name,
                a.student.department,
                a.subject.subject_name if a.subject else 'General',
                a.date,
                a.get_status_display(),
                a.remarks,
            ]
        )
    return response


@login_required
def export_predictions_csv(request):
    students, _, _, _ = _filter_students_and_marks(request)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="ai_predictions_report.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            'Register Number',
            'Student',
            'Department',
            'Subject',
            'Internal Used',
            'Predicted Semester',
            'Predicted Total',
            'Attendance %',
            'Status',
            'Risk Level',
            'MAE',
            'RMSE',
            'Date',
        ]
    )
    preds = PerformancePrediction.objects.select_related('student', 'subject').filter(
        student__in=students
    ).order_by('-prediction_date')
    for p in preds:
        writer.writerow(
            [
                p.student.register_number,
                p.student.name,
                p.student.department,
                p.subject.subject_name,
                p.internal_marks_used if p.internal_marks_used is not None else '',
                p.predicted_semester_marks if p.predicted_semester_marks is not None else '',
                p.predicted_marks,
                p.attendance_percentage if p.attendance_percentage is not None else '',
                p.performance_status,
                p.risk_level,
                p.model_mae if p.model_mae is not None else '',
                p.model_rmse if p.model_rmse is not None else '',
                p.prediction_date.strftime('%Y-%m-%d %H:%M'),
            ]
        )
    return response


def _style_excel_sheet(ws, headers):
    header_fill = PatternFill(start_color='1E3A8A', end_color='1E3A8A', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True, size=11)
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='left', vertical='center')


def _autofit_columns(ws):
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val = str(cell.value or '')
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 42)


@login_required
def export_students_xlsx(request):
    students, _, marks, _ = _filter_students_and_marks(request)
    wb = Workbook()

    # Sheet 1: Marks Summary
    ws1 = wb.active
    ws1.title = 'Marks Summary'
    _style_excel_sheet(
        ws1,
        ['Register Number', 'Name', 'Department', 'Year', 'Semester', 'Subject', 'Internal', 'Semester', 'Total'],
    )
    for m in marks:
        ws1.append(
            [
                m.student.register_number,
                m.student.name,
                m.student.department,
                m.student.year,
                m.student.semester,
                m.subject.subject_name,
                float(m.internal_marks),
                float(m.semester_marks),
                float(m.total_marks),
            ]
        )
    _autofit_columns(ws1)

    # Sheet 2: Attendance Analytics
    ws2 = wb.create_sheet('Attendance Analytics')
    _style_excel_sheet(
        ws2,
        ['Register Number', 'Name', 'Department', 'Sessions Held', 'Present / OD', 'Attendance %', 'Status'],
    )
    for stu in students.order_by('register_number'):
        qs = AttendanceRecord.objects.filter(student=stu)
        held = qs.count()
        att = qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
        pct = round((att * 100.0) / held, 1) if held else 0.0
        status = 'No Records' if held == 0 else ('Shortage (<75%)' if pct < 75 else 'Compliant')
        ws2.append([stu.register_number, stu.name, stu.department, held, att, pct, status])
    _autofit_columns(ws2)

    # Sheet 3: AI Predictions
    ws3 = wb.create_sheet('AI Predictions')
    _style_excel_sheet(
        ws3,
        ['Register Number', 'Student', 'Subject', 'Predicted Score', 'Status', 'Risk Level', 'Attendance %', 'Generated On'],
    )
    for p in PerformancePrediction.objects.select_related('student', 'subject').filter(student__in=students)[:500]:
        ws3.append(
            [
                p.student.register_number,
                p.student.name,
                p.subject.subject_name,
                float(p.predicted_marks),
                p.performance_status,
                p.risk_level,
                float(p.attendance_percentage) if p.attendance_percentage is not None else '',
                p.prediction_date.strftime('%Y-%m-%d %H:%M'),
            ]
        )
    _autofit_columns(ws3)

    # Sheet 4: Department Summary
    ws4 = wb.create_sheet('Department Summary')
    _style_excel_sheet(ws4, ['Department', 'Students', 'Marks Entries', 'Average Score', 'High Risk Predictions'])
    dept_names = students.values_list('department', flat=True).distinct().order_by('department')
    for d in dept_names:
        d_students = students.filter(department=d)
        d_marks = Marks.objects.filter(student__in=d_students)
        avg_val = d_marks.aggregate(val=Avg('total_marks'))['val'] or 0
        high_risk = (
            PerformancePrediction.objects.filter(student__in=d_students, risk_level__iexact='High')
            .values('student_id')
            .distinct()
            .count()
        )
        ws4.append([d, d_students.count(), d_marks.count(), round(float(avg_val), 2), high_risk])
    _autofit_columns(ws4)

    output = BytesIO()
    wb.save(output)
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="academic_performance_workbook.xlsx"'
    return response


def _build_pdf_table(data, header_color='#1E3A8A'):
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(header_color)),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#cbd5e1')),
                ('FONTSIZE', (0, 0), (-1, -1), 8.5),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
                ('PADDING', (0, 0), (-1, -1), 6),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]
        )
    )
    return table


@login_required
def export_students_pdf(request):
    _, _, marks, filters = _filter_students_and_marks(request)
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=landscape(A4), topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    subtitle = ParagraphStyle('Sub', parent=styles['Normal'], textColor=colors.HexColor('#475569'), fontSize=9.5)

    filter_desc = ', '.join(f'{k.title()}: {v}' for k, v in filters.items() if v) or 'All Departments & Cohorts'
    elements = [
        Paragraph('Student Performance Marks Report', styles['Title']),
        Paragraph(f'Scope: {filter_desc} | Generated: {datetime.now().strftime("%d %b %Y %H:%M")}', subtitle),
        Spacer(1, 14),
    ]

    data = [['Register No.', 'Student', 'Department', 'Yr/Sem', 'Subject', 'Internal', 'Semester', 'Total']]
    for m in marks:
        data.append(
            [
                m.student.register_number,
                m.student.name,
                m.student.department,
                f'Y{m.student.year}/S{m.student.semester}',
                f'{m.subject.subject_code} - {m.subject.subject_name}',
                str(m.internal_marks),
                str(m.semester_marks),
                str(m.total_marks),
            ]
        )
    if len(data) == 1:
        data.append(['—', 'No marks records match the selected filters', '—', '—', '—', '—', '—', '—'])

    elements.append(_build_pdf_table(data))
    doc.build(elements)
    response = HttpResponse(output.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="student_marks_report.pdf"'
    return response


@login_required
def export_department_pdf(request):
    students, _, marks, filters = _filter_students_and_marks(request)
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    subtitle = ParagraphStyle('Sub', parent=styles['Normal'], textColor=colors.HexColor('#475569'), fontSize=9.5)

    elements = [
        Paragraph('Department Academic Performance & Risk Report', styles['Title']),
        Paragraph(f'Generated: {datetime.now().strftime("%d %b %Y %H:%M")}', subtitle),
        Spacer(1, 14),
    ]

    dept_data = [['Department', 'Students', 'Avg Marks', 'Attendance %', 'Shortages (<75%)', 'High Risk']]
    dept_names = students.values_list('department', flat=True).distinct().order_by('department')
    for d in dept_names:
        d_stu = students.filter(department=d)
        avg_m = Marks.objects.filter(student__in=d_stu).aggregate(val=Avg('total_marks'))['val']
        att_qs = AttendanceRecord.objects.filter(student__in=d_stu)
        held = att_qs.count()
        att_pct = (
            round(att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count() * 100.0 / held, 1)
            if held
            else None
        )
        shortage_cnt = 0
        for s in d_stu:
            sq = AttendanceRecord.objects.filter(student=s)
            sh = sq.count()
            if sh and (sq.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count() * 100.0 / sh) < 75.0:
                shortage_cnt += 1
        high_risk = (
            PerformancePrediction.objects.filter(student__in=d_stu, risk_level__iexact='High')
            .values('student_id')
            .distinct()
            .count()
        )
        dept_data.append(
            [
                d,
                str(d_stu.count()),
                f'{float(avg_m):.1f}' if avg_m is not None else '—',
                f'{att_pct}%' if att_pct is not None else '—',
                str(shortage_cnt),
                str(high_risk),
            ]
        )

    if len(dept_data) == 1:
        dept_data.append(['—', '0', '—', '—', '0', '0'])

    elements.append(Paragraph('1. Department Overview', styles['Heading2']))
    elements.append(Spacer(1, 6))
    elements.append(_build_pdf_table(dept_data))
    elements.append(Spacer(1, 16))

    # Subject-wise summary
    elements.append(Paragraph('2. Subject-wise Average Performance', styles['Heading2']))
    elements.append(Spacer(1, 6))
    sub_data = [['Code', 'Subject', 'Dept', 'Entries', 'Average Marks']]
    sub_stats = (
        marks.values('subject__subject_code', 'subject__subject_name', 'subject__department')
        .annotate(cnt=Count('id'), avg=Avg('total_marks'))
        .order_by('-avg')
    )
    for row in sub_stats:
        sub_data.append(
            [
                row['subject__subject_code'],
                row['subject__subject_name'],
                row['subject__department'],
                str(row['cnt']),
                f"{float(row['avg']):.1f}",
            ]
        )
    if len(sub_data) == 1:
        sub_data.append(['—', 'No subject marks recorded', '—', '0', '—'])
    elements.append(_build_pdf_table(sub_data, header_color='#0F766E'))

    doc.build(elements)
    response = HttpResponse(output.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="department_performance_report.pdf"'
    return response


@login_required
def export_individual_student_pdf(request, student_id):
    student = get_object_or_404(get_accessible_students(request.user), id=student_id)
    marks_qs = Marks.objects.filter(student=student).select_related('subject').order_by('subject__subject_code')
    assessments_qs = Assessment.objects.filter(student=student).select_related('subject').order_by('-assessment_date')[:15]
    att_qs = AttendanceRecord.objects.filter(student=student)
    held = att_qs.count()
    attended = att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
    att_pct = round((attended * 100.0) / held, 1) if held else None
    preds_qs = PerformancePrediction.objects.filter(student=student).select_related('subject').order_by('-prediction_date')[:8]

    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    subtitle = ParagraphStyle('Sub', parent=styles['Normal'], textColor=colors.HexColor('#475569'), fontSize=9.5)

    elements = [
        Paragraph(f'Individual Student Performance Report', styles['Title']),
        Paragraph(
            f'{student.name} ({student.register_number}) | {student.department} - Year {student.year}, Sem {student.semester}, Sec {student.section}',
            subtitle,
        ),
        Paragraph(f'Generated: {datetime.now().strftime("%d %b %Y %H:%M")}', subtitle),
        Spacer(1, 14),
    ]

    avg_score = marks_qs.aggregate(val=Avg('total_marks'))['val']
    summary_data = [
        ['Student Name', student.name, 'Register Number', student.register_number],
        ['Department', student.department, 'Year / Sem / Sec', f'{student.year} / {student.semester} / {student.section}'],
        ['Email', student.email, 'Average Marks', f'{float(avg_score):.1f}/100' if avg_score is not None else 'N/A'],
        [
            'Attendance Rate',
            f'{att_pct}% ({attended}/{held})' if att_pct is not None else 'No Records',
            '75% Compliance',
            'N/A' if att_pct is None else ('Shortage (<75%)' if att_pct < 75 else 'Compliant'),
        ],
    ]
    elements.append(Paragraph('1. Student Profile Summary', styles['Heading2']))
    elements.append(Spacer(1, 6))
    elements.append(_build_pdf_table(summary_data, header_color='#1E293B'))
    elements.append(Spacer(1, 14))

    elements.append(Paragraph('2. Subject-wise Marks Breakdown', styles['Heading2']))
    elements.append(Spacer(1, 6))
    m_data = [['Subject Code', 'Subject Name', 'Course Type', 'Internal', 'Semester', 'Total']]
    for m in marks_qs:
        m_data.append(
            [
                m.subject.subject_code,
                m.subject.subject_name,
                m.subject.get_course_type_display(),
                str(m.internal_marks),
                str(m.semester_marks),
                str(m.total_marks),
            ]
        )
    if len(m_data) == 1:
        m_data.append(['—', 'No marks recorded yet', '—', '—', '—', '—'])
    elements.append(_build_pdf_table(m_data))
    elements.append(Spacer(1, 14))

    elements.append(Paragraph('3. AI Predictions & Recommendations', styles['Heading2']))
    elements.append(Spacer(1, 6))
    p_data = [['Subject', 'Predicted Score', 'Status', 'Risk Level', 'Attendance %']]
    for p in preds_qs:
        p_data.append(
            [
                p.subject.subject_name,
                f'{p.predicted_marks}/100',
                p.performance_status,
                p.risk_level,
                f'{p.attendance_percentage}%' if p.attendance_percentage is not None else '—',
            ]
        )
    if len(p_data) == 1:
        p_data.append(['—', 'No AI predictions generated yet', '—', '—', '—'])
    elements.append(_build_pdf_table(p_data, header_color='#4338CA'))

    if preds_qs and preds_qs[0].recommendations:
        elements.append(Spacer(1, 10))
        elements.append(Paragraph('Latest AI Actionable Recommendations:', styles['Heading3']))
        for rec in preds_qs[0].recommendations:
            elements.append(Paragraph(f'• {rec}', styles['Normal']))

    if assessments_qs:
        elements.append(Spacer(1, 14))
        elements.append(Paragraph('4. Recent Internal Assessments', styles['Heading2']))
        elements.append(Spacer(1, 6))
        a_data = [['Date', 'Subject', 'Type', 'Assessment', 'Score']]
        for a in assessments_qs:
            a_data.append(
                [
                    str(a.assessment_date),
                    a.subject.subject_code,
                    a.get_assessment_type_display(),
                    a.assessment_name,
                    f'{a.marks_obtained} / {a.maximum_marks}',
                ]
            )
        elements.append(_build_pdf_table(a_data, header_color='#0F766E'))

    doc.build(elements)
    response = HttpResponse(output.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{student.register_number}_performance_report.pdf"'
    return response
