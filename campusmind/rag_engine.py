import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from academics.models import Subject
from career_guidance.models import Career, Course
from learning.models import LearningResource
from placements.models import Internship, JobOpportunity
from skills.models import Skill

from .knowledge_seed import ensure_campusmind_knowledge
from .models import KnowledgeDocument


# Curated multi-intent training dataset for the Scikit-learn Intent Classifier
INTENT_TRAINING_SAMPLES = [
    # project_help
    ('how does this project work', 'project_help'),
    ('explain all portals in this system', 'project_help'),
    ('why is parent portal empty', 'project_help'),
    ('how do guardian link requests get verified', 'project_help'),
    ('how can my friend create an account and use the dashboard', 'project_help'),
    ('what does the placement officer portal do', 'project_help'),
    ('how to use campusmind ai assistant', 'project_help'),
    ('how are skills verified in this platform', 'project_help'),
    ('how do i add marks and attendance', 'project_help'),
    ('what is in the faculty mentoring hub', 'project_help'),
    # academic_progress
    ('what are my marks and average percentage', 'academic_progress'),
    ('show my attendance percentage and subject attendance', 'academic_progress'),
    ('am i below 75 percent attendance threshold', 'academic_progress'),
    ('summarize my academic progress and internal tests', 'academic_progress'),
    ('which subject has my lowest marks', 'academic_progress'),
    ('do i have any active attendance or risk alerts', 'academic_progress'),
    ('how did i perform in iat1 and iat2', 'academic_progress'),
    # prediction_explain
    ('explain my ai performance prediction', 'prediction_explain'),
    ('why is my risk level high or medium', 'prediction_explain'),
    ('how can i improve my predicted semester marks', 'prediction_explain'),
    ('what features affect my prediction score', 'prediction_explain'),
    ('explain the machine learning prediction accuracy mae and r2', 'prediction_explain'),
    ('suggest improvements based on my risk forecast', 'prediction_explain'),
    # concept_doubt
    ('explain database normalization 1nf 2nf 3nf bcnf', 'concept_doubt'),
    ('what is the difference between tcp and udp', 'concept_doubt'),
    ('explain overfitting bias variance tradeoff in machine learning', 'concept_doubt'),
    ('what are acid properties in dbms', 'concept_doubt'),
    ('explain bfs vs dfs and big o time complexity', 'concept_doubt'),
    ('how does mqtt work in embedded iot systems', 'concept_doubt'),
    ('what is b tree indexing in sql', 'concept_doubt'),
    ('explain osi 7 layers and https tls', 'concept_doubt'),
    # career_mentor
    ('analyze my skills projects and achievements', 'career_mentor'),
    ('what are my skill gaps for backend developer', 'career_mentor'),
    ('recommend career paths based on my profile', 'career_mentor'),
    ('suggest courses certifications and projects for me', 'career_mentor'),
    ('which career suits my verified skills and marks', 'career_mentor'),
    ('how do i move from self declared skills to verified skills', 'career_mentor'),
    # roadmap_generate
    ('generate a personalized learning roadmap for me', 'roadmap_generate'),
    ('create a step by step study plan for data scientist', 'roadmap_generate'),
    ('show my current learning roadmap progress and milestones', 'roadmap_generate'),
    ('build roadmap for full stack web developer', 'roadmap_generate'),
    # mock_interview
    ('conduct a technical mock interview for me', 'mock_interview'),
    ('ask me an hr behavioral interview question', 'mock_interview'),
    ('give me an aptitude or programming coding question', 'mock_interview'),
    ('start a mock interview for python backend role', 'mock_interview'),
    ('evaluate my interview answer and give feedback', 'mock_interview'),
    # resume_match
    ('analyze my resume against job requirements', 'resume_match'),
    ('compare my skills and resume with zoho backend intern', 'resume_match'),
    ('what keywords am i missing on my resume for this job', 'resume_match'),
    ('check if my resume matches software engineer eligibility', 'resume_match'),
    # placement_readiness
    ('track my placement readiness score', 'placement_readiness'),
    ('am i ready for campus placements and internships', 'placement_readiness'),
    ('show my job applications and scheduled interviews', 'placement_readiness'),
    ('which internships or jobs match my skills best', 'placement_readiness'),
]


@lru_cache(maxsize=1)
def get_trained_intent_classifier():
    """Train and cache a Scikit-learn TF-IDF + LinearSVC intent classifier."""
    texts = [t for t, _ in INTENT_TRAINING_SAMPLES]
    labels = [lbl for _, lbl in INTENT_TRAINING_SAMPLES]
    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
        ('clf', LinearSVC(C=1.2, random_state=42)),
    ])
    pipeline.fit(texts, labels)
    return pipeline


def classify_intent(query, mode='academic'):
    """Predict the primary intent and confidence score using the trained Scikit-learn model."""
    clf = get_trained_intent_classifier()
    q = (query or '').strip()
    if not q:
        return ('academic_progress' if mode == 'academic' else ('career_mentor' if mode == 'career' else 'placement_readiness')), 0.5

    pred = clf.predict([q])[0]
    decision = clf.decision_function([q])[0]
    top_margin = float(np.max(decision)) if hasattr(decision, '__len__') else float(decision)
    confidence = round(1.0 / (1.0 + np.exp(-top_margin)), 2)

    # Mode-aware disambiguation when confidence is modest
    ql = q.lower()
    if any(w in ql for w in ('project', 'portal', 'page', 'empty', 'friend', 'register', 'guardian', 'campusmind')):
        return 'project_help', max(confidence, 0.85)
    if any(w in ql for w in ('roadmap', 'study plan', 'milestone')):
        return 'roadmap_generate', max(confidence, 0.85)
    if any(w in ql for w in ('mock interview', 'interview question', 'aptitude', 'coding question', 'hr question')):
        return 'mock_interview', max(confidence, 0.85)
    if any(w in ql for w in ('resume', 'cv', 'job description', 'jd')):
        return 'resume_match', max(confidence, 0.85)
    return pred, confidence


def retrieve_rag_context(query, mode='academic', top_k=4):
    """
    Retrieve top-k relevant institutional/academic/career/placement chunks
    using TF-IDF cosine similarity over live Django models + KnowledgeDocuments.
    """
    ensure_campusmind_knowledge()
    corpus_items = []

    for doc in KnowledgeDocument.objects.filter(is_active=True):
        corpus_items.append({
            'id': f'doc:{doc.id}',
            'title': doc.title,
            'category': doc.category,
            'source': doc.source_ref or 'Knowledge Base',
            'text': f"{doc.title}. {doc.tags}. {doc.content}",
            'snippet': doc.content,
        })

    for career in Career.objects.filter(is_active=True).prefetch_related('required_skills__skill'):
        skills_str = ', '.join(cs.skill.name for cs in career.required_skills.all())
        body = f"{career.name} ({career.domain}). {career.description} Required skills: {skills_str}. Salary: {career.average_salary}. Outlook: {career.demand_outlook}."
        corpus_items.append({
            'id': f'career:{career.id}',
            'title': f'Career: {career.name}',
            'category': 'Career',
            'source': 'Career Catalog',
            'text': body,
            'snippet': body,
        })

    for course in Course.objects.prefetch_related('taught_skills__skill')[:30]:
        taught = ', '.join(cs.skill.name for cs in course.taught_skills.all())
        body = f"{course.name} by {course.provider} ({course.difficulty_level}, {course.duration}). Teaches: {taught}. Prerequisites: {course.prerequisites or 'None'}. {course.description}"
        corpus_items.append({
            'id': f'course:{course.id}',
            'title': f'Course: {course.name}',
            'category': 'Course',
            'source': course.provider,
            'text': body,
            'snippet': body,
        })

    for sub in Subject.objects.all()[:30]:
        body = f"Subject {sub.subject_code} - {sub.subject_name} (Dept: {sub.department}, Year {sub.year} Sem {sub.semester}, {sub.credits} credits, {sub.course_type})."
        corpus_items.append({
            'id': f'subject:{sub.id}',
            'title': f'{sub.subject_code}: {sub.subject_name}',
            'category': 'Academic',
            'source': 'Academic Curriculum',
            'text': body,
            'snippet': body,
        })

    for intern in Internship.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')[:15]:
        reqs = ', '.join(os.skill.name for os in intern.required_skills.all())
        body = f"Internship: {intern.role} at {intern.company.name} ({intern.duration}, Stipend: {intern.stipend}, Min Marks: {intern.min_marks_pct}%). Required skills: {reqs}. {intern.description}"
        corpus_items.append({
            'id': f'internship:{intern.id}',
            'title': f'Internship: {intern.company.name} - {intern.role}',
            'category': 'Placement',
            'source': 'Placements Board',
            'text': body,
            'snippet': body,
        })

    for job in JobOpportunity.objects.filter(is_active=True).select_related('company').prefetch_related('required_skills__skill')[:15]:
        reqs = ', '.join(os.skill.name for os in job.required_skills.all())
        body = f"Job: {job.job_role} at {job.company.name} (Package: {job.package}, Min Marks: {job.min_marks_pct}%). Required skills: {reqs}. {job.description}"
        corpus_items.append({
            'id': f'job:{job.id}',
            'title': f'Job: {job.company.name} - {job.job_role}',
            'category': 'Placement',
            'source': 'Placements Board',
            'text': body,
            'snippet': body,
        })

    if not corpus_items:
        return []

    texts = [item['text'] for item in corpus_items]
    vec = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
    matrix = vec.fit_transform(texts + [query])
    sims = cosine_similarity(matrix[-1], matrix[:-1])[0]

    # Small mode affinity boost
    mode_cat = {
        'academic': {'Academic', 'Institutional', 'Project_Guide'},
        'career': {'Career', 'Course', 'Project_Guide'},
        'placement': {'Placement', 'Career', 'Project_Guide'},
    }.get(mode, set())

    scored = []
    for idx, sim in enumerate(sims):
        item = corpus_items[idx]
        boost = 0.06 if item['category'] in mode_cat else 0.0
        final_score = float(sim) + boost
        if sim > 0.03:
            scored.append({
                **item,
                'score': round(float(sim), 3),
                '_rank': final_score,
            })

    scored.sort(key=lambda x: x['_rank'], reverse=True)
    for x in scored:
        x.pop('_rank', None)
    return scored[:top_k]


MOCK_QUESTION_BANK = {
    'Technical': [
        {
            'role_tag': 'Backend / SQL',
            'question': 'Explain database normalization (1NF, 2NF, 3NF) and how B+ Tree indexing improves SQL query performance. Mention one trade-off of adding too many indexes.',
            'topics': ['1nf', '2nf', '3nf', 'atomic', 'partial dependency', 'transitive', 'index', 'b+ tree', 'read', 'write overhead', 'insert'],
        },
        {
            'role_tag': 'Python / Django',
            'question': 'How does Django handle authentication and role-based permissions cleanly, and how do you avoid N+1 database queries using select_related and prefetch_related?',
            'topics': ['select_related', 'prefetch_related', 'foreignkey', 'manytomany', 'join', 'orm', 'permission', 'group', 'query'],
        },
        {
            'role_tag': 'Machine Learning',
            'question': 'What is the difference between overfitting and underfitting, and why should imputation and scaling be placed inside a Scikit-learn Pipeline during cross-validation?',
            'topics': ['overfitting', 'underfitting', 'bias', 'variance', 'data leakage', 'pipeline', 'cross validation', 'scaler', 'imputer'],
        },
        {
            'role_tag': 'Networks',
            'question': 'Compare TCP and UDP. Walk through the TCP 3-way handshake and give two real-world protocol examples for each.',
            'topics': ['tcp', 'udp', 'syn', 'syn-ack', 'ack', 'reliable', 'connectionless', 'http', 'dns', 'streaming'],
        },
    ],
    'HR': [
        {
            'role_tag': 'General HR',
            'question': 'Tell me about a challenging technical project or team conflict you faced, how you handled it using the STAR method, and what measurable result you achieved.',
            'topics': ['situation', 'task', 'action', 'result', 'team', 'communication', 'challenge', 'outcome', 'learned'],
        },
        {
            'role_tag': 'Growth Mindset',
            'question': 'What is one technical skill gap you noticed in your academic or project journey, and what concrete steps did you take to close it?',
            'topics': ['skill', 'gap', 'practice', 'project', 'course', 'feedback', 'improved', 'result'],
        },
    ],
    'Aptitude': [
        {
            'role_tag': 'Quantitative & Logic',
            'question': 'A student attends 42 out of 60 classes so far (70%). How many consecutive classes must they attend without missing any to reach at least 75% attendance? Show your equation and steps.',
            'topics': ['42', '60', '75%', '0.75', '12', 'consecutive', 'equation', '72', '54'],
        },
        {
            'role_tag': 'Probability & Time',
            'question': 'Two servers process a batch of API requests: Server A takes 6 hours alone and Server B takes 4 hours alone. How long will they take working together, and what if Server A pauses after 1 hour?',
            'topics': ['1/6', '1/4', '5/12', '2.4', '2 hours 24', 'rate', 'remaining', 'work'],
        },
    ],
    'Coding': [
        {
            'role_tag': 'DSA / Arrays',
            'question': 'Given an integer array nums and a target integer, describe and write clean pseudocode or Python to find indices of two numbers that add up to target in O(N) time. Explain time and space complexity.',
            'topics': ['hash map', 'dictionary', 'seen', 'complement', 'target - num', 'o(n)', 'space', 'loop'],
        },
        {
            'role_tag': 'DSA / Graphs & Trees',
            'question': 'How would you detect a cycle in a directed graph vs an undirected graph? Compare BFS and DFS approaches and state their time and space complexities.',
            'topics': ['dfs', 'bfs', 'visited', 'recursion stack', 'parent', 'o(v+e)', 'queue', 'cycle'],
        },
    ],
}


def pick_mock_question(interview_type='Technical', target_role='Software Developer', student_ctx=None):
    bank = MOCK_QUESTION_BANK.get(interview_type) or MOCK_QUESTION_BANK['Technical']
    # Personalize selection slightly using student's verified skills / weak subjects if available
    if student_ctx and interview_type == 'Technical':
        skills_text = ' '.join(s['name'].lower() for s in student_ctx.get('verified_skills', []))
        if 'machine learning' in skills_text:
            return bank[2]
        if 'django' in skills_text or 'python' in skills_text:
            return bank[1]
        if 'sql' in skills_text:
            return bank[0]
    idx = abs(hash(f"{interview_type}:{target_role}")) % len(bank)
    return bank[idx]


def evaluate_mock_answer(question_text, expected_topics, user_answer):
    """Evaluate a mock interview/aptitude/coding answer using TF-IDF + concept coverage."""
    answer = (user_answer or '').strip()
    if len(answer) < 10:
        return {
            'score': 10.0,
            'matched_topics': [],
            'missed_topics': expected_topics,
            'feedback': 'Your answer is too brief. Aim for a structured explanation covering the core concepts, trade-offs, and an example.',
        }

    answer_lower = answer.lower()
    matched = [t for t in expected_topics if t.lower() in answer_lower]
    missed = [t for t in expected_topics if t.lower() not in answer_lower]

    topic_ratio = (len(matched) / len(expected_topics)) if expected_topics else 0.5

    ref_text = f"{question_text} {' '.join(expected_topics)}"
    vec = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
    mat = vec.fit_transform([ref_text, answer])
    sim = float(cosine_similarity(mat[0], mat[1])[0][0])

    word_count = len(re.findall(r'\w+', answer))
    depth_score = min(word_count / 45.0, 1.0)

    raw_score = (topic_ratio * 0.55 + min(sim * 1.6, 1.0) * 0.25 + depth_score * 0.20) * 100.0
    score = round(max(15.0, min(raw_score, 98.0)), 1)

    feedback_parts = [f"Score: {score}/100."]
    if matched:
        feedback_parts.append(f"Strong coverage of key concepts: {', '.join(matched[:6])}.")
    if missed:
        feedback_parts.append(f"To strengthen your answer, explicitly address: {', '.join(missed[:5])}.")
    if word_count < 25:
        feedback_parts.append("Add a concrete example or complexity/metric outcome to make the response interview-ready.")
    else:
        feedback_parts.append("Good explanation depth and clarity.")

    return {
        'score': score,
        'matched_topics': matched,
        'missed_topics': missed,
        'feedback': ' '.join(feedback_parts),
    }


def analyze_resume_against_job(resume_text, jd_text, min_marks_pct=None, student_ctx=None):
    """Compare resume text (or live student portfolio) against a job description using TF-IDF + Skill matching."""
    all_skills = list(Skill.objects.all())
    resume_src = (resume_text or '').strip()
    if not resume_src and student_ctx:
        skill_names = [s['name'] for s in student_ctx.get('verified_skills', []) + student_ctx.get('self_skills', [])]
        proj_names = [f"{p['title']} {p['technologies']}" for p in student_ctx.get('projects', [])]
        cert_names = [c['name'] for c in student_ctx.get('certificates', [])]
        resume_src = f"Skills: {', '.join(skill_names)}. Projects: {'; '.join(proj_names)}. Certificates: {', '.join(cert_names)}."

    jd_src = (jd_text or '').strip()
    if not resume_src or not jd_src:
        return None

    resume_lower = resume_src.lower()
    jd_lower = jd_src.lower()

    jd_skills = [sk.name for sk in all_skills if sk.name.lower() in jd_lower or any(tok in jd_lower for tok in sk.name.lower().split(' & '))]
    matched_skills = [name for name in jd_skills if name.lower() in resume_lower or any(tok in resume_lower for tok in name.lower().split(' & '))]
    missing_skills = [name for name in jd_skills if name not in matched_skills]

    vec = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
    mat = vec.fit_transform([resume_src, jd_src])
    tfidf_sim = float(cosine_similarity(mat[0], mat[1])[0][0])

    skill_ratio = (len(matched_skills) / len(jd_skills)) if jd_skills else tfidf_sim
    overall_match = round(min((skill_ratio * 0.65 + min(tfidf_sim * 1.8, 1.0) * 0.35) * 100.0, 99.0), 1)

    marks_eligible = True
    if min_marks_pct is not None and student_ctx and student_ctx.get('avg_marks') is not None:
        marks_eligible = student_ctx['avg_marks'] >= float(min_marks_pct)

    return {
        'match_pct': overall_match,
        'tfidf_similarity': round(tfidf_sim * 100.0, 1),
        'required_skills_detected': jd_skills,
        'matched_skills': matched_skills,
        'missing_skills': missing_skills,
        'marks_eligible': marks_eligible,
        'min_marks_pct': float(min_marks_pct) if min_marks_pct is not None else None,
    }
