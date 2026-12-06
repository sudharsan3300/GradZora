from activities.models import ActivityCategory
from career_guidance.models import Career, CareerSkill, Course, CourseSkill
from learning.models import LearningResource
from skills.models import Skill


DEFAULT_ACTIVITY_CATEGORIES = [
    ('Hackathons', '24-48 hour coding sprints and innovation challenges', '⚡'),
    ('Workshops', 'Hands-on technical bootcamps and seminars', '🛠'),
    ('Internships', 'Industry and research internship experiences', '💼'),
    ('Sports', 'Inter-collegiate and institutional sports events', '🏆'),
    ('Cultural activities', 'Music, debate, arts, and cultural fests', '🎭'),
    ('Volunteering', 'NSS, community outreach, and social initiatives', '🤝'),
    ('Paper presentations', 'Research papers, IEEE/conference publications', '📄'),
    ('Technical competitions', 'Competitive programming, robotics, and design contests', '🎯'),
]

DEFAULT_SKILLS = [
    ('Python', 'Programming', 'General-purpose programming, scripting, and backend logic'),
    ('Java', 'Programming', 'Object-oriented enterprise and backend programming'),
    ('JavaScript', 'Frontend', 'Modern ES6+ client-side and full-stack scripting'),
    ('HTML & CSS', 'Frontend', 'Semantic web markup, responsive CSS Grid/Flexbox, accessibility'),
    ('React', 'Frontend', 'Component-based interactive frontend web applications'),
    ('Django & REST APIs', 'Backend', 'Python web framework, ORM, authentication, and RESTful APIs'),
    ('SQL & Database Management', 'Database', 'Relational schema design, queries, joins, and indexing'),
    ('Git & GitHub', 'Cloud_DevOps', 'Version control, branching, pull requests, and collaboration'),
    ('Data Structures & Algorithms', 'Core_Engineering', 'Problem solving, complexity analysis, and algorithmic thinking'),
    ('Machine Learning', 'Data_AI', 'Supervised/unsupervised ML with scikit-learn and model evaluation'),
    ('Data Analysis & Pandas', 'Data_AI', 'Data cleaning, EDA, visualization, and statistical insights'),
    ('Docker & Cloud Basics', 'Cloud_DevOps', 'Containers, Linux CLI, CI/CD, and cloud deployment'),
    ('Cybersecurity Fundamentals', 'Security', 'Network security, OWASP top 10, cryptography, and threat analysis'),
    ('Networking & Linux', 'Security', 'TCP/IP, DNS, HTTP, shell scripting, and system administration'),
    ('Embedded C & IoT', 'Embedded', 'Microcontrollers, sensors, MQTT, and real-time hardware interfacing'),
    ('UI/UX Design', 'Frontend', 'Wireframing, prototyping, accessibility, and user research'),
    ('Communication & Teamwork', 'Soft_Skills', 'Technical writing, presentations, and cross-functional collaboration'),
]

DEFAULT_CAREERS = [
    {
        'name': 'Backend Developer',
        'domain': 'Backend Engineering',
        'description': 'Design scalable server-side APIs, relational databases, authentication, and cloud-ready microservices.',
        'average_salary': '6 - 14 LPA',
        'demand_outlook': 'Very High Demand',
        'skills': [
            ('Python', 'Core', 1.0),
            ('SQL & Database Management', 'Core', 1.0),
            ('Django & REST APIs', 'Core', 1.0),
            ('Git & GitHub', 'Important', 0.8),
            ('Data Structures & Algorithms', 'Important', 0.8),
            ('Docker & Cloud Basics', 'Nice to Have', 0.5),
        ],
    },
    {
        'name': 'Full-Stack Web Developer',
        'domain': 'Full-Stack Web',
        'description': 'Build complete end-to-end web products combining accessible frontend interfaces with secure backend APIs.',
        'average_salary': '5.5 - 13 LPA',
        'demand_outlook': 'Very High Demand',
        'skills': [
            ('HTML & CSS', 'Core', 1.0),
            ('JavaScript', 'Core', 1.0),
            ('React', 'Important', 0.8),
            ('Python', 'Important', 0.8),
            ('Django & REST APIs', 'Important', 0.8),
            ('SQL & Database Management', 'Core', 0.9),
            ('Git & GitHub', 'Important', 0.7),
        ],
    },
    {
        'name': 'Data Scientist / ML Engineer',
        'domain': 'Data Science & AI',
        'description': 'Extract insights from complex datasets and build explainable predictive machine learning pipelines.',
        'average_salary': '7 - 16 LPA',
        'demand_outlook': 'Rapid Growth',
        'skills': [
            ('Python', 'Core', 1.0),
            ('Data Analysis & Pandas', 'Core', 1.0),
            ('Machine Learning', 'Core', 1.0),
            ('SQL & Database Management', 'Important', 0.8),
            ('Data Structures & Algorithms', 'Nice to Have', 0.5),
            ('Communication & Teamwork', 'Important', 0.6),
        ],
    },
    {
        'name': 'Cloud & DevOps Engineer',
        'domain': 'Cloud & DevOps',
        'description': 'Automate CI/CD pipelines, container orchestration, infrastructure reliability, and cloud deployments.',
        'average_salary': '6.5 - 15 LPA',
        'demand_outlook': 'High Demand',
        'skills': [
            ('Docker & Cloud Basics', 'Core', 1.0),
            ('Networking & Linux', 'Core', 1.0),
            ('Git & GitHub', 'Core', 0.9),
            ('Python', 'Important', 0.7),
            ('SQL & Database Management', 'Nice to Have', 0.5),
        ],
    },
    {
        'name': 'Cybersecurity Analyst',
        'domain': 'Cybersecurity',
        'description': 'Safeguard systems, web applications, and enterprise networks through vulnerability assessment and threat defense.',
        'average_salary': '6 - 14 LPA',
        'demand_outlook': 'High Demand',
        'skills': [
            ('Cybersecurity Fundamentals', 'Core', 1.0),
            ('Networking & Linux', 'Core', 1.0),
            ('Python', 'Important', 0.7),
            ('SQL & Database Management', 'Nice to Have', 0.5),
        ],
    },
    {
        'name': 'Software Development Engineer (SDE)',
        'domain': 'Backend Engineering',
        'description': 'Solve core algorithmic and system-design challenges across high-throughput software platforms.',
        'average_salary': '7 - 18 LPA',
        'demand_outlook': 'Very High Demand',
        'skills': [
            ('Data Structures & Algorithms', 'Core', 1.0),
            ('Java', 'Core', 0.9),
            ('Python', 'Important', 0.8),
            ('SQL & Database Management', 'Important', 0.8),
            ('Git & GitHub', 'Important', 0.7),
            ('Communication & Teamwork', 'Nice to Have', 0.5),
        ],
    },
    {
        'name': 'Embedded & IoT Systems Engineer',
        'domain': 'Embedded & IoT',
        'description': 'Develop firmware, sensor networks, and edge-to-cloud IoT solutions for smart hardware.',
        'average_salary': '5 - 11 LPA',
        'demand_outlook': 'Steady Growth',
        'skills': [
            ('Embedded C & IoT', 'Core', 1.0),
            ('Networking & Linux', 'Important', 0.8),
            ('Python', 'Important', 0.7),
        ],
    },
    {
        'name': 'Frontend & UI/UX Engineer',
        'domain': 'UI/UX & Product',
        'description': 'Craft accessible, fast, human-centered web interfaces with modern CSS, JavaScript, and design systems.',
        'average_salary': '5 - 12 LPA',
        'demand_outlook': 'High Demand',
        'skills': [
            ('HTML & CSS', 'Core', 1.0),
            ('JavaScript', 'Core', 1.0),
            ('React', 'Core', 0.9),
            ('UI/UX Design', 'Core', 0.9),
            ('Git & GitHub', 'Important', 0.7),
        ],
    },
]

DEFAULT_COURSES = [
    {
        'name': 'Python & SQL Backend Foundations',
        'provider': 'NPTEL / SWAYAM',
        'duration': '8 Weeks',
        'difficulty_level': 'Beginner',
        'prerequisites': 'Basic programming logic',
        'prereq_skills': [],
        'taught_skills': ['Python', 'SQL & Database Management', 'Git & GitHub'],
        'url': 'https://nptel.ac.in/',
        'description': 'Hands-on mastery of Python programming, relational SQL schemas, and Git workflows.',
    },
    {
        'name': 'Production Django & RESTful API Engineering',
        'provider': 'Coursera / Meta',
        'duration': '6 Weeks',
        'difficulty_level': 'Intermediate',
        'prerequisites': 'Python & SQL fundamentals',
        'prereq_skills': ['Python', 'SQL & Database Management'],
        'taught_skills': ['Django & REST APIs', 'SQL & Database Management', 'Git & GitHub'],
        'url': 'https://www.coursera.org/',
        'description': 'Build secure multi-role web backends, REST APIs, and automated test suites with Django.',
    },
    {
        'name': 'Applied Machine Learning & Explainable AI',
        'provider': 'DeepLearning.AI / Coursera',
        'duration': '8 Weeks',
        'difficulty_level': 'Intermediate',
        'prerequisites': 'Python and basic statistics',
        'prereq_skills': ['Python'],
        'taught_skills': ['Machine Learning', 'Data Analysis & Pandas'],
        'url': 'https://www.coursera.org/',
        'description': 'Learn scikit-learn pipelines, cross-validation, regression/classification, and model explainability.',
    },
    {
        'name': 'Modern Frontend with HTML, CSS, JavaScript & React',
        'provider': 'freeCodeCamp',
        'duration': '10 Weeks',
        'difficulty_level': 'Beginner',
        'prerequisites': 'None',
        'prereq_skills': [],
        'taught_skills': ['HTML & CSS', 'JavaScript', 'React', 'UI/UX Design'],
        'url': 'https://www.freecodecamp.org/',
        'description': 'Build accessible, responsive interfaces and component-driven React apps.',
    },
    {
        'name': 'Data Structures & Algorithms Interview Track',
        'provider': 'GeeksforGeeks / LeetCode Studio',
        'duration': '8 Weeks',
        'difficulty_level': 'Intermediate',
        'prerequisites': 'Python or Java basics',
        'prereq_skills': ['Python'],
        'taught_skills': ['Data Structures & Algorithms', 'Java'],
        'url': 'https://leetcode.com/',
        'description': 'Arrays, trees, graphs, dynamic programming, and technical interview preparation.',
    },
    {
        'name': 'Docker, Linux & Cloud Deployment Bootcamp',
        'provider': 'Linux Foundation / edX',
        'duration': '6 Weeks',
        'difficulty_level': 'Intermediate',
        'prerequisites': 'Basic CLI comfort',
        'prereq_skills': [],
        'taught_skills': ['Docker & Cloud Basics', 'Networking & Linux', 'Git & GitHub'],
        'url': 'https://www.edx.org/',
        'description': 'Containerize applications, configure Linux servers, and ship automated CI/CD pipelines.',
    },
    {
        'name': 'Web Application Security & Ethical Defense',
        'provider': 'TryHackMe / Cisco NetAcad',
        'duration': '6 Weeks',
        'difficulty_level': 'Intermediate',
        'prerequisites': 'Networking & Linux basics',
        'prereq_skills': ['Networking & Linux'],
        'taught_skills': ['Cybersecurity Fundamentals', 'Networking & Linux'],
        'url': 'https://www.netacad.com/',
        'description': 'Understand OWASP vulnerabilities, network defense, and secure authentication design.',
    },
    {
        'name': 'Embedded Systems & Smart IoT Lab',
        'provider': 'NPTEL',
        'duration': '8 Weeks',
        'difficulty_level': 'Intermediate',
        'prerequisites': 'C programming basics',
        'prereq_skills': [],
        'taught_skills': ['Embedded C & IoT', 'Networking & Linux'],
        'url': 'https://nptel.ac.in/',
        'description': 'Interfacing microcontrollers, sensors, and telemetry protocols for connected hardware.',
    },
]

DEFAULT_RESOURCES = [
    ('Official Python Tutorial', 'https://docs.python.org/3/tutorial/', 'Python', 'Documentation', 8, 'Beginner'),
    ('SQLBolt Interactive SQL Lessons', 'https://sqlbolt.com/', 'SQL & Database Management', 'Course', 5, 'Beginner'),
    ('Django Official Polls & Auth Tutorial', 'https://docs.djangoproject.com/en/stable/intro/tutorial01/', 'Django & REST APIs', 'Documentation', 10, 'Intermediate'),
    ('Pro Git Handbook & Branching Lab', 'https://git-scm.com/book/en/v2', 'Git & GitHub', 'Article', 4, 'Beginner'),
    ('Scikit-Learn User Guide & Pipelines', 'https://scikit-learn.org/stable/user_guide.html', 'Machine Learning', 'Documentation', 12, 'Intermediate'),
    ('Pandas Getting Started Tutorials', 'https://pandas.pydata.org/docs/getting_started/intro_tutorials/', 'Data Analysis & Pandas', 'Documentation', 6, 'Beginner'),
    ('MDN Web Docs: Responsive Design & Accessibility', 'https://developer.mozilla.org/en-US/docs/Learn', 'HTML & CSS', 'Documentation', 8, 'Beginner'),
    ('JavaScript.info Modern JS Guide', 'https://javascript.info/', 'JavaScript', 'Article', 10, 'Beginner'),
    ('React Official Tic-Tac-Toe & Thinking in React', 'https://react.dev/learn', 'React', 'Documentation', 8, 'Intermediate'),
    ('NeetCode DSA Roadmap Practice', 'https://neetcode.io/roadmap', 'Data Structures & Algorithms', 'Practice Project', 15, 'Intermediate'),
    ('Docker Getting Started Workshop', 'https://docs.docker.com/get-started/', 'Docker & Cloud Basics', 'Practice Project', 6, 'Intermediate'),
    ('OWASP Top 10 Security Guide', 'https://owasp.org/www-project-top-ten/', 'Cybersecurity Fundamentals', 'Article', 5, 'Intermediate'),
]


def ensure_curated_catalog():
    """Idempotently ensure reference categories, skills, careers, courses, and resources exist."""
    for name, desc, icon in DEFAULT_ACTIVITY_CATEGORIES:
        ActivityCategory.objects.get_or_create(
            name=name,
            defaults={'description': desc, 'icon': icon, 'is_active': True},
        )

    skill_objs = {}
    for name, cat, desc in DEFAULT_SKILLS:
        sk, _ = Skill.objects.get_or_create(
            name=name,
            defaults={'category': cat, 'description': desc},
        )
        skill_objs[name] = sk

    for c_data in DEFAULT_CAREERS:
        career, _ = Career.objects.get_or_create(
            name=c_data['name'],
            defaults={
                'domain': c_data['domain'],
                'description': c_data['description'],
                'average_salary': c_data['average_salary'],
                'demand_outlook': c_data['demand_outlook'],
                'is_active': True,
            },
        )
        for s_name, imp, weight in c_data['skills']:
            sk = skill_objs.get(s_name)
            if sk:
                CareerSkill.objects.get_or_create(
                    career=career,
                    skill=sk,
                    defaults={'importance': imp, 'weight': weight},
                )

    for cr_data in DEFAULT_COURSES:
        course, _ = Course.objects.get_or_create(
            name=cr_data['name'],
            defaults={
                'provider': cr_data['provider'],
                'duration': cr_data['duration'],
                'difficulty_level': cr_data['difficulty_level'],
                'prerequisites': cr_data['prerequisites'],
                'url': cr_data['url'],
                'description': cr_data['description'],
            },
        )
        for p_name in cr_data['prereq_skills']:
            if p_name in skill_objs:
                course.prerequisite_skills.add(skill_objs[p_name])
        for t_name in cr_data['taught_skills']:
            if t_name in skill_objs:
                CourseSkill.objects.get_or_create(course=course, skill=skill_objs[t_name])

    for title, url, s_name, r_type, hrs, diff in DEFAULT_RESOURCES:
        sk = skill_objs.get(s_name)
        if sk:
            LearningResource.objects.get_or_create(
                title=title,
                skill=sk,
                defaults={
                    'url': url,
                    'resource_type': r_type,
                    'estimated_hours': hrs,
                    'difficulty': diff,
                },
            )
