from decimal import Decimal

from attendance.models import AttendanceRecord
from predictions.models import PerformancePrediction
from students.models import Student

from .models import AcademicAlert


def sync_academic_alerts():
    """
    Synchronize low-attendance (< 75%) and AI risk alerts directly from real DB records.
    Does not fabricate alerts when no records exist.
    """
    active_attendance_keys = set()

    # 1. Overall & Subject-wise attendance shortage alerts (< 75%)
    for student in Student.objects.all():
        overall_qs = AttendanceRecord.objects.filter(student=student)
        held = overall_qs.count()
        if held > 0:
            attended = overall_qs.filter(
                status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]
            ).count()
            pct = round((attended * 100.0) / held, 2)
            if pct < 75.0:
                active_attendance_keys.add((student.id, None))
                severity = (
                    AcademicAlert.SEVERITY_CRITICAL
                    if pct < 65.0
                    else AcademicAlert.SEVERITY_WARNING
                )
                AcademicAlert.objects.update_or_create(
                    student=student,
                    subject=None,
                    alert_type=AcademicAlert.TYPE_LOW_ATTENDANCE,
                    defaults={
                        'severity': severity,
                        'title': f'Overall Attendance Shortage ({pct:.1f}%)',
                        'message': (
                            f'{student.name} ({student.register_number}) has {pct:.1f}% '
                            f'overall attendance ({attended}/{held} sessions), below the 75% threshold.'
                        ),
                        'metric_value': Decimal(str(pct)),
                        'is_resolved': False,
                    },
                )

        # Subject-wise attendance shortages
        subject_ids = (
            overall_qs.exclude(subject__isnull=True)
            .values_list('subject_id', flat=True)
            .distinct()
        )
        for sub_id in subject_ids:
            sub_qs = overall_qs.filter(subject_id=sub_id)
            s_held = sub_qs.count()
            if s_held > 0:
                s_att = sub_qs.filter(
                    status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]
                ).count()
                s_pct = round((s_att * 100.0) / s_held, 2)
                if s_pct < 75.0:
                    active_attendance_keys.add((student.id, sub_id))
                    sub_obj = sub_qs.first().subject
                    severity = (
                        AcademicAlert.SEVERITY_CRITICAL
                        if s_pct < 65.0
                        else AcademicAlert.SEVERITY_WARNING
                    )
                    AcademicAlert.objects.update_or_create(
                        student=student,
                        subject=sub_obj,
                        alert_type=AcademicAlert.TYPE_LOW_ATTENDANCE,
                        defaults={
                            'severity': severity,
                            'title': f'{sub_obj.subject_code} Attendance Shortage ({s_pct:.1f}%)',
                            'message': (
                                f'{student.name} has {s_pct:.1f}% attendance in '
                                f'{sub_obj.subject_name} ({s_att}/{s_held} sessions).'
                            ),
                            'metric_value': Decimal(str(s_pct)),
                            'is_resolved': False,
                        },
                    )

    # Auto-resolve attendance alerts that recovered >= 75%
    for alert in AcademicAlert.objects.filter(
        alert_type=AcademicAlert.TYPE_LOW_ATTENDANCE,
        is_resolved=False,
    ):
        if (alert.student_id, alert.subject_id) not in active_attendance_keys:
            alert.is_resolved = True
            alert.save(update_fields=['is_resolved'])

    # 2. AI Risk alerts from latest prediction per (student, subject)
    seen_pairs = set()
    for pred in PerformancePrediction.objects.select_related('student', 'subject').order_by('-prediction_date'):
        pair = (pred.student_id, pred.subject_id)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        risk_lower = (pred.risk_level or '').lower()
        if risk_lower == 'high':
            AcademicAlert.objects.update_or_create(
                student=pred.student,
                subject=pred.subject,
                alert_type=AcademicAlert.TYPE_HIGH_RISK,
                defaults={
                    'severity': AcademicAlert.SEVERITY_CRITICAL,
                    'title': f'High Academic Risk in {pred.subject.subject_code}',
                    'message': (
                        f'AI predicts {pred.predicted_marks}/100 ({pred.performance_status}) '
                        f'for {pred.student.name} in {pred.subject.subject_name}. Immediate mentoring advised.'
                    ),
                    'metric_value': pred.predicted_marks,
                    'is_resolved': False,
                },
            )
            # Resolve any previous moderate alert for same pair
            AcademicAlert.objects.filter(
                student=pred.student,
                subject=pred.subject,
                alert_type=AcademicAlert.TYPE_MODERATE_RISK,
                is_resolved=False,
            ).update(is_resolved=True)
        elif risk_lower == 'medium':
            AcademicAlert.objects.update_or_create(
                student=pred.student,
                subject=pred.subject,
                alert_type=AcademicAlert.TYPE_MODERATE_RISK,
                defaults={
                    'severity': AcademicAlert.SEVERITY_WARNING,
                    'title': f'Moderate Risk Watch in {pred.subject.subject_code}',
                    'message': (
                        f'AI predicts {pred.predicted_marks}/100 ({pred.performance_status}) '
                        f'for {pred.student.name} in {pred.subject.subject_name}.'
                    ),
                    'metric_value': pred.predicted_marks,
                    'is_resolved': False,
                },
            )
            AcademicAlert.objects.filter(
                student=pred.student,
                subject=pred.subject,
                alert_type=AcademicAlert.TYPE_HIGH_RISK,
                is_resolved=False,
            ).update(is_resolved=True)
        else:
            AcademicAlert.objects.filter(
                student=pred.student,
                subject=pred.subject,
                alert_type__in=[AcademicAlert.TYPE_HIGH_RISK, AcademicAlert.TYPE_MODERATE_RISK],
                is_resolved=False,
            ).update(is_resolved=True)
