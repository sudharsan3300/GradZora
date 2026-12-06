import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import faculty_or_admin_required, get_accessible_students, get_accessible_subjects
from accounts.services import sync_academic_alerts

from .forms import PredictionForm
from .ml_model import generate_prediction, get_model_diagnostics, run_batch_predictions
from .models import PerformancePrediction


def _scoped_form(request, data=None):
    form = PredictionForm(data) if data is not None else PredictionForm()
    form.fields['student'].queryset = get_accessible_students(request.user).order_by('register_number', 'name')
    form.fields['subject'].queryset = get_accessible_subjects(request.user).order_by('department', 'subject_code')
    return form


@login_required
def prediction_home(request):
    allowed_students = get_accessible_students(request.user)
    allowed_subjects = get_accessible_subjects(request.user)

    predictions = PerformancePrediction.objects.select_related('student', 'subject').filter(
        student__in=allowed_students,
        subject__in=allowed_subjects,
    )

    risk_filter = request.GET.get('risk', '').strip()
    if risk_filter in ('High', 'Medium', 'Low'):
        predictions = predictions.filter(risk_level=risk_filter)

    diagnostics = get_model_diagnostics()

    initial = {}
    if request.GET.get('student', '').isdigit():
        initial['student'] = int(request.GET['student'])
    if request.GET.get('subject', '').isdigit():
        initial['subject'] = int(request.GET['subject'])

    form = _scoped_form(request)
    if initial:
        form.initial.update(initial)

    # Trend chart data for recent predictions
    latest_list = list(predictions[:25])
    risk_counts = {
        'Low': PerformancePrediction.objects.filter(student__in=allowed_students, risk_level='Low').count(),
        'Medium': PerformancePrediction.objects.filter(student__in=allowed_students, risk_level='Medium').count(),
        'High': PerformancePrediction.objects.filter(student__in=allowed_students, risk_level='High').count(),
    }

    return render(
        request,
        'predictions/prediction_form.html',
        {
            'form': form,
            'predictions': latest_list,
            'diagnostics': diagnostics,
            'risk_filter': risk_filter,
            'risk_counts_json': json.dumps([risk_counts['Low'], risk_counts['Medium'], risk_counts['High']]),
            'weights_labels_json': json.dumps([w['name'] for w in diagnostics['feature_weights']]),
            'weights_values_json': json.dumps([w['weight'] for w in diagnostics['feature_weights']]),
        },
    )


@faculty_or_admin_required
def generate_student_prediction(request):
    if request.method == 'POST':
        form = _scoped_form(request, request.POST)
        if form.is_valid():
            student = form.cleaned_data['student']
            subject = form.cleaned_data['subject']
            internal_override = form.cleaned_data.get('internal_override')
            try:
                prediction = generate_prediction(student, subject, internal_override=internal_override)
                sync_academic_alerts()
                return redirect('predictions:prediction_detail', prediction_id=prediction.id)
            except ValueError as error:
                messages.error(request, str(error))
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
    else:
        form = _scoped_form(request)

    allowed_students = get_accessible_students(request.user)
    allowed_subjects = get_accessible_subjects(request.user)
    predictions = PerformancePrediction.objects.select_related('student', 'subject').filter(
        student__in=allowed_students,
        subject__in=allowed_subjects,
    )[:25]
    diagnostics = get_model_diagnostics()
    return render(
        request,
        'predictions/prediction_form.html',
        {
            'form': form,
            'predictions': predictions,
            'diagnostics': diagnostics,
            'risk_counts_json': json.dumps([0, 0, 0]),
            'weights_labels_json': json.dumps([w['name'] for w in diagnostics['feature_weights']]),
            'weights_values_json': json.dumps([w['weight'] for w in diagnostics['feature_weights']]),
        },
    )


@login_required
def prediction_detail(request, prediction_id):
    prediction = get_object_or_404(
        PerformancePrediction.objects.select_related('student', 'subject').filter(
            student__in=get_accessible_students(request.user)
        ),
        id=prediction_id,
    )
    contrib = prediction.feature_contributions or {}
    contrib_labels = list(contrib.keys())
    contrib_values = [float(v) for v in contrib.values()]

    return render(
        request,
        'predictions/prediction_result.html',
        {
            'prediction': prediction,
            'contrib_items': list(contrib.items()),
            'contrib_labels_json': json.dumps(contrib_labels),
            'contrib_values_json': json.dumps(contrib_values),
        },
    )


@faculty_or_admin_required
@require_POST
def batch_predict(request):
    students_qs = get_accessible_students(request.user)
    subjects_qs = get_accessible_subjects(request.user)
    created, skipped = run_batch_predictions(students_qs, subjects_qs)
    sync_academic_alerts()
    if created:
        messages.success(
            request,
            f'Batch AI scan complete: generated {len(created)} prediction(s) ({skipped} skipped due to missing internal marks).',
        )
    else:
        messages.warning(
            request,
            'No batch predictions could be generated. Ensure at least 3 completed Marks records exist for training and students have internal/assessment marks.',
        )
    return redirect('predictions:prediction_home')
