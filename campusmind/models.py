from django.contrib.auth.models import User
from django.db import models

from students.models import Student


class KnowledgeDocument(models.Model):
    CATEGORY_ACADEMIC = 'Academic'
    CATEGORY_CAREER = 'Career'
    CATEGORY_PLACEMENT = 'Placement'
    CATEGORY_PROJECT = 'Project_Guide'
    CATEGORY_INSTITUTIONAL = 'Institutional'

    CATEGORY_CHOICES = [
        (CATEGORY_ACADEMIC, 'Academic & Technical Concepts'),
        (CATEGORY_CAREER, 'Career & Skill Guidance'),
        (CATEGORY_PLACEMENT, 'Placement & Interview Prep'),
        (CATEGORY_PROJECT, 'Platform & Project Guide'),
        (CATEGORY_INSTITUTIONAL, 'Institutional Policies & Rules'),
    ]

    title = models.CharField(max_length=180, unique=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default=CATEGORY_ACADEMIC)
    department = models.CharField(max_length=50, blank=True, default='')
    content = models.TextField()
    tags = models.CharField(max_length=250, blank=True, default='')
    source_ref = models.CharField(max_length=160, blank=True, default='Institutional Knowledge Base')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'title']

    def __str__(self):
        return f"[{self.category}] {self.title}"


class AIConversation(models.Model):
    MODE_ACADEMIC = 'academic'
    MODE_CAREER = 'career'
    MODE_PLACEMENT = 'placement'
    MODE_CHOICES = [
        (MODE_ACADEMIC, 'Academic Assistant'),
        (MODE_CAREER, 'Career & Growth Mentor'),
        (MODE_PLACEMENT, 'Placement Readiness Coach'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='campusmind_conversations',
    )
    target_student = models.ForeignKey(
        Student,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='campusmind_conversations',
    )
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default=MODE_ACADEMIC)
    title = models.CharField(max_length=160, default='New CampusMind Session')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.user.username} ({self.mode}): {self.title}"


class AIMessage(models.Model):
    ROLE_USER = 'user'
    ROLE_ASSISTANT = 'assistant'
    ROLE_CHOICES = [
        (ROLE_USER, 'User'),
        (ROLE_ASSISTANT, 'CampusMind AI'),
    ]

    conversation = models.ForeignKey(
        AIConversation,
        on_delete=models.CASCADE,
        related_name='messages',
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    mode = models.CharField(max_length=20, choices=AIConversation.MODE_CHOICES, default=AIConversation.MODE_ACADEMIC)
    content = models.TextField()
    sources_json = models.JSONField(default=list, blank=True)
    engine_label = models.CharField(max_length=80, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f"[{self.role}] {self.content[:60]}"


class MockInterviewSession(models.Model):
    TYPE_TECHNICAL = 'Technical'
    TYPE_HR = 'HR'
    TYPE_APTITUDE = 'Aptitude'
    TYPE_CODING = 'Coding'
    TYPE_CHOICES = [
        (TYPE_TECHNICAL, 'Technical Interview'),
        (TYPE_HR, 'HR & Behavioral'),
        (TYPE_APTITUDE, 'Aptitude & Reasoning'),
        (TYPE_CODING, 'Programming & DSA'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='mock_interviews',
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mock_interviews',
    )
    interview_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_TECHNICAL)
    target_role = models.CharField(max_length=120, default='Software Developer')
    question_text = models.TextField()
    expected_topics = models.JSONField(default=list, blank=True)
    user_answer = models.TextField(blank=True, default='')
    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    evaluated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.interview_type} ({self.target_role})"
