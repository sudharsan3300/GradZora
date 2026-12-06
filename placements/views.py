from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import (
    get_student_for_user,
    is_admin_user,
    is_placement_officer,
    placement_required,
    student_required,
)
from audit.services import log_audit
from career_guidance.seed_catalog import ensure_curated_catalog
from marks.models import Marks
from notifications.models import Notification
from notifications.services import notify_student_and_guardians, notify_user
from skills.models import StudentSkill
from students.models import Student

from .forms import CompanyForm, InternshipForm, InterviewForm, JobOpportunityForm, OfferForm
from .models import (
    Application,
    Company,
    Internship,
    Interview,
    JobOpportunity,
    Offer,
    OpportunitySkill,
)


def _compute_opportunity_match(opp_skills, student_verified_skill_ids, student_all_skill_ids):
    req_ids = [os.skill_id for os in opp_skills]
    if not req_ids:
        return None
    verified_hits = sum(1 for sid in req_ids if sid in student_verified_skill_ids)
    total_hits = sum(1 for sid in req_ids if sid in student_all_skill_ids)
    score = round(((verified_hits * 1.0 + (total_hits - verified_hits) * 0.5) / len(req_ids)) * 100)
    return score


@login_required
def placement_board(request):
    ensure_curated_catalog()
    own_student = get_student_for_user(request.user)
    is_officer = is_placement_officer(request.user) or is_admin_user(request.user)
    query = request.GET.get('search', '').strip()
    kind_filter = request.GET.get('kind', 'all').strip()

    internships = Internship.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')
    jobs = JobOpportunity.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')

    if query:
        internships = internships.filter(
            Q(role__icontains=query) | Q(company__name__icontains=query) | Q(description__icontains=query)
        )
        jobs = jobs.filter(
            Q(job_role__icontains=query) | Q(company__name__icontains=query) | Q(description__icontains=query)
        )

    verified_ids = set()
    all_skill_ids = set()
    app_by_intern = {}
    app_by_job = {}
    student_avg = None

    if own_student:
        for ss in StudentSkill.objects.filter(student=own_student):
            all_skill_ids.add(ss.skill_id)
            if ss.verified or ss.source_type != StudentSkill.SOURCE_SELF:
                verified_ids.add(ss.skill_id)
        for app in Application.objects.filter(student=own_student):
            if app.internship_id:
                app_by_intern[app.internship_id] = app
            if app.job_opportunity_id:
                app_by_job[app.job_opportunity_id] = app
        avg_val = Marks.objects.filter(student=own_student).aggregate(v=Avg('total_marks'))['v']
        student_avg = round(float(avg_val), 1) if avg_val is not None else None

    internship_cards = []
    if kind_filter in ('all', 'internship'):
        for item in internships:
            req_skills = list(item.required_skills.all())
            internship_cards.append(
                {
                    'obj': item,
                    'req_skills': req_skills,
                    'match_pct': _compute_opportunity_match(req_skills, verified_ids, all_skill_ids) if own_student else None,
                    'application': app_by_intern.get(item.id),
                    'eligible': (student_avg is None or student_avg >= float(item.min_marks_pct)) if own_student else True,
                }
            )

    job_cards = []
    if kind_filter in ('all', 'job'):
        for item in jobs:
            req_skills = list(item.required_skills.all())
            job_cards.append(
                {
                    'obj': item,
                    'req_skills': req_skills,
                    'match_pct': _compute_opportunity_match(req_skills, verified_ids, all_skill_ids) if own_student else None,
                    'application': app_by_job.get(item.id),
                    'eligible': (student_avg is None or student_avg >= float(item.min_marks_pct)) if own_student else True,
                }
            )

    return render(
        request,
        'placements/board.html',
        {
            'internship_cards': internship_cards,
            'job_cards': job_cards,
            'own_student': own_student,
            'is_officer': is_officer,
            'query': query,
            'kind_filter': kind_filter,
            'student_avg': student_avg,
        },
    )


@student_required
@require_POST
def apply_opportunity(request):
    student = get_student_for_user(request.user)
    if not student:
        messages.error(request, 'Student profile required to apply.')
        return redirect('placements:board')

    kind = request.POST.get('kind', '')
    opp_id = request.POST.get('opportunity_id', '')
    action = request.POST.get('action', 'apply')
    cover_note = request.POST.get('cover_note', '').strip()

    internship = get_object_or_404(Internship, id=int(opp_id)) if (kind == 'internship' and opp_id.isdigit()) else None
    job = get_object_or_404(JobOpportunity, id=int(opp_id)) if (kind == 'job' and opp_id.isdigit()) else None
    target = internship or job
    if not target:
        messages.error(request, 'Invalid opportunity selected.')
        return redirect('placements:board')

    if target.is_expired and action == 'apply':
        messages.error(request, 'This opportunity deadline has expired.')
        return redirect('placements:board')

    lookup = {'student': student, 'internship': internship} if internship else {'student': student, 'job_opportunity': job}
    app, created = Application.objects.get_or_create(
        **lookup,
        defaults={
            'status': Application.STATUS_SAVED if action == 'save' else Application.STATUS_APPLIED,
            'cover_note': cover_note,
        },
    )

    if not created:
        if action == 'withdraw':
            app.status = Application.STATUS_WITHDRAWN
            app.save(update_fields=['status', 'updated_at'])
            messages.info(request, f'Withdrew application for {app.opportunity_title}.')
        elif action == 'apply' and app.status in (Application.STATUS_SAVED, Application.STATUS_WITHDRAWN):
            app.status = Application.STATUS_APPLIED
            if cover_note:
                app.cover_note = cover_note
            app.save(update_fields=['status', 'cover_note', 'updated_at'])
            messages.success(request, f'Applied to {app.opportunity_title}!')
        elif action == 'save':
            messages.info(request, 'Opportunity is already in your tracker.')
    else:
        label = 'Saved' if app.status == Application.STATUS_SAVED else 'Submitted application for'
        messages.success(request, f'{label} {app.opportunity_title}.')

    log_audit(
        request.user,
        f'PLACEMENT_{action.upper()}',
        f"{student.register_number} -> {app.opportunity_title}",
        model_name='Application',
        object_id=app.id,
        request=request,
    )
    return redirect(request.POST.get('next') or 'placements:my_applications')


@student_required
def my_applications(request):
    student = get_student_for_user(request.user)
    if not student:
        messages.info(request, 'No student profile linked to your account.')
        return redirect('placements:board')

    applications = Application.objects.filter(student=student).select_related(
        'internship__company', 'job_opportunity__company'
    ).prefetch_related('interviews')
    offers = Offer.objects.filter(student=student).select_related('company', 'application')

    return render(
        request,
        'placements/my_applications.html',
        {
            'student': student,
            'applications': applications,
            'offers': offers,
        },
    )


@student_required
@require_POST
def respond_offer(request, offer_id):
    student = get_student_for_user(request.user)
    offer = get_object_or_404(Offer, id=offer_id, student=student)
    decision = request.POST.get('decision', '')
    if decision in ('Accepted', 'Declined'):
        offer.status = decision
        offer.save(update_fields=['status'])
        log_audit(
            request.user,
            f'OFFER_{decision.upper()}',
            f"{student.register_number} -> {offer.company.name}",
            model_name='Offer',
            object_id=offer.id,
            request=request,
        )
        messages.success(request, f'Offer from {offer.company.name} marked as {decision}.')
    return redirect('placements:my_applications')


@placement_required
def officer_portal(request):
    ensure_curated_catalog()
    companies = Company.objects.all()
    internships = Internship.objects.select_related('company').prefetch_related('required_skills__skill')
    jobs = JobOpportunity.objects.select_related('company').prefetch_related('required_skills__skill')
    applications = Application.objects.select_related(
        'student', 'internship__company', 'job_opportunity__company'
    ).prefetch_related('interviews')[:40]
    offers = Offer.objects.select_related('student', 'company')[:20]

    return render(
        request,
        'placements/officer_portal.html',
        {
            'companies_count': companies.count(),
            'active_internships_count': sum(1 for i in internships if i.is_active and not i.is_expired),
            'active_jobs_count': sum(1 for j in jobs if j.is_active and not j.is_expired),
            'applications_count': Application.objects.exclude(status__in=[Application.STATUS_SAVED, Application.STATUS_WITHDRAWN]).count(),
            'offers_count': Offer.objects.count(),
            'companies': companies[:12],
            'internships': internships[:12],
            'jobs': jobs[:12],
            'applications': applications,
            'offers': offers,
            'status_choices': Application.STATUS_CHOICES,
        },
    )


@placement_required
def manage_companies(request):
    if request.method == 'POST':
        form = CompanyForm(request.POST)
        if form.is_valid():
            c = form.save()
            log_audit(request.user, 'CREATE_COMPANY', c.name, model_name='Company', object_id=c.id, request=request)
            messages.success(request, f'Company "{c.name}" added.')
            return redirect('placements:companies')
    else:
        form = CompanyForm()

    return render(
        request,
        'placements/companies.html',
        {
            'companies': Company.objects.all(),
            'form': form,
        },
    )


@placement_required
def add_internship(request):
    ensure_curated_catalog()
    if request.method == 'POST':
        form = InternshipForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.save()
            for sk in form.cleaned_data['skills']:
                OpportunitySkill.objects.create(internship=obj, skill=sk, importance='Required')
            log_audit(request.user, 'CREATE_INTERNSHIP', str(obj), model_name='Internship', object_id=obj.id, request=request)
            messages.success(request, f'Internship "{obj.role}" published.')
            return redirect('placements:officer_portal')
    else:
        form = InternshipForm()
    return render(request, 'placements/opportunity_form.html', {'form': form, 'title': 'Post New Internship'})


@placement_required
def add_job(request):
    ensure_curated_catalog()
    if request.method == 'POST':
        form = JobOpportunityForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.save()
            for sk in form.cleaned_data['skills']:
                OpportunitySkill.objects.create(job_opportunity=obj, skill=sk, importance='Required')
            log_audit(request.user, 'CREATE_JOB', str(obj), model_name='JobOpportunity', object_id=obj.id, request=request)
            messages.success(request, f'Job opportunity "{obj.job_role}" published.')
            return redirect('placements:officer_portal')
    else:
        form = JobOpportunityForm()
    return render(request, 'placements/opportunity_form.html', {'form': form, 'title': 'Post New Job Opportunity'})


@placement_required
def manage_application(request, app_id):
    app = get_object_or_404(
        Application.objects.select_related('student', 'internship__company', 'job_opportunity__company'),
        id=app_id,
    )
    interview_form = InterviewForm()
    offer_form = OfferForm(
        initial={
            'offer_type': 'Internship' if app.internship else 'Full-Time',
            'role_title': app.internship.role if app.internship else (app.job_opportunity.job_role if app.job_opportunity else ''),
            'package_details': app.internship.stipend if app.internship else (app.job_opportunity.package if app.job_opportunity else ''),
        }
    )

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'update_status':
            new_status = request.POST.get('status', '')
            if new_status in dict(Application.STATUS_CHOICES):
                app.status = new_status
                app.save(update_fields=['status', 'updated_at'])
                notify_student_and_guardians(
                    app.student,
                    f'Placement Status Updated: {new_status}',
                    f'Application for {app.opportunity_title} moved to "{new_status}".',
                    notification_type=Notification.TYPE_PLACEMENT,
                    link_url='/placements/my-applications/',
                )
                log_audit(request.user, 'UPDATE_APPLICATION_STATUS', f"{app} -> {new_status}", model_name='Application', object_id=app.id, request=request)
                messages.success(request, f'Application status updated to {new_status}.')
                return redirect('placements:manage_application', app_id=app.id)
        elif action == 'schedule_interview':
            interview_form = InterviewForm(request.POST)
            if interview_form.is_valid():
                iv = interview_form.save(commit=False)
                iv.application = app
                iv.save()
                if app.status in (Application.STATUS_APPLIED, Application.STATUS_SHORTLISTED):
                    app.status = Application.STATUS_INTERVIEW
                    app.save(update_fields=['status', 'updated_at'])
                if getattr(app.student, 'user_id', None):
                    notify_user(
                        app.student.user,
                        f'Interview Scheduled: {app.opportunity_title}',
                        f'{iv.round} scheduled on {iv.date:%d %b %Y %H:%M} ({iv.mode}).',
                        notification_type=Notification.TYPE_PLACEMENT,
                        link_url='/placements/my-applications/',
                    )
                log_audit(request.user, 'SCHEDULE_INTERVIEW', f"{app.student.register_number} - {iv.round}", model_name='Interview', object_id=iv.id, request=request)
                messages.success(request, 'Interview round saved.')
                return redirect('placements:manage_application', app_id=app.id)
        elif action == 'issue_offer':
            offer_form = OfferForm(request.POST)
            if offer_form.is_valid():
                off = offer_form.save(commit=False)
                off.student = app.student
                off.company = app.company
                off.application = app
                off.save()
                app.status = Application.STATUS_SELECTED
                app.save(update_fields=['status', 'updated_at'])
                notify_student_and_guardians(
                    app.student,
                    f'Placement Offer Issued: {app.company.name}',
                    f'Congratulations! {app.company.name} issued a {off.offer_type} offer ({off.role_title}).',
                    notification_type=Notification.TYPE_PLACEMENT,
                    link_url='/placements/my-applications/',
                )
                log_audit(request.user, 'ISSUE_OFFER', f"{app.student.register_number} - {app.company.name}", model_name='Offer', object_id=off.id, request=request)
                messages.success(request, 'Offer issued and application marked as Selected.')
                return redirect('placements:manage_application', app_id=app.id)

    return render(
        request,
        'placements/manage_application.html',
        {
            'app': app,
            'interviews': app.interviews.all(),
            'offer': getattr(app, 'offer', None),
            'status_choices': Application.STATUS_CHOICES,
            'interview_form': interview_form,
            'offer_form': offer_form,
        },
    )


@placement_required
def readiness_directory(request):
    dept = request.GET.get('department', '').strip()
    skill_id = request.GET.get('skill', '').strip()

    students = Student.objects.all().order_by('register_number')
    if dept:
        students = students.filter(department__iexact=dept)
    if skill_id.isdigit():
        students = students.filter(student_skills__skill_id=int(skill_id), student_skills__verified=True).distinct()

    rows = []
    for s in students[:60]:
        avg_val = Marks.objects.filter(student=s).aggregate(v=Avg('total_marks'))['v']
        verified_skills = list(
            StudentSkill.objects.filter(student=s, verified=True).select_related('skill')[:6]
        )
        rows.append(
            {
                'student': s,
                'avg_marks': round(float(avg_val), 1) if avg_val is not None else None,
                'verified_skills': verified_skills,
                'offers_count': Offer.objects.filter(student=s, status='Accepted').count(),
            }
        )

    from skills.models import Skill
    return render(
        request,
        'placements/readiness.html',
        {
            'rows': rows,
            'departments': Student.objects.values_list('department', flat=True).distinct().order_by('department'),
            'skills': Skill.objects.all(),
            'selected_dept': dept,
            'selected_skill': skill_id,
        },
    )
