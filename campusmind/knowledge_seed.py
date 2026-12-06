from .models import KnowledgeDocument


DEFAULT_KNOWLEDGE_DOCUMENTS = [
    {
        'title': 'Platform Overview & All Portals Guide',
        'category': KnowledgeDocument.CATEGORY_PROJECT,
        'department': '',
        'tags': 'project, portals, dashboard, student, parent, faculty, placement, campusmind, guide',
        'source_ref': 'GradZora Architecture Guide',
        'content': (
            "GradZora (AI-Powered Student Development, Career Intelligence & Placement Platform) connects four role-based portals on top of unified Django + MySQL data:\n"
            "1. Universal Dashboard (/): Accessible to every signed-in user (Students, Parents, Faculty, Placement Officers, and Administrators), automatically scoped to the user's permitted records.\n"
            "2. Student Portal (/portal/student/): Displays academic average, attendance %, verified skills, portfolio assets, AI Career highlights, active Learning Roadmap, and placement applications.\n"
            "3. Parent / Guardian Portal (/portal/parent/): Displays verified ward marks, attendance compliance, AI risk alerts, faculty-approved activities, verified portfolio items, and active learning roadmap progress. Supports multi-ward switching.\n"
            "4. Faculty Mentoring Hub (/faculty/portal/): Shows assigned mentees, pending student activity verifications, and pending parent/guardian link approvals.\n"
            "5. Placement Officer Portal (/placements/officer/): Manages companies, internships, full-time job drives, student skill-match %, application pipeline (Applied -> Shortlisted -> Interview -> Selected), interviews, and offers.\n"
            "6. CampusMind AI (/assistant/): Conversational AI assistant with Academic, Career, and Placement modes backed by RAG and Scikit-learn engines."
        ),
    },
    {
        'title': 'Account Creation, Self-Registration & Guardian Verification',
        'category': KnowledgeDocument.CATEGORY_PROJECT,
        'department': '',
        'tags': 'register, signup, friend, account, parent, guardian, verification, empty',
        'source_ref': 'Identity & Access Governance',
        'content': (
            "Anyone (including classmates or colleagues) can create an account at /accounts/register/ by selecting Student, Parent / Guardian, Faculty, or Placement Officer:\n"
            "- Student registration links automatically to an existing Student record if the Register Number matches, or creates a new Student profile.\n"
            "- Parent registration creates a ParentProfile and optionally submits a GuardianStudent link request.\n"
            "- Why Parent Portal or Guardian Link Requests look empty: For student privacy, parent-student links stay in Pending status until verified by Faculty or Admin at /parents/guardians/ or in the Faculty Mentoring Hub (/faculty/portal/).\n"
            "- Demo Data: Administrators can run `python manage.py seed_demo` to populate sample students, marks, attendance, predictions, activities, careers, roadmaps, placements, and guardian links."
        ),
    },
    {
        'title': 'Attendance Policy & Academic Evaluation Rules',
        'category': KnowledgeDocument.CATEGORY_INSTITUTIONAL,
        'department': '',
        'tags': 'attendance, 75%, shortage, internal marks, semester marks, theory, lab, iat1, iat2',
        'source_ref': 'Academic Regulations',
        'content': (
            "Institutional Attendance & Marks Rules:\n"
            "- Minimum Attendance: 75% overall and subject-wise attendance is required for exam eligibility. On-Duty (OD) sessions count as attended. Attendance below 75% triggers a Warning alert; below 65% triggers a Critical alert.\n"
            "- Course Mark Limits by Subject Type:\n"
            "  * Theory: 40 Internal + 60 Semester = 100\n"
            "  * Theory cum Lab (Theory_Lab): 50 Internal + 50 Semester = 100\n"
            "  * Laboratory / Project: 60 Internal + 40 Semester = 100\n"
            "- Internal Assessments: IAT1 (Internal Assessment Test 1), IAT2 (Internal Assessment Test 2), and NonTest assessments feed the Explainable AI prediction model."
        ),
    },
    {
        'title': 'Explainable AI Performance Prediction Engine',
        'category': KnowledgeDocument.CATEGORY_INSTITUTIONAL,
        'department': '',
        'tags': 'prediction, risk, scikit-learn, linear regression, mae, rmse, r2, feature contributions',
        'source_ref': 'Predictions ML Engine',
        'content': (
            "The Performance Prediction module (/predictions/) uses a Scikit-learn pipeline (Median SimpleImputer + StandardScaler + LinearRegression) trained on historical completed Marks records with cross-validation (MAE, RMSE, R2):\n"
            "- Features used: Internal Marks %, Assessments %, Attendance %, Prior Subject Avg % (excluding current subject to avoid target leakage), Subject Credits, Semester Level, and Lab/Project Course indicator.\n"
            "- Performance Categories: >=85 Excellent (Low risk), 70-84.9 Good (Low risk), 50-69.9 Average (Medium risk), <50 At Risk (High risk). Attendance <65% elevates Low risk to Medium watch.\n"
            "- Feature contributions show exact mark-point impact (+/-) so students know whether attendance, internal marks, or assessments are helping or hurting their forecast."
        ),
    },
    {
        'title': 'Skills Verification & Hybrid Career Recommendation Engine',
        'category': KnowledgeDocument.CATEGORY_CAREER,
        'department': '',
        'tags': 'skills, verification, portfolio, career, recommendation, tfidf, roadmap, trust weight',
        'source_ref': 'Career & Skill Intelligence',
        'content': (
            "Skill Trust Tiers (/skills/):\n"
            "- Self-Declared (trust weight 0.50): Added by student without proof.\n"
            "- Evidence-Verified (trust weight 0.95): Automatically promoted when Faculty approves a StudentActivity, Project, or Certificate.\n"
            "- Faculty-Assessed (trust weight 1.00): Scored 0-100 directly by Faculty.\n"
            "AI Career Studio (/career/) combines SkillGraph overlap, TF-IDF cosine similarity across skills/projects/interests/strong subjects, and academic average to recommend primary & alternative Careers and Courses with matched vs missing skills and prerequisites.\n"
            "Learning Roadmaps (/learning/) convert a target Career into ordered milestones with target dates and curated resources."
        ),
    },
    {
        'title': 'DBMS Concepts: Normalization, ACID & Indexing',
        'category': KnowledgeDocument.CATEGORY_ACADEMIC,
        'department': 'CSE',
        'tags': 'dbms, normalization, 1nf, 2nf, 3nf, bcnf, acid, sql, indexing, b-tree, joins',
        'source_ref': 'CS3501 Academic Material',
        'content': (
            "Database Management Systems Core Concepts:\n"
            "- Normalization reduces redundancy and anomalies: 1NF (atomic values, no repeating groups), 2NF (no partial dependency on composite primary key), 3NF (no transitive dependency of non-key attributes on key), BCNF (every determinant is a candidate key).\n"
            "- ACID Properties: Atomicity (all-or-nothing), Consistency (valid state transitions), Isolation (concurrent transactions don't corrupt each other), Durability (committed data survives crashes).\n"
            "- Indexing: B+ Tree indexes speed up range and equality lookups (O(log N)) at the cost of extra write overhead on INSERT/UPDATE. Use EXPLAIN to verify index usage and avoid full table scans on large joins."
        ),
    },
    {
        'title': 'Machine Learning Concepts: Bias-Variance, Cross-Validation & Metrics',
        'category': KnowledgeDocument.CATEGORY_ACADEMIC,
        'department': 'CSE',
        'tags': 'machine learning, overfitting, underfitting, bias, variance, cross validation, mae, rmse, r2, regression, classification',
        'source_ref': 'CS3502 Academic Material',
        'content': (
            "Machine Learning Fundamentals:\n"
            "- Bias-Variance Tradeoff: High bias (underfitting) misses underlying patterns on both train and test sets. High variance (overfitting) memorizes training noise and performs poorly on unseen data. Regularization (L1/L2), cross-validation, and more data reduce overfitting.\n"
            "- Cross-Validation (K-Fold / Leave-One-Out): Evaluates generalization across multiple splits and prevents data leakage when preprocessing (scaling/imputation) is inside a Scikit-learn Pipeline.\n"
            "- Regression Metrics: MAE (average absolute error in target units), RMSE (penalizes large errors), R2 (proportion of variance explained, closer to 1.0 is better)."
        ),
    },
    {
        'title': 'Computer Networks Concepts: OSI Model, TCP vs UDP & HTTP',
        'category': KnowledgeDocument.CATEGORY_ACADEMIC,
        'department': 'CSE',
        'tags': 'networks, osi, tcp, udp, http, https, dns, ip, subnetting, three way handshake',
        'source_ref': 'CS3503 Academic Material',
        'content': (
            "Computer Networks Essentials:\n"
            "- OSI 7 Layers: Physical, Data Link, Network (IP routing), Transport (TCP/UDP), Session, Presentation, Application (HTTP, DNS, SMTP).\n"
            "- TCP vs UDP: TCP is connection-oriented (3-way handshake SYN, SYN-ACK, ACK), reliable, ordered, with congestion control (used by HTTP/HTTPS, SSH). UDP is connectionless, low-overhead, unordered (used by DNS, video streaming, VoIP).\n"
            "- HTTP/HTTPS: Stateless request-response protocol; HTTPS adds TLS encryption, integrity, and server authentication."
        ),
    },
    {
        'title': 'Data Structures, Algorithms & Time Complexity Guide',
        'category': KnowledgeDocument.CATEGORY_ACADEMIC,
        'department': 'CSE',
        'tags': 'dsa, big o, time complexity, array, hash map, tree, graph, bfs, dfs, dynamic programming, sorting',
        'source_ref': 'Core CS Interview & Course Notes',
        'content': (
            "DSA Complexity & Pattern Reference:\n"
            "- Hash Map / Set: O(1) average lookup/insert; ideal for Two Sum, frequency counting, deduplication.\n"
            "- Binary Search: O(log N) on sorted arrays or monotonic search spaces.\n"
            "- Trees & Graphs: BFS uses a queue for shortest unweighted path O(V+E); DFS uses recursion/stack for cycle detection, topological sort, and connected components.\n"
            "- Sorting: Merge Sort / Timsort O(N log N) stable; QuickSort O(N log N) average, O(N^2) worst.\n"
            "- Dynamic Programming: Break into overlapping subproblems + optimal substructure (memoization or tabulation)."
        ),
    },
    {
        'title': 'Embedded Systems, Microcontrollers & IoT Architecture',
        'category': KnowledgeDocument.CATEGORY_ACADEMIC,
        'department': 'ECE',
        'tags': 'embedded, iot, esp32, mqtt, uart, spi, i2c, rtos, microcontroller, sensor',
        'source_ref': 'EC3501 Academic Material',
        'content': (
            "Embedded Systems & IoT Fundamentals:\n"
            "- Communication Protocols: UART (asynchronous 2-wire TX/RX), SPI (fast synchronous full-duplex master-slave with MOSI/MISO/SCLK/CS), I2C (2-wire SDA/SCL multi-device bus with addressing).\n"
            "- IoT Messaging: MQTT is a lightweight publish-subscribe protocol over TCP/IP ideal for constrained sensors (QoS 0, 1, 2). HTTP REST is heavier but great for cloud API integration.\n"
            "- Real-Time Design: Keep Interrupt Service Routines (ISRs) short, avoid blocking delays inside ISRs, and use volatile for shared flags."
        ),
    },
    {
        'title': 'Placement Readiness, Mock Interviews & Resume Optimization Guide',
        'category': KnowledgeDocument.CATEGORY_PLACEMENT,
        'department': '',
        'tags': 'placement, interview, hr, star, technical, aptitude, resume, ats, shortlist, readiness',
        'source_ref': 'Training & Placement Cell Handbook',
        'content': (
            "Placement Preparation & Interview Coaching:\n"
            "- Technical Interviews: Clarify constraints first, explain brute-force then optimal complexity (Time/Space), write clean modular code, and test edge cases.\n"
            "- HR Behavioral Answers (STAR Method): Structure answers as Situation, Task, Action (what YOU did), and Result (measurable outcome).\n"
            "- Resume Matching: Tailor project bullets with action verbs + metrics (e.g., 'Reduced API latency by 35% using SQL indexing'), include verified skills matching the job description, and check minimum marks eligibility (>= 60%-70%).\n"
            "- Placement Pipeline (/placements/): Saved -> Applied -> Shortlisted -> Interview -> Selected/Rejected. Readiness improves with >=75% attendance, strong marks average, verified skills, and completed portfolio projects."
        ),
    },
]


def ensure_campusmind_knowledge():
    """Idempotently seed RAG knowledge documents without touching existing custom docs."""
    for doc in DEFAULT_KNOWLEDGE_DOCUMENTS:
        KnowledgeDocument.objects.update_or_create(
            title=doc['title'],
            defaults={
                'category': doc['category'],
                'department': doc['department'],
                'content': doc['content'],
                'tags': doc['tags'],
                'source_ref': doc['source_ref'],
                'is_active': True,
            },
        )
