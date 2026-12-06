from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from skills.models import Skill
from students.models import Student


class Career(models.Model):
    name = models.CharField(max_length=120, unique=True)
    domain = models.CharField(max_length=80, blank=True, default='Software & Technology')
    description = models.TextField()
    average_salary = models.CharField(max_length=80, blank=True, default='')
    demand_outlook = models.CharField(max_length=60, blank=True, default='High Growth')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Course(models.Model):
    LEVEL_CHOICES = [
        ('Beginner', 'Beginner'),
        ('Intermediate', 'Intermediate'),
        ('Advanced', 'Advanced'),
    ]

    name = models.CharField(max_length=160, unique=True)
    provider = models.CharField(max_length=100)
    duration = models.CharField(max_length=60)
    difficulty_level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='Beginner')
    prerequisites = models.TextField(blank=True, default='')
    prerequisite_skills = models.ManyToManyField(
        Skill,
        blank=True,
        related_name='prerequisite_for_courses',
    )
    url = models.URLField(blank=True, default='')
    description = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.provider})"


class CareerSkill(models.Model):
    IMPORTANCE_CORE = 'Core'
    IMPORTANCE_IMPORTANT = 'Important'
    IMPORTANCE_NICE = 'Nice to Have'
    IMPORTANCE_CHOICES = [
        (IMPORTANCE_CORE, 'Core Required'),
        (IMPORTANCE_IMPORTANT, 'Important'),
        (IMPORTANCE_NICE, 'Nice to Have'),
    ]

    career = models.ForeignKey(
        Career,
        on_delete=models.CASCADE,
        related_name='required_skills',
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name='career_requirements',
    )
    importance = models.CharField(max_length=20, choices=IMPORTANCE_CHOICES, default=IMPORTANCE_CORE)
    weight = models.DecimalField(max_digits=4, decimal_places=2, default=1.00)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['career', 'skill'],
                name='unique_career_skill',
            )
        ]
        ordering = ['-weight', 'skill__name']

    def __str__(self):
        return f"{self.career.name} -> {self.skill.name} ({self.importance})"


class CourseSkill(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='taught_skills',
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name='courses_teaching',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['course', 'skill'],
                name='unique_course_skill',
            )
        ]

    def __str__(self):
        return f"{self.course.name} teaches {self.skill.name}"


class StudentInterest(models.Model):
    INTEREST_CATEGORIES = [
        ('Backend Engineering', 'Backend Engineering & APIs'),
        ('Full-Stack Web', 'Full-Stack Web Development'),
        ('Data Science & AI', 'Data Science, ML & AI'),
        ('Cloud & DevOps', 'Cloud Architecture & DevOps'),
        ('Cybersecurity', 'Cybersecurity & Ethical Hacking'),
        ('Mobile Development', 'Mobile App Development'),
        ('Database & Data Engineering', 'Database & Data Engineering'),
        ('Embedded & IoT', 'Embedded Systems & IoT'),
        ('UI/UX & Product', 'UI/UX Design & Product Engineering'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='interests',
    )
    interest_category = models.CharField(max_length=60, choices=INTEREST_CATEGORIES)
    preference = models.IntegerField(
        default=4,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='Preference strength from 1 (Curious) to 5 (Top Priority)',
    )
    notes = models.CharField(max_length=200, blank=True, default='')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'interest_category'],
                name='unique_student_interest_category',
            )
        ]
        ordering = ['-preference', 'interest_category']

    def __str__(self):
        return f"{self.student.register_number} - {self.interest_category} ({self.preference}/5)"


class Recommendation(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='career_recommendations',
    )
    recommendation_date = models.DateTimeField(auto_now_add=True)
    algorithm_version = models.CharField(max_length=60, default='Hybrid-XAI-SkillGraph-v2.0')
    summary_notes = models.TextField(blank=True, default='')
    profile_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-recommendation_date']

    def __str__(self):
        return f"{self.student.register_number} - {self.algorithm_version} ({self.recommendation_date:%Y-%m-%d})"


class RecommendationItem(models.Model):
    TYPE_CAREER = 'Career'
    TYPE_COURSE = 'Course'
    ITEM_TYPES = [
        (TYPE_CAREER, 'Career Path'),
        (TYPE_COURSE, 'Recommended Course'),
    ]

    recommendation = models.ForeignKey(
        Recommendation,
        on_delete=models.CASCADE,
        related_name='items',
    )
    item_type = models.CharField(max_length=20, choices=ITEM_TYPES)
    career = models.ForeignKey(
        Career,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='recommendation_items',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='recommendation_items',
    )
    match_score = models.DecimalField(max_digits=5, decimal_places=2)
    is_primary = models.BooleanField(default=True)
    rank = models.IntegerField(default=1)
    matched_skills = models.JSONField(default=list, blank=True)
    missing_skills = models.JSONField(default=list, blank=True)
    prerequisites_needed = models.JSONField(default=list, blank=True)
    explanation = models.TextField()

    class Meta:
        ordering = ['item_type', 'rank', '-match_score']

    @property
    def display_title(self):
        if self.item_type == self.TYPE_CAREER and self.career:
            return self.career.name
        if self.item_type == self.TYPE_COURSE and self.course:
            return self.course.name
        return 'Recommendation'

    def __str__(self):
        return f"{self.item_type}: {self.display_title} ({self.match_score}%)"
