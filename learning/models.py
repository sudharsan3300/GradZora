from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from career_guidance.models import Career
from skills.models import Skill
from students.models import Student


class LearningRoadmap(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='learning_roadmaps',
    )
    target_career = models.ForeignKey(
        Career,
        on_delete=models.CASCADE,
        related_name='roadmaps',
    )
    title = models.CharField(max_length=160, blank=True, default='')
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-is_active', '-created_date']

    @property
    def completion_percentage(self):
        goals = list(self.goals.all())
        if not goals:
            return 0
        done = sum(1 for g in goals if g.status == RoadmapGoal.STATUS_COMPLETED)
        in_prog = sum(1 for g in goals if g.status == RoadmapGoal.STATUS_IN_PROGRESS)
        return round(((done + 0.5 * in_prog) / len(goals)) * 100)

    def __str__(self):
        return self.title or f"{self.student.register_number} - {self.target_career.name} Roadmap"


class RoadmapGoal(models.Model):
    STATUS_PENDING = 'Pending'
    STATUS_IN_PROGRESS = 'In Progress'
    STATUS_COMPLETED = 'Completed'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_COMPLETED, 'Completed'),
    ]

    roadmap = models.ForeignKey(
        LearningRoadmap,
        on_delete=models.CASCADE,
        related_name='goals',
    )
    step_order = models.PositiveIntegerField(default=1)
    goal = models.CharField(max_length=180)
    description = models.TextField(blank=True, default='')
    skill = models.ForeignKey(
        Skill,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='roadmap_goals',
    )
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    class Meta:
        ordering = ['step_order', 'id']

    def __str__(self):
        return f"{self.step_order}. {self.goal} ({self.status})"


class LearningResource(models.Model):
    TYPE_ARTICLE = 'Article'
    TYPE_VIDEO = 'Video'
    TYPE_COURSE = 'Course'
    TYPE_DOCS = 'Documentation'
    TYPE_PROJECT = 'Practice Project'
    RESOURCE_TYPES = [
        (TYPE_ARTICLE, 'Article / Guide'),
        (TYPE_VIDEO, 'Video Tutorial'),
        (TYPE_COURSE, 'Interactive Course'),
        (TYPE_DOCS, 'Official Documentation'),
        (TYPE_PROJECT, 'Hands-on Project'),
    ]

    title = models.CharField(max_length=180)
    url = models.URLField()
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name='learning_resources',
    )
    resource_type = models.CharField(max_length=25, choices=RESOURCE_TYPES, default=TYPE_COURSE)
    estimated_hours = models.PositiveIntegerField(default=4)
    difficulty = models.CharField(max_length=20, default='Beginner')

    class Meta:
        ordering = ['skill__name', 'title']

    def __str__(self):
        return f"{self.title} ({self.skill.name})"


class StudentProgress(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='learning_progress',
    )
    resource = models.ForeignKey(
        LearningResource,
        on_delete=models.CASCADE,
        related_name='student_progress',
    )
    progress_percentage = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    completion_date = models.DateField(null=True, blank=True)
    notes = models.CharField(max_length=220, blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'resource'],
                name='unique_student_resource_progress',
            )
        ]
        ordering = ['-updated_at']

    def save(self, *args, **kwargs):
        if self.progress_percentage >= 100 and not self.completion_date:
            self.completion_date = timezone.localdate()
        elif self.progress_percentage < 100:
            self.completion_date = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.register_number} - {self.resource.title}: {self.progress_percentage}%"
