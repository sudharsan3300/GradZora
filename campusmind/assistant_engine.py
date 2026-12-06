import json

from django.utils import timezone

from career_guidance.ai_engine import generate_career_and_course_recommendations
from career_guidance.models import Career
from career_guidance.seed_catalog import ensure_curated_catalog
from learning.models import LearningRoadmap
from learning.services import create_personalised_roadmap
from placements.models import Internship, JobOpportunity
from predictions.ml_model import get_model_diagnostics

from .llm_client import call_configured_llm
from .models import AIConversation, AIMessage, MockInterviewSession
from .rag_engine import (
    analyze_resume_against_job,
    classify_intent,
    evaluate_mock_answer,
    pick_mock_question,
    retrieve_rag_context,
)
from .security import get_scoped_cohort_summary, get_scoped_student_context, get_user_role_tag


def _format_rag_section(rag_docs):
    if not rag_docs:
        return ''
    lines = ['**Knowledge Base & Platform References:**']
    for d in rag_docs[:3]:
        snippet = d['snippet'].strip().replace('\n', ' ')
        if len(snippet) > 320:
            snippet = snippet[:317] + '...'
        lines.append(f"- **{d['title']}** ({d['source']}): {snippet}")
    return '\n'.join(lines)


def _build_local_academic_reply(intent, query, ctx, cohort, rag_docs):
    parts = []
    if intent == 'project_help':
        if rag_docs:
            parts.append("Here is how the **GradZora Platform** works based on our institutional knowledge base:\n")
            for doc in rag_docs[:3]:
                parts.append(f"### {doc['title']}\n{doc['snippet']}\n")
        else:
            parts.append(
                "GradZora connects 4 portals: **Universal Dashboard (`/`)**, **Student Portal (`/portal/student/`)**, "
                "**Parent Portal (`/portal/parent/`)**, and **Placement Officer Portal (`/placements/officer/`)**, plus **CampusMind AI (`/assistant/`)**."
            )
        return '\n'.join(parts)

    if intent == 'concept_doubt':
        if rag_docs:
            parts.append("Here is an academic explanation retrieved from our course & concept knowledge base:\n")
            for doc in rag_docs[:2]:
                parts.append(f"### {doc['title']}\n{doc['snippet']}\n")
        else:
            parts.append(
                "I searched our academic knowledge base for that concept. Try mentioning specific topics like "
                "**DBMS Normalization / ACID / Indexing**, **Machine Learning Bias-Variance / Cross-Validation**, "
                "**TCP vs UDP / OSI**, **DSA Big-O / BFS & DFS**, or **Embedded IoT / MQTT**."
            )
        if ctx:
            parts.append(
                f"\n**Personalized Study Note for {ctx['name']}:** Your current academic average is "
                f"**{ctx['avg_marks'] if ctx['avg_marks'] is not None else 'N/A'}%**."
            )
        return '\n'.join(parts)

    if intent == 'prediction_explain':
        if not ctx:
            diag = get_model_diagnostics()
            return (
                f"You are signed in as **{cohort['role']}** with access to **{cohort['accessible_students_count']}** student(s). "
                f"Select a specific student or run batch predictions at `/predictions/` to view per-subject forecasts.\n\n"
                f"**ML Engine Status:** {'Ready' if diag['ready'] else 'Waiting for >=3 completed Marks records'} "
                f"(Samples: {diag['samples']}, CV: {diag['cv_method']})."
            )
        if not ctx['predictions']:
            return (
                f"No AI Performance Predictions are saved yet for **{ctx['name']} ({ctx['register_number']})**.\n"
                f"- Current Average Marks: **{ctx['avg_marks'] if ctx['avg_marks'] is not None else 'N/A'}%**\n"
                f"- Attendance: **{ctx['attendance_pct'] if ctx['attendance_pct'] is not None else 'N/A'}%**\n\n"
                "Ask Faculty/Admin to run **AI Predictions** at `/predictions/` once internal marks or IAT assessments are recorded."
            )
        parts.append(f"### Explainable AI Forecast for {ctx['name']} ({ctx['register_number']})")
        for p in ctx['predictions'][:4]:
            contribs = ', '.join(
                f"{k}: {'+' if v >= 0 else ''}{v}"
                for k, v in list(p['feature_contributions'].items())[:4]
            )
            recs = ' | '.join(p['recommendations'][:2]) if p['recommendations'] else 'Maintain steady revision.'
            parts.append(
                f"- **{p['subject_code']} — {p['subject_name']}**: Predicted **{p['predicted_marks']}/100** "
                f"(`{p['performance_status']}`, Risk: **{p['risk_level']}**)\n"
                f"  - *Key feature impact (marks):* {contribs or 'N/A'}\n"
                f"  - *Suggested improvement:* {recs}"
            )
        sample_p = ctx['predictions'][0]
        if sample_p.get('model_mae') is not None:
            parts.append(
                f"\n*Model diagnostics:* Cross-validated MAE = **{sample_p['model_mae']}**, R² = **{sample_p['model_r2']}**."
            )
        return '\n'.join(parts)

    # Default academic progress / marks / attendance summary
    if not ctx:
        parts.append(
            f"### {cohort['role']} Academic Overview\n"
            f"- **Accessible Students:** {cohort['accessible_students_count']}\n"
            f"- **Accessible Subjects:** {cohort['accessible_subjects_count']}\n"
            f"- **Cohort Average Marks:** {cohort['cohort_avg_marks'] if cohort['cohort_avg_marks'] is not None else 'N/A'}%\n"
            f"- **Active Unresolved Alerts:** {cohort['active_alerts_count']}\n"
        )
        if rag_docs:
            parts.append(_format_rag_section(rag_docs))
        return '\n\n'.join(parts)

    parts.append(f"### Academic Summary — {ctx['name']} ({ctx['register_number']})")
    parts.append(
        f"- **Department / Cohort:** {ctx['department']} · Year {ctx['year']} · Sem {ctx['semester']}\n"
        f"- **Overall Average Marks:** **{ctx['avg_marks'] if ctx['avg_marks'] is not None else 'N/A'}%**\n"
        f"- **Overall Attendance:** **{ctx['attendance_pct'] if ctx['attendance_pct'] is not None else 'N/A'}%** "
        f"({ctx['attendance_attended']}/{ctx['attendance_held']} sessions)"
    )
    if ctx['attendance_pct'] is not None and ctx['attendance_pct'] < 75.0:
        parts.append("  - ⚠ **Attendance Alert:** Below the mandatory **75%** threshold. Prioritize upcoming sessions to recover compliance.")
    if ctx['marks']:
        lines = ["**Subject-wise Marks:**"]
        for m in ctx['marks']:
            lines.append(f"- `{m['code']}` {m['name']}: Internal **{m['internal']}** + Sem **{m['semester']}** = **{m['total']}/100**")
        parts.append('\n'.join(lines))
    if ctx['alerts']:
        parts.append("**Active Alerts:** " + '; '.join(a['title'] for a in ctx['alerts'][:3]))
    if rag_docs:
        parts.append(_format_rag_section(rag_docs))
    return '\n\n'.join(parts)


def _build_local_career_reply(intent, query, ctx, cohort, rag_docs, user):
    if not ctx:
        lines = [
            f"### Career & Skill Intelligence ({cohort['role']} View)",
            f"You have access to **{cohort['accessible_students_count']}** student(s). Select a student or open `/career/` to inspect individual skill graphs.",
        ]
        if rag_docs:
            lines.append(_format_rag_section(rag_docs))
        return '\n\n'.join(lines)

    ensure_curated_catalog()

    # Check if user explicitly asked to generate a roadmap
    ql = (query or '').lower()
    if intent == 'roadmap_generate':
        target_career = None
        for c in Career.objects.filter(is_active=True):
            if c.name.lower() in ql:
                target_career = c
                break
        if not target_career and ctx['career_recommendations']:
            top_name = ctx['career_recommendations'][0]['name']
            target_career = Career.objects.filter(name=top_name).first()
        if not target_career:
            target_career = Career.objects.filter(is_active=True).first()

        if any(w in ql for w in ('generate', 'create', 'build', 'make', 'new')) and target_career and not ctx['parent_only']:
            roadmap = create_personalised_roadmap(ctx['student'], target_career)
            goals_lines = [
                f"- Step {g.step_order}: **{g.goal}** (`{g.status}`, target `{g.target_date}`)"
                for g in roadmap.goals.all()[:6]
            ]
            return (
                f"### Personalised Learning Roadmap Created: {roadmap.title}\n"
                f"Target Career: **{target_career.name}** · Current Completion: **{roadmap.completion_percentage}%**\n\n"
                + '\n'.join(goals_lines)
                + "\n\nOpen `/learning/` anytime to update milestone progress."
            )

        if ctx['roadmap']:
            rm = ctx['roadmap']
            goals_lines = [f"- Step {g['step']}: **{g['goal']}** (`{g['status']}`)" for g in rm['goals'][:7]]
            return (
                f"### Active Learning Roadmap — {rm['title']}\n"
                f"Target Career: **{rm['career']}** · Completion: **{rm['completion_pct']}%**\n\n"
                + '\n'.join(goals_lines)
            )

    # Auto-generate AI Career Recommendations if none exist yet (non-parent view)
    if not ctx['career_recommendations'] and not ctx['parent_only']:
        generate_career_and_course_recommendations(ctx['student'])
        ctx = get_scoped_student_context(user, ctx['student']) or ctx

    verified_names = [f"{s['name']} ({s['proficiency']})" for s in ctx['verified_skills']]
    self_names = [f"{s['name']} ({s['proficiency']})" for s in ctx['self_skills']]

    parts = [f"### Career & Growth Profile — {ctx['name']} ({ctx['register_number']})"]
    parts.append(
        f"- **Verified / Faculty-Assessed Skills ({len(verified_names)}):** {', '.join(verified_names) or 'None yet'}\n"
        f"- **Self-Declared Skills ({len(self_names)}):** {', '.join(self_names) or 'None'}\n"
        f"- **Portfolio Assets:** {len(ctx['projects'])} project(s), {len(ctx['certificates'])} certificate(s), {len(ctx['achievements'])} achievement(s)"
    )

    if ctx['career_recommendations']:
        lines = ["**Top AI Career Matches (Hybrid SkillGraph + TF-IDF):**"]
        for c in ctx['career_recommendations'][:3]:
            missing = ', '.join(c['missing_skills'][:4]) if c['missing_skills'] else 'None — strong match!'
            lines.append(
                f"- **{c['name']}** (**{c['score']}%** match)\n"
                f"  - *Missing / Growth Skills:* {missing}\n"
                f"  - *Why:* {c['explanation']}"
            )
        parts.append('\n'.join(lines))

    if ctx['course_recommendations']:
        clines = ["**Recommended Courses & Next Steps:**"]
        for cr in ctx['course_recommendations'][:3]:
            prereq = ', '.join(cr['prerequisites_needed']) if cr['prerequisites_needed'] else 'Prerequisites met'
            clines.append(f"- **{cr['name']}** ({cr['provider']}) — {cr['score']}% fit · *{prereq}*")
        parts.append('\n'.join(clines))

    if self_names:
        parts.append("**Actionable Tip:** Link your self-declared skills to a verified Project or Certificate in `/portfolio/` so their AI trust weight rises from `0.50` to `0.95`.")
    return '\n\n'.join(parts)


def _build_local_placement_reply(intent, query, ctx, cohort, rag_docs, user):
    ql = (query or '').lower()

    # Check if user wants a Mock Interview or Aptitude/Coding question
    if intent == 'mock_interview':
        itype = MockInterviewSession.TYPE_TECHNICAL
        if 'hr' in ql or 'behavioral' in ql:
            itype = MockInterviewSession.TYPE_HR
        elif 'aptitude' in ql or 'quant' in ql:
            itype = MockInterviewSession.TYPE_APTITUDE
        elif 'coding' in ql or 'dsa' in ql or 'program' in ql:
            itype = MockInterviewSession.TYPE_CODING

        target_role = 'Software Developer'
        if ctx and ctx['career_recommendations']:
            target_role = ctx['career_recommendations'][0]['name']

        q_obj = pick_mock_question(itype, target_role, ctx)
        session = MockInterviewSession.objects.create(
            user=user,
            student=ctx['student'] if ctx else None,
            interview_type=itype,
            target_role=target_role,
            question_text=q_obj['question'],
            expected_topics=q_obj['topics'],
        )
        return (
            f"### Mock Interview Started — {itype} ({target_role})\n"
            f"**Session #{session.id}** (`{q_obj['role_tag']}`)\n\n"
            f"> **{q_obj['question']}**\n\n"
            "Use the **Evaluate Mock Answer** box in the Placement Coach panel (or reply with your answer) to receive an instant Scikit-learn TF-IDF rubric score and improvement feedback."
        )

    if intent == 'resume_match':
        jobs = list(JobOpportunity.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')[:3])
        interns = list(Internship.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')[:3])
        target_opp = jobs[0] if jobs else (interns[0] if interns else None)
        if target_opp and ctx:
            reqs = ', '.join(os.skill.name for os in target_opp.required_skills.all())
            jd_text = f"{getattr(target_opp, 'job_role', None) or getattr(target_opp, 'role', '')} at {target_opp.company.name}. Required skills: {reqs}. {target_opp.description}"
            res = analyze_resume_against_job('', jd_text, min_marks_pct=target_opp.min_marks_pct, student_ctx=ctx)
            if res:
                return (
                    f"### Portfolio / Resume Match vs {target_opp.company.name}\n"
                    f"- **Overall Skill & TF-IDF Fit:** **{res['match_pct']}%**\n"
                    f"- **Marks Eligibility (>={res['min_marks_pct']}%):** {'Eligible' if res['marks_eligible'] else 'Below Minimum Marks'}\n"
                    f"- **Matched Skills:** {', '.join(res['matched_skills']) or 'None'}\n"
                    f"- **Missing Skills to Add:** {', '.join(res['missing_skills']) or 'None — well aligned!'}\n\n"
                    "You can also paste a custom resume & job description in the **Resume Analyzer** tab on the right."
                )

    if not ctx:
        active_interns = Internship.objects.filter(is_active=True).select_related('company')[:4]
        active_jobs = JobOpportunity.objects.filter(is_active=True).select_related('company')[:4]
        lines = [
            f"### Placement Readiness Overview ({cohort['role']})",
            f"- **Active Opportunities:** {cohort['active_placement_drives']}",
            f"- **Accessible Students:** {cohort['accessible_students_count']}",
        ]
        if active_jobs or active_interns:
            lines.append("**Live Opportunities:**")
            for j in active_jobs:
                lines.append(f"- Job: **{j.company.name} — {j.job_role}** ({j.package}, Min {j.min_marks_pct}%)")
            for i in active_interns:
                lines.append(f"- Internship: **{i.company.name} — {i.role}** ({i.stipend}, Min {i.min_marks_pct}%)")
        return '\n\n'.join(lines)

    parts = [f"### Placement Readiness Report — {ctx['name']} ({ctx['register_number']})"]
    parts.append(
        f"- **Composite Placement Readiness Score:** **{ctx['readiness_score']}/100**\n"
        f"- **Academic Average:** {ctx['avg_marks'] if ctx['avg_marks'] is not None else 'N/A'}% · "
        f"**Attendance:** {ctx['attendance_pct'] if ctx['attendance_pct'] is not None else 'N/A'}%\n"
        f"- **Verified Skills:** {len(ctx['verified_skills'])} · **Verified Projects:** {sum(1 for p in ctx['projects'] if p['verified'])}"
    )

    if ctx['applications']:
        alines = ["**Active Applications & Interviews:**"]
        for a in ctx['applications'][:5]:
            iv_str = f" (Interview: {a['interviews'][0]['round']} on {a['interviews'][0]['date']})" if a['interviews'] else ''
            alines.append(f"- {a['title']} — **{a['status']}**{iv_str}")
        parts.append('\n'.join(alines))
    if ctx['offers']:
        parts.append("**Offers:** " + ', '.join(f"{o['company']} ({o['role']} — {o['status']})" for o in ctx['offers']))

    # Show top matching live jobs/internships
    verified_names = {s['name'].lower() for s in ctx['verified_skills']}
    all_names = verified_names | {s['name'].lower() for s in ctx['self_skills']}
    opps = []
    for j in JobOpportunity.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')[:6]:
        req_names = [os.skill.name for os in j.required_skills.all()]
        hits = sum(1 for r in req_names if r.lower() in all_names)
        pct = round((hits / len(req_names)) * 100) if req_names else 100
        opps.append(f"- Job: **{j.company.name} — {j.job_role}** ({j.package}, Skill Match: **{pct}%**, Min {j.min_marks_pct}%)")
    for i in Internship.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')[:6]:
        req_names = [os.skill.name for os in i.required_skills.all()]
        hits = sum(1 for r in req_names if r.lower() in all_names)
        pct = round((hits / len(req_names)) * 100) if req_names else 100
        opps.append(f"- Internship: **{i.company.name} — {i.role}** ({i.stipend}, Skill Match: **{pct}%**, Min {i.min_marks_pct}%)")
    if opps:
        parts.append("**Matching Opportunities Board:**\n" + '\n'.join(opps[:5]))
    return '\n\n'.join(parts)


def run_campusmind_turn(user, conversation, query, mode='academic', requested_student_id=None):
    """
    Execute one full CampusMind AI turn:
    1. Enforce role-scoped data resolution
    2. Run Scikit-learn Intent Classifier + TF-IDF RAG retrieval
    3. Ground prompt in live Django + ML engine data
    4. Synthesize via configured pretrained LLM (if env key set) or local RAG+ML engine
    5. Persist user & assistant messages with sources
    """
    ensure_curated_catalog()
    mode = mode if mode in ('academic', 'career', 'placement') else 'academic'
    student = conversation.target_student
    if requested_student_id:
        from .security import resolve_scoped_student
        student = resolve_scoped_student(user, requested_student_id)
        if student and conversation.target_student_id != student.id:
            conversation.target_student = student
            conversation.save(update_fields=['target_student'])

    ctx = get_scoped_student_context(user, student) if student else None
    cohort = get_scoped_cohort_summary(user)
    intent, confidence = classify_intent(query, mode=mode)
    rag_docs = retrieve_rag_context(query, mode=mode, top_k=4)

    # Save user message first
    AIMessage.objects.create(
        conversation=conversation,
        role=AIMessage.ROLE_USER,
        mode=mode,
        content=query,
    )

    if conversation.title == 'New CampusMind Session' and query.strip():
        conversation.title = query.strip()[:70]
        conversation.mode = mode
        conversation.save(update_fields=['title', 'mode', 'updated_at'])
    elif conversation.mode != mode:
        conversation.mode = mode
        conversation.save(update_fields=['mode', 'updated_at'])

    # Build grounded local intelligence response first (also serves as structured context for LLM)
    if intent == 'project_help':
        local_reply = _build_local_academic_reply('project_help', query, ctx, cohort, rag_docs)
    elif mode == 'career' or intent in ('career_mentor', 'roadmap_generate'):
        local_reply = _build_local_career_reply(intent, query, ctx, cohort, rag_docs, user)
    elif mode == 'placement' or intent in ('mock_interview', 'resume_match', 'placement_readiness'):
        local_reply = _build_local_placement_reply(intent, query, ctx, cohort, rag_docs, user)
    else:
        local_reply = _build_local_academic_reply(intent, query, ctx, cohort, rag_docs)

    # Attempt configurable pretrained LLM synthesis when API key is present
    history = [
        {'role': m.role, 'content': m.content}
        for m in conversation.messages.order_by('-created_at')[:8][::-1]
        if m.content != query
    ]
    safe_ctx = {}
    if ctx:
        safe_ctx = {k: v for k, v in ctx.items() if k != 'student'}
    system_prompt = (
        "You are CampusMind AI, the Intelligent Student Assistant inside GradZora. "
        f"Current user role: {get_user_role_tag(user)}. Active mode: {mode.upper()}. "
        "CRITICAL SECURITY RULE: Only reference facts present in the scoped context and retrieved RAG documents below. "
        "Never invent grades, attendance, or other students' data. Be concise, encouraging, and structured.\n\n"
        f"SCOPED_CONTEXT_JSON:\n{json.dumps(safe_ctx or cohort, default=str)[:4500]}\n\n"
        f"RETRIEVED_RAG_DOCS:\n{json.dumps([{'title': d['title'], 'snippet': d['snippet'][:500]} for d in rag_docs], default=str)}\n\n"
        f"LOCAL_ML_ANALYSIS:\n{local_reply[:2500]}"
    )

    llm_reply, llm_label = call_configured_llm(system_prompt, query, history=history)
    final_reply = llm_reply or local_reply
    engine_label = llm_label or f"RAG + Scikit-Learn ({intent}, conf={confidence:.2f})"

    sources = [
        {
            'title': d['title'],
            'category': d['category'],
            'source': d['source'],
            'score': d['score'],
        }
        for d in rag_docs
    ]

    assistant_msg = AIMessage.objects.create(
        conversation=conversation,
        role=AIMessage.ROLE_ASSISTANT,
        mode=mode,
        content=final_reply,
        sources_json=sources,
        engine_label=engine_label,
    )
    conversation.save(update_fields=['updated_at'])

    return {
        'message': assistant_msg,
        'intent': intent,
        'confidence': confidence,
        'engine_label': engine_label,
        'sources': sources,
    }


def grade_mock_interview(session, user_answer):
    result = evaluate_mock_answer(session.question_text, session.expected_topics, user_answer)
    session.user_answer = user_answer
    session.score = result['score']
    session.feedback = result['feedback']
    session.evaluated_at = timezone.now()
    session.save()
    return result
