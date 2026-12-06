from decimal import Decimal
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from attendance.models import AttendanceRecord
from marks.models import Marks
from portfolio.models import Achievement, Certificate, Project
from skills.models import StudentSkill

from .models import (
    Career,
    Course,
    Recommendation,
    RecommendationItem,
    StudentInterest,
)


ALGORITHM_VERSION = 'Hybrid-XAI-SkillGraph-v2.0'
DISCLAIMER_TEXT = (
    'Matching estimates reflect alignment with your verified skills, academic records, and stated interests; '
    'they are advisory guidance and not a guarantee of career suitability.'
)


def _student_academic_context(student):
    marks_qs = list(Marks.objects.filter(student=student).select_related('subject'))
    att_qs = AttendanceRecord.objects.filter(student=student)
    held = att_qs.count()
    attended = att_qs.filter(status__in=[AttendanceRecord.PRESENT, AttendanceRecord.OD]).count()
    att_pct = round((attended * 100.0) / held, 1) if held else None

    avg_marks = (
        round(sum(float(m.total_marks) for m in marks_qs) / len(marks_qs), 1)
        if marks_qs
        else None
    )
    strong_subjects = [
        m.subject.subject_name
        for m in sorted(marks_qs, key=lambda x: float(x.total_marks), reverse=True)
        if float(m.total_marks) >= 70
    ][:4]
    weak_subjects = [
        m.subject.subject_name
        for m in sorted(marks_qs, key=lambda x: float(x.total_marks))
        if float(m.total_marks) < 55
    ][:3]

    return {
        'avg_marks': avg_marks,
        'attendance_pct': att_pct,
        'strong_subjects': strong_subjects,
        'weak_subjects': weak_subjects,
        'subject_text': ' '.join(
            f"{m.subject.subject_name} {m.subject.department}"
            for m in marks_qs
            if float(m.total_marks) >= 60
        ),
    }


def _student_skill_map(student):
    """
    Build student's skill lookup prioritizing verified evidence and faculty assessments
    over self-declared skills.
    """
    skill_map = {}
    for entry in StudentSkill.objects.filter(student=student).select_related('skill'):
        trust = entry.trust_weight
        prof = entry.proficiency_numeric
        effective = round(trust * prof, 3)
        skill_map[entry.skill_id] = {
            'entry': entry,
            'name': entry.skill.name,
            'source_type': entry.source_type,
            'verified': entry.verified or entry.source_type != StudentSkill.SOURCE_SELF,
            'proficiency': entry.proficiency_level,
            'trust_weight': trust,
            'effective_score': effective,
        }

    # Also inspect verified projects / certificates in case skills are linked there
    for proj in Project.objects.filter(student=student, is_verified=True).prefetch_related('skills'):
        for sk in proj.skills.all():
            if sk.id not in skill_map:
                skill_map[sk.id] = {
                    'entry': None,
                    'name': sk.name,
                    'source_type': StudentSkill.SOURCE_EVIDENCE,
                    'verified': True,
                    'proficiency': StudentSkill.PROFICIENCY_INTERMEDIATE,
                    'trust_weight': 0.95,
                    'effective_score': 0.62,
                }
    for cert in Certificate.objects.filter(student=student, is_verified=True).prefetch_related('skills'):
        for sk in cert.skills.all():
            if sk.id not in skill_map:
                skill_map[sk.id] = {
                    'entry': None,
                    'name': sk.name,
                    'source_type': StudentSkill.SOURCE_EVIDENCE,
                    'verified': True,
                    'proficiency': StudentSkill.PROFICIENCY_INTERMEDIATE,
                    'trust_weight': 0.95,
                    'effective_score': 0.62,
                }
    return skill_map


def _build_student_profile_text(student, skill_map, academic_ctx):
    parts = [student.department or '']
    for info in skill_map.values():
        repeat = 2 if info['verified'] else 1
        parts.extend([info['name']] * repeat)
    for interest in StudentInterest.objects.filter(student=student):
        parts.extend([interest.interest_category, interest.notes] * max(1, interest.preference // 2))
    for proj in Project.objects.filter(student=student):
        parts.append(f"{proj.title} {proj.technologies} {proj.description}")
    for ach in Achievement.objects.filter(student=student, is_verified=True):
        parts.append(f"{ach.title} {ach.description}")
    parts.append(academic_ctx['subject_text'])
    return ' '.join(parts).strip() or 'student software engineering fundamentals'


def _compute_tfidf_similarities(student_text, target_texts):
    if not target_texts:
        return []
    docs = [student_text] + target_texts
    try:
        vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
        matrix = vectorizer.fit_transform(docs)
        sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        return [float(s) for s in sims]
    except ValueError:
        return [0.0 for _ in target_texts]


def generate_career_and_course_recommendations(student):
    """
    Generate explainable AI career and course recommendations combining:
    - Verified skill alignment (Faculty-Assessed & Evidence-Verified weighted above Self-Declared)
    - TF-IDF cosine similarity across interests, projects, achievements, and strong subjects
    - Academic performance & attendance readiness signals
    - Prerequisite-aware course matching to close identified skill gaps
    """
    academic_ctx = _student_academic_context(student)
    skill_map = _student_skill_map(student)
    interests = list(StudentInterest.objects.filter(student=student))
    student_text = _build_student_profile_text(student, skill_map, academic_ctx)

    verified_count = sum(1 for v in skill_map.values() if v['verified'])
    self_only_count = sum(1 for v in skill_map.values() if not v['verified'])

    careers = list(
        Career.objects.filter(is_active=True).prefetch_related('required_skills__skill')
    )
    career_docs = [
        f"{c.name} {c.domain} {c.description} "
        + ' '.join(cs.skill.name for cs in c.required_skills.all())
        for c in careers
    ]
    career_sims = _compute_tfidf_similarities(student_text, career_docs)

    career_results = []
    for idx, career in enumerate(careers):
        reqs = list(career.required_skills.all())
        total_req_weight = sum(float(r.weight) for r in reqs) or 1.0

        matched = []
        missing = []
        prereqs_needed = []
        weighted_skill_hits = 0.0
        verified_hits = 0
        self_only_hits = 0

        for req in reqs:
            s_info = skill_map.get(req.skill_id)
            req_w = float(req.weight)
            if s_info:
                weighted_skill_hits += req_w * s_info['effective_score']
                if s_info['verified']:
                    verified_hits += 1
                else:
                    self_only_hits += 1
                matched.append(
                    {
                        'skill': req.skill.name,
                        'importance': req.importance,
                        'source': s_info['source_type'],
                        'verified': s_info['verified'],
                        'proficiency': s_info['proficiency'],
                    }
                )
            else:
                missing.append(
                    {
                        'skill': req.skill.name,
                        'importance': req.importance,
                    }
                )
                if req.importance == 'Core':
                    prereqs_needed.append(f"Core foundation: {req.skill.name}")

        skill_coverage = min(weighted_skill_hits / total_req_weight, 1.0)

        # Interest alignment boost
        interest_score = 0.0
        matched_interest_labels = []
        domain_lower = f"{career.name} {career.domain} {career.description}".lower()
        for intr in interests:
            tokens = [t.strip().lower() for t in intr.interest_category.replace('&', ' ').split() if len(t) > 2]
            if any(tok in domain_lower for tok in tokens):
                interest_score = max(interest_score, intr.preference / 5.0)
                matched_interest_labels.append(intr.interest_category)

        # Academic readiness signal (normalized 0..1)
        avg_m = academic_ctx['avg_marks']
        academic_signal = min(max((avg_m or 65.0) / 100.0, 0.35), 1.0)
        if academic_ctx['weak_subjects']:
            prereqs_needed.append(
                f"Strengthen academic foundations in: {', '.join(academic_ctx['weak_subjects'][:2])}"
            )

        # Combine components into a transparent 0-100 matching estimate
        tfidf_sim = career_sims[idx] if idx < len(career_sims) else 0.0
        raw_score = (
            0.55 * skill_coverage
            + 0.20 * interest_score
            + 0.15 * min(tfidf_sim * 1.8, 1.0)
            + 0.10 * academic_signal
        ) * 100.0
        match_score = round(min(max(raw_score, 12.0), 96.0), 1)

        # Build clear, honest explanation
        reasons = []
        if matched:
            ver_names = [m['skill'] for m in matched if m['verified']]
            self_names = [m['skill'] for m in matched if not m['verified']]
            if ver_names:
                reasons.append(f"Backed by verified skills: {', '.join(ver_names[:4])}.")
            if self_names:
                reasons.append(
                    f"Self-declared skills ({', '.join(self_names[:3])}) contributed at reduced weight pending faculty/project verification."
                )
        else:
            reasons.append("No matching skills recorded yet; scored using interests, projects, and academic profile.")

        if matched_interest_labels:
            reasons.append(f"Directly aligns with your stated interest in {', '.join(matched_interest_labels)}.")
        if academic_ctx['strong_subjects']:
            reasons.append(f"Supported by strong grades in {', '.join(academic_ctx['strong_subjects'][:3])}.")
        if missing:
            core_miss = [m['skill'] for m in missing if m['importance'] == 'Core']
            if core_miss:
                reasons.append(f"Priority skill gaps to bridge: {', '.join(core_miss[:3])}.")

        career_results.append(
            {
                'career': career,
                'match_score': match_score,
                'matched_skills': matched,
                'missing_skills': missing,
                'prerequisites_needed': prereqs_needed,
                'explanation': ' '.join(reasons),
                'verified_hits': verified_hits,
                'self_only_hits': self_only_hits,
            }
        )

    career_results.sort(key=lambda x: x['match_score'], reverse=True)
    top_careers = career_results[:5]

    # Collect target missing skills from top 3 primary careers for course matching
    priority_missing_names = {}
    for c_res in top_careers[:3]:
        for m in c_res['missing_skills']:
            weight = 2.0 if m['importance'] == 'Core' else (1.4 if m['importance'] == 'Important' else 1.0)
            priority_missing_names[m['skill']] = max(priority_missing_names.get(m['skill'], 0.0), weight)

    courses = list(
        Course.objects.all().prefetch_related('taught_skills__skill', 'prerequisite_skills')
    )
    course_docs = [
        f"{c.name} {c.provider} {c.description} {c.prerequisites} "
        + ' '.join(ts.skill.name for ts in c.taught_skills.all())
        for c in courses
    ]
    course_sims = _compute_tfidf_similarities(student_text, course_docs)

    course_results = []
    for idx, course in enumerate(courses):
        taught = [ts.skill for ts in course.taught_skills.all()]
        prereq_skills = list(course.prerequisite_skills.all())

        skills_to_learn = []
        already_known = []
        gap_fill_score = 0.0
        for sk in taught:
            if sk.name in priority_missing_names:
                gap_fill_score += priority_missing_names[sk.name]
                skills_to_learn.append({'skill': sk.name, 'importance': 'Closes Career Gap'})
            elif sk.id not in skill_map:
                gap_fill_score += 0.6
                skills_to_learn.append({'skill': sk.name, 'importance': 'New Skill'})
            else:
                already_known.append(
                    {
                        'skill': sk.name,
                        'source': skill_map[sk.id]['source_type'],
                        'verified': skill_map[sk.id]['verified'],
                    }
                )

        prereqs_needed = []
        prereq_met_count = 0
        for psk in prereq_skills:
            if psk.id in skill_map:
                prereq_met_count += 1
                already_known.append(
                    {
                        'skill': f"Prerequisite: {psk.name}",
                        'source': skill_map[psk.id]['source_type'],
                        'verified': skill_map[psk.id]['verified'],
                    }
                )
            else:
                prereqs_needed.append(f"Missing prerequisite skill: {psk.name}")
        if not prereq_skills and course.prerequisites:
            prereqs_needed.append(course.prerequisites)

        prereq_readiness = (
            prereq_met_count / len(prereq_skills) if prereq_skills else (1.0 if course.difficulty_level == 'Beginner' else 0.75)
        )
        tfidf_sim = course_sims[idx] if idx < len(course_sims) else 0.0
        norm_gap = min(gap_fill_score / 4.0, 1.0)
        raw_course_score = (0.55 * norm_gap + 0.25 * prereq_readiness + 0.20 * min(tfidf_sim * 1.8, 1.0)) * 100.0
        match_score = round(min(max(raw_course_score, 15.0), 95.0), 1)

        c_reasons = []
        gap_closed = [s['skill'] for s in skills_to_learn if s['importance'] == 'Closes Career Gap']
        if gap_closed:
            c_reasons.append(f"Directly bridges missing skills for your top career paths: {', '.join(gap_closed[:4])}.")
        elif skills_to_learn:
            c_reasons.append(f"Builds new capabilities in {', '.join(s['skill'] for s in skills_to_learn[:3])}.")
        else:
            c_reasons.append(f"Reinforces and deepens your knowledge in {course.name}.")

        if prereqs_needed:
            c_reasons.append(f"Prerequisites to note: {'; '.join(prereqs_needed[:2])}.")
        else:
            c_reasons.append("You meet the foundational prerequisites to start right away.")

        course_results.append(
            {
                'course': course,
                'match_score': match_score,
                'matched_skills': already_known,
                'missing_skills': skills_to_learn,
                'prerequisites_needed': prereqs_needed,
                'explanation': ' '.join(c_reasons),
            }
        )

    course_results.sort(key=lambda x: x['match_score'], reverse=True)
    top_courses = course_results[:6]

    summary_notes = (
        f"Evaluated {len(skill_map)} student skills ({verified_count} verified/faculty-assessed, "
        f"{self_only_count} self-declared), {len(interests)} interest preferences, and "
        f"academic average ({academic_ctx['avg_marks'] if academic_ctx['avg_marks'] is not None else 'N/A'}%). "
        + DISCLAIMER_TEXT
    )

    snapshot = {
        'avg_marks': academic_ctx['avg_marks'],
        'attendance_pct': academic_ctx['attendance_pct'],
        'verified_skills_count': verified_count,
        'self_declared_skills_count': self_only_count,
        'interests': [i.interest_category for i in interests],
        'disclaimer': DISCLAIMER_TEXT,
    }

    recommendation = Recommendation.objects.create(
        student=student,
        algorithm_version=ALGORITHM_VERSION,
        summary_notes=summary_notes,
        profile_snapshot=snapshot,
    )

    for rank_idx, c_res in enumerate(top_careers, start=1):
        RecommendationItem.objects.create(
            recommendation=recommendation,
            item_type=RecommendationItem.TYPE_CAREER,
            career=c_res['career'],
            match_score=Decimal(str(c_res['match_score'])),
            is_primary=(rank_idx <= 3),
            rank=rank_idx,
            matched_skills=c_res['matched_skills'],
            missing_skills=c_res['missing_skills'],
            prerequisites_needed=c_res['prerequisites_needed'],
            explanation=c_res['explanation'],
        )

    for rank_idx, cr_res in enumerate(top_courses, start=1):
        RecommendationItem.objects.create(
            recommendation=recommendation,
            item_type=RecommendationItem.TYPE_COURSE,
            course=cr_res['course'],
            match_score=Decimal(str(cr_res['match_score'])),
            is_primary=(rank_idx <= 3),
            rank=rank_idx,
            matched_skills=cr_res['matched_skills'],
            missing_skills=cr_res['missing_skills'],
            prerequisites_needed=cr_res['prerequisites_needed'],
            explanation=cr_res['explanation'],
        )

    return recommendation
