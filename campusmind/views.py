from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import (
    get_accessible_students,
    is_admin_user,
    is_faculty_user,
    is_parent_user,
    is_placement_officer,
    is_student_user,
)
from audit.services import log_audit
from career_guidance.seed_catalog import ensure_curated_catalog
from placements.models import Internship, JobOpportunity

from .assistant_engine import grade_mock_interview, run_campusmind_turn
from .knowledge_seed import ensure_campusmind_knowledge
from .llm_client import get_llm_config
from .models import AIConversation, AIMessage, MockInterviewSession
from .rag_engine import analyze_resume_against_job, pick_mock_question
from .security import get_scoped_student_context, resolve_scoped_student


SUGGESTED_QUESTIONS = {
    'academic': [
        'Explain my marks, attendance %, and active alerts',
        'Explain my AI performance predictions and how to improve',
        'Explain database normalization (1NF, 2NF, 3NF) and B+ Tree indexing',
        'How does this project work and what does each portal do?',
    ],
    'career': [
        'Analyze my skills, projects, and skill gaps',
        'Which career paths and courses match my profile best?',
        'Generate a personalized learning roadmap for me',
        'How do self-declared skills become evidence-verified?',
    ],
    'placement': [
        'Track my placement readiness score and matching jobs',
        'Start a Technical mock interview question for me',
        'Give me an HR behavioral or Aptitude question',
        'Analyze my portfolio against active job requirements',
    ],
}


@login_required
def assistant_home(request):
    ensure_curated_catalog()
    ensure_campusmind_knowledge()

    mode = request.GET.get('mode', '').strip()
    conv_id = request.GET.get('conv', '').strip()
    create_new = request.GET.get('new', '') == '1'
    requested_sid = request.GET.get('student', '').strip()

    conversations = list(AIConversation.objects.filter(user=request.user).select_related('target_student')[:20])
    active_conv = None
    if conv_id.isdigit() and not create_new:
        active_conv = AIConversation.objects.filter(id=int(conv_id), user=request.user).first()
    if not active_conv and not create_new and conversations:
        active_conv = conversations[0]

    scoped_student = resolve_scoped_student(
        request.user,
        requested_sid or (active_conv.target_student_id if active_conv else None),
    )

    if not active_conv:
        init_mode = mode if mode in ('academic', 'career', 'placement') else 'academic'
        active_conv = AIConversation.objects.create(
            user=request.user,
            target_student=scoped_student,
            mode=init_mode,
            title='New CampusMind Session',
        )
        conversations.insert(0, active_conv)
    elif mode in ('academic', 'career', 'placement') and active_conv.mode != mode:
        active_conv.mode = mode
        active_conv.save(update_fields=['mode'])

    if requested_sid and scoped_student and active_conv.target_student_id != scoped_student.id:
        active_conv.target_student = scoped_student
        active_conv.save(update_fields=['target_student'])

    active_mode = active_conv.mode
    student_ctx = get_scoped_student_context(request.user, scoped_student) if scoped_student else None

    can_switch_student = (
        is_admin_user(request.user)
        or is_faculty_user(request.user)
        or is_placement_officer(request.user)
        or (is_parent_user(request.user) and not is_student_user(request.user))
    )
    accessible_students = get_accessible_students(request.user) if can_switch_student else []

    chat_messages = list(active_conv.messages.all())
    mock_sessions = list(MockInterviewSession.objects.filter(user=request.user)[:6])
    active_jobs = list(JobOpportunity.objects.filter(is_active=True).select_related('company')[:10])
    active_internships = list(Internship.objects.filter(is_active=True).select_related('company')[:10])

    return render(
        request,
        'campusmind/assistant.html',
        {
            'conversations': conversations,
            'active_conv': active_conv,
            'active_mode': active_mode,
            'chat_messages': chat_messages,
            'scoped_student': scoped_student,
            'student_ctx': student_ctx,
            'can_switch_student': can_switch_student,
            'accessible_students': accessible_students,
            'suggested_questions': SUGGESTED_QUESTIONS,
            'mock_sessions': mock_sessions,
            'active_jobs': active_jobs,
            'active_internships': active_internships,
            'resume_analysis': request.session.pop('campusmind_resume_result', None),
            'llm_cfg': get_llm_config(),
        },
    )


@login_required
@require_POST
def send_message(request):
    query = (request.POST.get('message') or '').strip()
    mode = (request.POST.get('mode') or 'academic').strip()
    conv_id = (request.POST.get('conversation_id') or '').strip()
    sid = (request.POST.get('student_id') or '').strip()

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if not query:
        if is_ajax:
            return JsonResponse({'ok': False, 'error': 'Please enter a question.'}, status=400)
        messages.warning(request, 'Please enter a message for CampusMind AI.')
        return redirect('campusmind:home')

    conv = None
    if conv_id.isdigit():
        conv = AIConversation.objects.filter(id=int(conv_id), user=request.user).first()
    if not conv:
        scoped_student = resolve_scoped_student(request.user, sid)
        conv = AIConversation.objects.create(
            user=request.user,
            target_student=scoped_student,
            mode=mode if mode in ('academic', 'career', 'placement') else 'academic',
        )

    result = run_campusmind_turn(
        user=request.user,
        conversation=conv,
        query=query,
        mode=mode,
        requested_student_id=sid,
    )
    log_audit(
        request.user,
        'CAMPUSMIND_QUERY',
        f"[{mode}] {query[:100]}",
        model_name='AIConversation',
        object_id=conv.id,
        request=request,
    )

    if is_ajax:
        msg = result['message']
        return JsonResponse({
            'ok': True,
            'conversation_id': conv.id,
            'conversation_title': conv.title,
            'mode': conv.mode,
            'assistant_content': msg.content,
            'engine_label': result['engine_label'],
            'sources': result['sources'],
            'created_at': msg.created_at.strftime('%d %b, %I:%M %p'),
        })

    return redirect(f"/assistant/?conv={conv.id}&mode={conv.mode}")


@login_required
@require_POST
def delete_conversation(request, conv_id):
    conv = get_object_or_404(AIConversation, id=conv_id, user=request.user)
    conv.delete()
    messages.info(request, 'Conversation removed.')
    return redirect('campusmind:home')


@login_required
@require_POST
def mock_interview_start(request):
    itype = request.POST.get('interview_type', 'Technical').strip()
    if itype not in dict(MockInterviewSession.TYPE_CHOICES):
        itype = MockInterviewSession.TYPE_TECHNICAL
    target_role = (request.POST.get('target_role') or 'Software Developer').strip()[:120]
    sid = request.POST.get('student_id', '').strip()

    student = resolve_scoped_student(request.user, sid)
    ctx = get_scoped_student_context(request.user, student) if student else None
    q_obj = pick_mock_question(itype, target_role, ctx)

    session = MockInterviewSession.objects.create(
        user=request.user,
        student=student,
        interview_type=itype,
        target_role=target_role,
        question_text=q_obj['question'],
        expected_topics=q_obj['topics'],
    )
    messages.success(request, f'{itype} Mock Interview #{session.id} ready below.')
    return redirect('/assistant/?mode=placement#mock-coach')


@login_required
@require_POST
def mock_interview_evaluate(request, session_id):
    session = get_object_or_404(MockInterviewSession, id=session_id, user=request.user)
    answer = (request.POST.get('user_answer') or '').strip()
    if not answer:
        messages.warning(request, 'Please type your answer before submitting for evaluation.')
        return redirect('/assistant/?mode=placement#mock-coach')

    res = grade_mock_interview(session, answer)
    log_audit(
        request.user,
        'MOCK_INTERVIEW_EVAL',
        f"Session #{session.id}: {res['score']}/100",
        model_name='MockInterviewSession',
        object_id=session.id,
        request=request,
    )
    messages.success(request, f"Mock answer evaluated: {res['score']}/100.")
    return redirect('/assistant/?mode=placement#mock-coach')


@login_required
@require_POST
def resume_analyze(request):
    opp_ref = (request.POST.get('opportunity_ref') or '').strip()
    custom_jd = (request.POST.get('custom_jd') or '').strip()
    resume_text = (request.POST.get('resume_text') or '').strip()
    sid = (request.POST.get('student_id') or '').strip()

    student = resolve_scoped_student(request.user, sid)
    ctx = get_scoped_student_context(request.user, student) if student else None

    jd_text = custom_jd
    min_marks = None
    target_label = 'Custom Job Description'

    if opp_ref.startswith('job:'):
        job = JobOpportunity.objects.filter(id=int(opp_ref.split(':')[1])).select_related('company').prefetch_related('required_skills__skill').first()
        if job:
            reqs = ', '.join(os.skill.name for os in job.required_skills.all())
            jd_text = f"{job.job_role} at {job.company.name}. Required skills: {reqs}. {job.description} {custom_jd}"
            min_marks = job.min_marks_pct
            target_label = f"{job.company.name} — {job.job_role}"
    elif opp_ref.startswith('intern:'):
        intern = Internship.objects.filter(id=int(opp_ref.split(':')[1])).select_related('company').prefetch_related('required_skills__skill').first()
        if intern:
            reqs = ', '.join(os.skill.name for os in intern.required_skills.all())
            jd_text = f"{intern.role} at {intern.company.name}. Required skills: {reqs}. {intern.description} {custom_jd}"
            min_marks = intern.min_marks_pct
            target_label = f"{intern.company.name} — {intern.role}"

    result = analyze_resume_against_job(resume_text, jd_text, min_marks_pct=min_marks, student_ctx=ctx)
    if not result:
        messages.warning(request, 'Provide resume text (or select a linked student with skills) and a job description.')
    else:
        result['target_label'] = target_label
        request.session['campusmind_resume_result'] = result
        messages.success(request, f"Resume analyzed against {target_label}: {result['match_pct']}% fit.")
    return redirect('/assistant/?mode=placement#resume-coach')
