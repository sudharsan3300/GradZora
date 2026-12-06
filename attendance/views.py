import calendar
import json
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from academics.models import Subject
from accounts.permissions import admin_required, faculty_or_admin_required, get_accessible_students, get_accessible_subjects
from accounts.services import sync_academic_alerts

from .forms import AttendanceRecordForm
from .models import AttendanceRecord


def _attendance_guidance(attended, held):
    if held == 0:
        return 'No sessions'
    pct = (attended * 100.0) / held
    if pct < 75.0:
        need = 0
        while ((attended + need) / (held + need)) < 0.75:
            need += 1
        return f'Attend {need} more class(es) consecutively'
    can_miss = 0
    while (attended / (held + can_miss + 1)) >= 0.75:
        can_miss += 1
    return f'Safe margin: {can_miss} class(es)' if can_miss > 0 else 'At 75% boundary'


@login_required
def attendance_home(request):
    selected_date = parse_date(request.GET.get('date', '')) or date.today()
    month_param = request.GET.get('month', '')
    if month_param and '-' in month_param:
        try:
            cal_year, cal_month = [int(x) for x in month_param.split('-', 1)]
            if not (1 <= cal_month <= 12):
                raise ValueError
        except ValueError:
            cal_year, cal_month = selected_date.year, selected_date.month
    else:
        cal_year, cal_month = selected_date.year, selected_date.month

    dept_filter = request.GET.get('department', '').strip()
    subject_filter = request.GET.get('subject', '').strip()
    student_filter = request.GET.get('student', '').strip()
    only_shortage = request.GET.get('shortage', '') == '1'

    allowed_students = get_accessible_students(request.user)
    allowed_subjects = get_accessible_subjects(request.user)

    if dept_filter:
        allowed_students = allowed_students.filter(department__iexact=dept_filter)
    if student_filter.isdigit():
        allowed_students = allowed_students.filter(id=int(student_filter))

    base_records = AttendanceRecord.objects.select_related('student', 'subject').filter(
        student__in=allowed_students
    )
    if subject_filter == 'general':
        base_records = base_records.filter(subject__isnull=True)
    elif subject_filter.isdigit():
        base_records = base_records.filter(subject_id=int(subject_filter))

    # Daily register for selected date
    records = base_records.filter(date=selected_date).order_by('student__register_number', 'subject__subject_code')
    counts = {key: records.filter(status=key).count() for key, _ in AttendanceRecord.STATUS_CHOICES}
    total = sum(counts.values())

    # Student-wise summary + 75% threshold
    student_stats = []
    for stu in allowed_students.order_by('register_number'):
        qs = base_records.filter(student=stu)
        held = qs.count()
        present = qs.filter(status=AttendanceRecord.PRESENT).count()
        od = qs.filter(status=AttendanceRecord.OD).count()
        absent = qs.filter(status=AttendanceRecord.ABSENT).count()
        leave = qs.filter(status=AttendanceRecord.LEAVE).count()
        attended = present + od
        pct = round(attended * 100.0 / held, 1) if held else None
        shortage = pct is not None and pct < 75.0
        if only_shortage and not shortage:
            continue
        student_stats.append(
            {
                'student': stu,
                'held': held,
                'present': attended,
                'p_only': present,
                'od': od,
                'absent': absent,
                'leave': leave,
                'percentage': pct,
                'shortage': shortage,
                'guidance': _attendance_guidance(attended, held),
            }
        )

    shortage_count = sum(1 for x in student_stats if x['shortage'])
    total_all = base_records.count()
    attended_all = base_records.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
    overall_rate = round(attended_all * 100.0 / total_all, 1) if total_all else 0.0

    # Monthly attendance calendar & heatmap
    month_records = base_records.filter(date__year=cal_year, date__month=cal_month)
    day_buckets = {}
    for rec in month_records:
        d = rec.date.day
        b = day_buckets.setdefault(d, {'P': 0, 'OD': 0, 'A': 0, 'L': 0, 'total': 0})
        b[rec.status] = b.get(rec.status, 0) + 1
        b['total'] += 1

    cal = calendar.Calendar(firstweekday=0)  # Monday start
    calendar_weeks = []
    for week in cal.monthdatescalendar(cal_year, cal_month):
        row = []
        for day_obj in week:
            in_month = day_obj.month == cal_month
            stats = day_buckets.get(day_obj.day) if in_month else None
            pct = None
            heat_level = 'none'
            if stats and stats['total'] > 0:
                att_d = stats['P'] + stats['OD']
                pct = round((att_d * 100.0) / stats['total'], 0)
                if pct >= 90:
                    heat_level = 'high'
                elif pct >= 75:
                    heat_level = 'good'
                elif pct >= 50:
                    heat_level = 'warn'
                else:
                    heat_level = 'low'
            row.append(
                {
                    'date': day_obj,
                    'day': day_obj.day,
                    'in_month': in_month,
                    'is_selected': day_obj == selected_date,
                    'stats': stats,
                    'pct': pct,
                    'heat_level': heat_level,
                }
            )
        calendar_weeks.append(row)

    # Subject-wise attendance summary + chart
    subject_stats = []
    for sub in allowed_subjects:
        s_qs = AttendanceRecord.objects.filter(subject=sub, student__in=allowed_students)
        s_held = s_qs.count()
        if s_held > 0:
            s_att = s_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
            s_pct = round(s_att * 100.0 / s_held, 1)
            subject_stats.append(
                {
                    'subject': sub,
                    'held': s_held,
                    'attended': s_att,
                    'percentage': s_pct,
                    'shortage': s_pct < 75.0,
                }
            )

    all_departments = (
        get_accessible_students(request.user)
        .values_list('department', flat=True)
        .distinct()
        .order_by('department')
    )

    return render(
        request,
        'attendance/home.html',
        {
            'selected_date': selected_date,
            'cal_month_value': f'{cal_year:04d}-{cal_month:02d}',
            'cal_month_label': f'{calendar.month_name[cal_month]} {cal_year}',
            'calendar_weeks': calendar_weeks,
            'records': records,
            'counts': counts,
            'total': total,
            'overall_rate': overall_rate,
            'student_stats': student_stats,
            'shortage_count': shortage_count,
            'subject_stats': subject_stats,
            'subject_chart_labels': json.dumps([s['subject'].subject_code for s in subject_stats]),
            'subject_chart_values': json.dumps([s['percentage'] for s in subject_stats]),
            'departments': all_departments,
            'subjects': allowed_subjects,
            'all_students': get_accessible_students(request.user).order_by('register_number'),
            'selected_dept': dept_filter,
            'selected_subject': subject_filter,
            'selected_student': student_filter,
            'only_shortage': only_shortage,
        },
    )


@faculty_or_admin_required
def attendance_add(request):
    if request.method == 'POST':
        form = AttendanceRecordForm(request.POST)
        if form.is_valid():
            try:
                form.save()
                sync_academic_alerts()
                messages.success(request, 'Attendance saved successfully.')
                return redirect('attendance_home')
            except Exception:
                form.add_error(None, 'This student already has an attendance entry for this subject and date.')
    else:
        initial_date = parse_date(request.GET.get('date', '')) or date.today()
        initial = {'date': initial_date}
        if request.GET.get('student', '').isdigit():
            initial['student'] = int(request.GET['student'])
        form = AttendanceRecordForm(initial=initial)

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'attendance/add.html', {'form': form})


@faculty_or_admin_required
def attendance_bulk(request):
    selected_date = parse_date(request.POST.get('date') or request.GET.get('date', '')) or date.today()
    dept = (request.POST.get('department') or request.GET.get('department', '')).strip()
    year = (request.POST.get('year') or request.GET.get('year', '')).strip()
    semester = (request.POST.get('semester') or request.GET.get('semester', '')).strip()
    subject_id = (request.POST.get('subject') or request.GET.get('subject', '')).strip()

    students_qs = get_accessible_students(request.user).order_by('register_number')
    subjects_qs = get_accessible_subjects(request.user)

    selected_subject = None
    if subject_id.isdigit():
        selected_subject = subjects_qs.filter(id=int(subject_id)).first()

    if selected_subject:
        students_qs = students_qs.filter(
            department=selected_subject.department,
            year=selected_subject.year,
            semester=selected_subject.semester,
        )
    else:
        if dept:
            students_qs = students_qs.filter(department__iexact=dept)
        if year.isdigit():
            students_qs = students_qs.filter(year=int(year))
        if semester.isdigit():
            students_qs = students_qs.filter(semester=int(semester))

    if request.method == 'POST' and request.POST.get('action') == 'save_bulk':
        saved_count = 0
        for stu in students_qs:
            status_val = request.POST.get(f'status_{stu.id}')
            remarks_val = request.POST.get(f'remarks_{stu.id}', '').strip()
            if status_val in dict(AttendanceRecord.STATUS_CHOICES):
                AttendanceRecord.objects.update_or_create(
                    student=stu,
                    subject=selected_subject,
                    date=selected_date,
                    defaults={
                        'status': status_val,
                        'remarks': remarks_val,
                    },
                )
                saved_count += 1
        sync_academic_alerts()
        messages.success(
            request,
            f'Saved attendance for {saved_count} student(s) on {selected_date.strftime("%d %b %Y")}.',
        )
        return redirect(f"/attendance/?date={selected_date.strftime('%Y-%m-%d')}")

    # Load existing records for pre-filling
    existing_map = {
        rec.student_id: rec
        for rec in AttendanceRecord.objects.filter(
            student__in=students_qs,
            subject=selected_subject,
            date=selected_date,
        )
    }

    student_entries = [
        {
            'student': stu,
            'status': existing_map[stu.id].status if stu.id in existing_map else AttendanceRecord.PRESENT,
            'remarks': existing_map[stu.id].remarks if stu.id in existing_map else '',
        }
        for stu in students_qs
    ]

    departments = (
        get_accessible_students(request.user)
        .values_list('department', flat=True)
        .distinct()
        .order_by('department')
    )

    return render(
        request,
        'attendance/bulk.html',
        {
            'selected_date': selected_date,
            'selected_subject': selected_subject,
            'subject_id': subject_id,
            'selected_dept': dept,
            'selected_year': year,
            'selected_semester': semester,
            'departments': departments,
            'subjects': subjects_qs,
            'student_entries': student_entries,
            'status_choices': AttendanceRecord.STATUS_CHOICES,
        },
    )


@faculty_or_admin_required
def attendance_edit(request, record_id):
    record = get_object_or_404(
        AttendanceRecord.objects.filter(student__in=get_accessible_students(request.user)),
        id=record_id,
    )
    if request.method == 'POST':
        form = AttendanceRecordForm(request.POST, instance=record)
        if form.is_valid():
            form.save()
            sync_academic_alerts()
            messages.success(request, 'Attendance record updated.')
            return redirect(f"/attendance/?date={record.date.strftime('%Y-%m-%d')}")
    else:
        form = AttendanceRecordForm(instance=record)

    form.fields['student'].queryset = get_accessible_students(request.user)
    form.fields['subject'].queryset = get_accessible_subjects(request.user)
    return render(request, 'attendance/add.html', {'form': form, 'is_edit': True, 'record': record})


@admin_required
@require_POST
def attendance_delete(request, record_id):
    record = get_object_or_404(AttendanceRecord, id=record_id)
    rec_date = record.date.strftime('%Y-%m-%d')
    record.delete()
    sync_academic_alerts()
    messages.success(request, 'Attendance record deleted.')
    return redirect(f'/attendance/?date={rec_date}')
