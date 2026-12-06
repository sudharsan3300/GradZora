from decimal import Decimal
import math

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import KFold, LeaveOneOut, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from attendance.models import AttendanceRecord
from marks.models import (
    COURSE_MARK_LIMITS,
    Assessment,
    Marks,
    StudentComponentMark,
)

from .models import PerformancePrediction

FEATURE_NAMES = [
    'Internal Marks %',
    'Assessments %',
    'Attendance %',
    'Prior Subject Avg %',
    'Subject Credits',
    'Semester Level',
    'Lab / Project Course',
]


def get_performance_category(total_marks, attendance_pct=None):
    if total_marks >= 85:
        status, risk = 'Excellent', 'Low'
    elif total_marks >= 70:
        status, risk = 'Good', 'Low'
    elif total_marks >= 50:
        status, risk = 'Average', 'Medium'
    else:
        status, risk = 'At Risk', 'High'

    # Attendance < 65% elevates risk watch even if borderline passing
    if attendance_pct is not None and attendance_pct < 65.0 and risk == 'Low':
        risk = 'Medium'
    return status, risk


def _compute_attendance_pct(student_id, subject_id, all_attendance):
    sub_records = [
        r for r in all_attendance
        if r.student_id == student_id and r.subject_id == subject_id
    ]
    if sub_records:
        attended = sum(
            1 for r in sub_records
            if r.status in (AttendanceRecord.PRESENT, AttendanceRecord.OD)
        )
        return (attended * 100.0) / len(sub_records), True, len(sub_records), attended

    all_records = [r for r in all_attendance if r.student_id == student_id]
    if all_records:
        attended = sum(
            1 for r in all_records
            if r.status in (AttendanceRecord.PRESENT, AttendanceRecord.OD)
        )
        return (attended * 100.0) / len(all_records), False, len(all_records), attended

    return np.nan, False, 0, 0


def _compute_assessment_pct(student_id, subject_id, assessments, component_records):
    comp_obt = 0.0
    comp_max = 0.0
    for rec in component_records:
        if rec.student_id == student_id and rec.component.pattern.subject_id == subject_id:
            comp_obt += float(rec.marks_obtained)
            comp_max += float(rec.component.maximum_marks)

    ass_obt = 0.0
    ass_max = 0.0
    iat1_pct = None
    iat2_pct = None
    for a in assessments:
        if a.student_id == student_id and a.subject_id == subject_id:
            m_obt = float(a.marks_obtained)
            m_max = float(a.maximum_marks)
            ass_obt += m_obt
            ass_max += m_max
            if m_max > 0:
                pct = (m_obt / m_max) * 100.0
                if a.assessment_type == 'IAT1':
                    iat1_pct = pct
                elif a.assessment_type == 'IAT2':
                    iat2_pct = pct

    total_obt = comp_obt + ass_obt
    total_max = comp_max + ass_max
    combined_pct = (total_obt / total_max) * 100.0 if total_max > 0 else np.nan
    return combined_pct, comp_obt, comp_max, ass_obt, ass_max, iat1_pct, iat2_pct


def _compute_prior_student_avg(student_id, exclude_subject_id, valid_marks):
    """Strictly exclude the target subject to prevent target leakage."""
    others = [
        float(m.total_marks)
        for m in valid_marks
        if m.student_id == student_id and m.subject_id != exclude_subject_id and float(m.semester_marks) > 0
    ]
    if others:
        return sum(others) / len(others)
    return np.nan


def _build_feature_row(
    student_id,
    subject,
    internal_marks,
    assessments,
    component_records,
    all_attendance,
    valid_marks,
):
    limits = COURSE_MARK_LIMITS.get(subject.course_type)
    if not limits:
        raise ValueError(f'Unsupported course type: {subject.course_type}')

    internal_max = float(limits['internal'])
    semester_max = float(limits['semester'])
    internal_pct = (float(internal_marks) / internal_max) * 100.0 if internal_max > 0 else 0.0

    assessment_pct, _, _, _, _, iat1_pct, iat2_pct = _compute_assessment_pct(
        student_id, subject.id, assessments, component_records
    )
    attendance_pct, is_sub_att, att_held, att_present = _compute_attendance_pct(
        student_id, subject.id, all_attendance
    )
    prior_avg = _compute_prior_student_avg(student_id, subject.id, valid_marks)
    is_lab_proj = 1.0 if subject.course_type in ('Laboratory', 'Project') else 0.0

    row = [
        internal_pct,
        assessment_pct,
        attendance_pct,
        prior_avg,
        float(subject.credits),
        float(subject.semester),
        is_lab_proj,
    ]
    meta = {
        'internal_pct': internal_pct,
        'internal_max': internal_max,
        'semester_max': semester_max,
        'assessment_pct': None if math.isnan(assessment_pct) else round(assessment_pct, 2),
        'attendance_pct': None if math.isnan(attendance_pct) else round(attendance_pct, 2),
        'is_subject_attendance': is_sub_att,
        'att_held': att_held,
        'att_present': att_present,
        'prior_avg': None if math.isnan(prior_avg) else round(prior_avg, 2),
        'iat1_pct': iat1_pct,
        'iat2_pct': iat2_pct,
    }
    return row, meta


def _load_shared_datasets():
    all_marks = list(Marks.objects.select_related('student', 'subject').all())
    component_records = list(
        StudentComponentMark.objects.select_related(
            'student', 'component', 'component__pattern', 'component__pattern__subject'
        ).all()
    )
    assessments = list(Assessment.objects.select_related('student', 'subject').all())
    all_attendance = list(AttendanceRecord.objects.select_related('student', 'subject').all())
    return all_marks, component_records, assessments, all_attendance


def _build_training_matrix(all_marks, component_records, assessments, all_attendance, exclude_pair=None):
    X_rows = []
    y_sem_pct = []
    y_total_marks = []
    internal_marks_list = []
    semester_max_list = []

    valid_marks = [
        m for m in all_marks
        if m.internal_marks is not None and m.semester_marks is not None and float(m.semester_marks) > 0
    ]

    for record in valid_marks:
        if exclude_pair and (record.student_id, record.subject_id) == exclude_pair:
            continue
        limits = COURSE_MARK_LIMITS.get(record.subject.course_type)
        if not limits or float(limits['semester']) <= 0:
            continue

        row, _ = _build_feature_row(
            record.student_id,
            record.subject,
            float(record.internal_marks),
            assessments,
            component_records,
            all_attendance,
            valid_marks,
        )
        sem_max = float(limits['semester'])
        sem_pct = (float(record.semester_marks) / sem_max) * 100.0
        X_rows.append(row)
        y_sem_pct.append(sem_pct)
        y_total_marks.append(float(record.total_marks))
        internal_marks_list.append(float(record.internal_marks))
        semester_max_list.append(sem_max)

    return (
        np.array(X_rows, dtype=float) if X_rows else np.empty((0, len(FEATURE_NAMES))),
        np.array(y_sem_pct, dtype=float),
        np.array(y_total_marks, dtype=float),
        np.array(internal_marks_list, dtype=float),
        np.array(semester_max_list, dtype=float),
        valid_marks,
    )


def _make_pipeline():
    return Pipeline(
        [
            ('imputer', SimpleImputer(strategy='median', keep_empty_features=True)),
            ('scaler', StandardScaler()),
            ('regressor', LinearRegression()),
        ]
    )


def _cross_validate_metrics(X, y_sem_pct, y_total_marks, internal_marks_arr, semester_max_arr):
    n = len(X)
    if n < 3:
        return None, None, None, 'Insufficient samples for cross-validation'

    cv = LeaveOneOut() if n < 12 else KFold(n_splits=5, shuffle=True, random_state=42)
    pipeline = _make_pipeline()
    oof_sem_pct = cross_val_predict(pipeline, X, y_sem_pct, cv=cv)
    oof_sem_pct = np.clip(oof_sem_pct, 0.0, 100.0)
    oof_total = np.clip(
        internal_marks_arr + (oof_sem_pct / 100.0) * semester_max_arr,
        0.0,
        100.0,
    )

    mae = float(mean_absolute_error(y_total_marks, oof_total))
    rmse = float(root_mean_squared_error(y_total_marks, oof_total))
    r2 = float(r2_score(y_total_marks, oof_total)) if n >= 4 and np.std(y_total_marks) > 0 else 0.0
    cv_name = 'Leave-One-Out CV' if n < 12 else '5-Fold CV'
    return round(mae, 2), round(rmse, 2), round(r2, 4), cv_name


def _generate_recommendations(
    predicted_total,
    predicted_semester,
    internal_marks,
    meta,
    subject,
):
    recs = []
    sem_max = meta['semester_max']
    int_max = meta['internal_max']

    # 1. Attendance guidance
    att_pct = meta['attendance_pct']
    if att_pct is None:
        recs.append('No attendance records found yet; record regular attendance to refine AI predictions.')
    elif att_pct < 75.0:
        held = meta['att_held']
        att = meta['att_present']
        needed = 0
        while held > 0 and ((att + needed) / (held + needed)) < 0.75:
            needed += 1
        recs.append(
            f'Attendance is {att_pct:.1f}% (below 75% threshold). Attend at least {needed} consecutive session(s) to restore eligibility.'
        )
    elif att_pct >= 85.0:
        recs.append(f'Strong attendance ({att_pct:.1f}%) positively supports exam readiness.')

    # 2. Assessment & Internal marks guidance
    if meta['internal_pct'] < 60.0:
        recs.append(
            f'Internal score is {internal_marks:.1f}/{int_max:.0f} ({meta["internal_pct"]:.1f}%). Focus on improving internal tests and assignment submissions.'
        )
    if meta['iat1_pct'] is not None and meta['iat2_pct'] is not None:
        delta = meta['iat2_pct'] - meta['iat1_pct']
        if delta <= -8.0:
            recs.append(
                f'Assessment trend declined from IAT1 ({meta["iat1_pct"]:.1f}%) to IAT2 ({meta["iat2_pct"]:.1f}%). Schedule topic revision immediately.'
            )
        elif delta >= 8.0:
            recs.append(
                f'Positive momentum: improved by +{delta:.1f}% from IAT1 to IAT2.'
            )

    # 3. Target semester exam score required
    need_pass = max(0.0, 50.0 - internal_marks)
    need_good = max(0.0, 70.0 - internal_marks)
    need_exc = max(0.0, 85.0 - internal_marks)

    if predicted_total < 50.0:
        if need_pass <= sem_max:
            recs.append(
                f'High academic risk: Needs at least {need_pass:.1f}/{sem_max:.0f} in the semester exam to reach 50/100 pass mark.'
            )
        else:
            recs.append('Critical risk: Even full semester marks may not reach 50/100; intensive faculty mentoring required.')
    elif predicted_total < 70.0 and need_good <= sem_max:
        recs.append(
            f'Scoring {need_good:.1f}/{sem_max:.0f} in the semester exam will elevate overall grade to Good (70+).'
        )
    elif predicted_total < 85.0 and need_exc <= sem_max:
        recs.append(
            f'On track for Good standing. Scoring {need_exc:.1f}/{sem_max:.0f} in the semester exam unlocks Excellent (85+).'
        )
    else:
        recs.append(
            f'Projected for Excellent performance in {subject.subject_code}. Maintain current study consistency.'
        )

    return recs


def generate_prediction(student, subject, internal_override=None):
    all_marks, component_records, assessments, all_attendance = _load_shared_datasets()

    current_record = next(
        (m for m in all_marks if m.student_id == student.id and m.subject_id == subject.id),
        None,
    )
    limits = COURSE_MARK_LIMITS.get(subject.course_type)
    if not limits:
        raise ValueError(f'Unsupported course type: {subject.course_type}')
    internal_max = float(limits['internal'])
    semester_max = float(limits['semester'])

    # Resolve internal marks without leaking semester marks
    if internal_override is not None:
        internal_marks = float(internal_override)
        internal_source = 'manual form input'
    elif current_record is not None and current_record.internal_marks is not None:
        internal_marks = float(current_record.internal_marks)
        internal_source = 'recorded Marks internal score'
    else:
        ass_pct, comp_obt, comp_max, ass_obt, ass_max, _, _ = _compute_assessment_pct(
            student.id, subject.id, assessments, component_records
        )
        if comp_max > 0:
            internal_marks = round((comp_obt / comp_max) * internal_max, 2)
            internal_source = 'derived from component assessments'
        elif not math.isnan(ass_pct):
            internal_marks = round((ass_pct / 100.0) * internal_max, 2)
            internal_source = 'derived from IAT/non-test assessments'
        else:
            raise ValueError(
                'No internal marks or assessment records found for this student and subject. '
                'Please enter internal marks/assessments first or provide an estimated internal score.'
            )

    if internal_marks < 0 or internal_marks > internal_max:
        raise ValueError(f'Internal marks must be between 0 and {internal_max:.0f} for {subject.get_course_type_display()}.')

    # Build training matrix strictly excluding current (student, subject) pair
    X_train, y_sem_pct, y_total_marks, int_arr, sem_max_arr, valid_marks = _build_training_matrix(
        all_marks,
        component_records,
        assessments,
        all_attendance,
        exclude_pair=(student.id, subject.id),
    )

    if len(X_train) < 3:
        raise ValueError(
            'At least 3 other completed Marks records (with semester marks > 0) are required '
            f'to train and cross-validate the Linear Regression model (currently found {len(X_train)}).'
        )

    # Honest out-of-sample cross-validation evaluation
    mae, rmse, r2, cv_method = _cross_validate_metrics(
        X_train, y_sem_pct, y_total_marks, int_arr, sem_max_arr
    )

    # Fit final pipeline on training set
    pipeline = _make_pipeline()
    pipeline.fit(X_train, y_sem_pct)

    current_row, meta = _build_feature_row(
        student.id,
        subject,
        internal_marks,
        assessments,
        component_records,
        all_attendance,
        valid_marks,
    )
    X_curr = np.array([current_row], dtype=float)
    pred_sem_pct = float(np.clip(pipeline.predict(X_curr)[0], 0.0, 100.0))
    predicted_semester = (pred_sem_pct / 100.0) * semester_max
    predicted_total = max(0.0, min(internal_marks + predicted_semester, 100.0))

    # Explainable AI: standardized feature contributions in mark points
    imputer = pipeline.named_steps['imputer']
    scaler = pipeline.named_steps['scaler']
    regressor = pipeline.named_steps['regressor']
    X_imp = imputer.transform(X_curr)
    X_std = scaler.transform(X_imp)[0]
    contributions = {}
    for idx, fname in enumerate(FEATURE_NAMES):
        pct_contrib = float(regressor.coef_[idx] * X_std[idx])
        mark_contrib = round((pct_contrib / 100.0) * semester_max, 2)
        contributions[fname] = mark_contrib

    # Student's prior average (strictly excluding current subject) or subject cohort mean
    prior_avg = meta['prior_avg']
    if prior_avg is None:
        subject_others = [float(m.total_marks) for m in valid_marks if m.subject_id == subject.id and m.student_id != student.id]
        avg_to_save = sum(subject_others) / len(subject_others) if subject_others else float(np.mean(y_total_marks))
    else:
        avg_to_save = prior_avg

    performance_status, risk_level = get_performance_category(predicted_total, meta['attendance_pct'])
    recommendations = _generate_recommendations(
        predicted_total, predicted_semester, internal_marks, meta, subject
    )

    notes = (
        f'Trained on {len(X_train)} historical completed marks records using {cv_method} '
        f'(Pipeline: Median Imputer + StandardScaler + LinearRegression). '
        f'Internal score ({internal_marks:.1f}/{internal_max:.0f}) obtained from {internal_source}.'
    )

    prediction = PerformancePrediction.objects.create(
        student=student,
        subject=subject,
        average_marks=Decimal(str(round(avg_to_save, 2))),
        predicted_marks=Decimal(str(round(predicted_total, 2))),
        performance_status=performance_status,
        risk_level=risk_level,
        predicted_semester_marks=Decimal(str(round(predicted_semester, 2))),
        internal_marks_used=Decimal(str(round(internal_marks, 2))),
        attendance_percentage=(
            Decimal(str(round(meta['attendance_pct'], 2)))
            if meta['attendance_pct'] is not None
            else None
        ),
        assessment_percentage=(
            Decimal(str(round(meta['assessment_pct'], 2)))
            if meta['assessment_pct'] is not None
            else None
        ),
        model_mae=Decimal(str(mae)) if mae is not None else None,
        model_rmse=Decimal(str(rmse)) if rmse is not None else None,
        model_r2=Decimal(str(r2)) if r2 is not None else None,
        training_samples=len(X_train),
        feature_contributions=contributions,
        recommendations=recommendations,
        model_notes=notes,
    )
    return prediction


def get_model_diagnostics():
    """Return live out-of-sample model diagnostics and feature weights without writing predictions."""
    all_marks, component_records, assessments, all_attendance = _load_shared_datasets()
    X, y_sem_pct, y_total_marks, int_arr, sem_max_arr, _ = _build_training_matrix(
        all_marks, component_records, assessments, all_attendance
    )
    n = len(X)
    if n < 3:
        return {
            'ready': False,
            'samples': n,
            'mae': None,
            'rmse': None,
            'r2': None,
            'cv_method': 'Needs >= 3 completed Marks records',
            'feature_weights': [],
        }

    mae, rmse, r2, cv_method = _cross_validate_metrics(X, y_sem_pct, y_total_marks, int_arr, sem_max_arr)
    pipeline = _make_pipeline()
    pipeline.fit(X, y_sem_pct)
    coefs = pipeline.named_steps['regressor'].coef_
    weights = [
        {'name': FEATURE_NAMES[i], 'weight': round(float(coefs[i]), 3)}
        for i in range(len(FEATURE_NAMES))
    ]
    weights.sort(key=lambda w: abs(w['weight']), reverse=True)

    return {
        'ready': True,
        'samples': n,
        'mae': mae,
        'rmse': rmse,
        'r2': r2,
        'cv_method': cv_method,
        'feature_weights': weights,
    }


def run_batch_predictions(students_qs, subjects_qs):
    """Run AI predictions for all matching (student, subject) pairs that have internal or assessment data."""
    created = []
    skipped = 0
    subjects_list = list(subjects_qs)
    for student in students_qs:
        matching_subs = [
            s for s in subjects_list
            if (s.department, s.year, s.semester) == (student.department, student.year, student.semester)
        ]
        for subject in matching_subs:
            try:
                pred = generate_prediction(student, subject)
                created.append(pred)
            except ValueError:
                skipped += 1
    return created, skipped
