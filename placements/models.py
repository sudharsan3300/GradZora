from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from skills.models import Skill
from students.models import Student


class Company(models.Model):
    name = models.CharField(max_length=140, unique=True)
    website = models.URLField(blank=True, default='')
    industry = models.CharField(max_length=100, default='Software & Technology')
    location = models.CharField(max_length=120, blank=True, default='')
    contact_email = models.EmailField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Companies'

    def __str__(self):
        return f"{self.name} ({self.industry})"


class Internship(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='internships')
    role = models.CharField(max_length=140)
    duration = models.CharField(max_length=60, default='6 Months')
    stipend = models.CharField(max_length=80, blank=True, default='')
    eligibility = models.CharField(max_length=200, default='All eligible semesters (>= 60% avg)')
    min_marks_pct = models.DecimalField(max_digits=5, decimal_places=2, default=60.00)
    department_filter = models.CharField(max_length=100, blank=True, default='', help_text='Optional comma-separated departments')
    deadline = models.DateField()
    description = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-deadline', '-created_at']

    @property
    def is_expired(self):
        return bool(self.deadline and self.deadline < timezone.localdate())

    def __str__(self):
        return f"{self.company.name} — {self.role} (Internship)"


class JobOpportunity(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='job_opportunities')
    job_role = models.CharField(max_length=140)
    package = models.CharField(max_length=80, help_text='e.g. 6.5 LPA')
    eligibility = models.CharField(max_length=200, default='Final / Pre-final year (>= 65% avg)')
    min_marks_pct = models.DecimalField(max_digits=5, decimal_places=2, default=65.00)
    department_filter = models.CharField(max_length=100, blank=True, default='')
    deadline = models.DateField()
    description = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-deadline', '-created_at']
        verbose_name_plural = 'Job Opportunities'

    @property
    def is_expired(self):
        return bool(self.deadline and self.deadline < timezone.localdate())

    def __str__(self):
        return f"{self.company.name} — {self.job_role} ({self.package})"


class OpportunitySkill(models.Model):
    IMPORTANCE_CHOICES = [
        ('Required', 'Required'),
        ('Preferred', 'Preferred'),
    ]

    internship = models.ForeignKey(
        Internship,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='required_skills',
    )
    job_opportunity = models.ForeignKey(
        JobOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='required_skills',
    )
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='opportunity_links')
    importance = models.CharField(max_length=20, choices=IMPORTANCE_CHOICES, default='Required')

    def clean(self):
        if bool(self.internship_id) == bool(self.job_opportunity_id):
            raise ValidationError('Link an OpportunitySkill to exactly one Internship or JobOpportunity.')

    def __str__(self):
        target = self.internship or self.job_opportunity
        return f"{target} -> {self.skill.name} ({self.importance})"


class Application(models.Model):
    STATUS_SAVED = 'Saved'
    STATUS_APPLIED = 'Applied'
    STATUS_SHORTLISTED = 'Shortlisted'
    STATUS_INTERVIEW = 'Interview'
    STATUS_SELECTED = 'Selected'
    STATUS_REJECTED = 'Rejected'
    STATUS_WITHDRAWN = 'Withdrawn'

    STATUS_CHOICES = [
        (STATUS_SAVED, 'Saved'),
        (STATUS_APPLIED, 'Applied'),
        (STATUS_SHORTLISTED, 'Shortlisted'),
        (STATUS_INTERVIEW, 'Interview'),
        (STATUS_SELECTED, 'Selected'),
        (STATUS_REJECTED, 'Rejected'),
        (STATUS_WITHDRAWN, 'Withdrawn'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='placement_applications')
    internship = models.ForeignKey(
        Internship,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='applications',
    )
    job_opportunity = models.ForeignKey(
        JobOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='applications',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_APPLIED)
    cover_note = models.TextField(blank=True, default='')
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'internship'],
                condition=models.Q(internship__isnull=False),
                name='unique_student_internship_app',
            ),
            models.UniqueConstraint(
                fields=['student', 'job_opportunity'],
                condition=models.Q(job_opportunity__isnull=False),
                name='unique_student_job_app',
            ),
        ]

    @property
    def opportunity_title(self):
        if self.internship:
            return f"{self.internship.company.name} — {self.internship.role}"
        if self.job_opportunity:
            return f"{self.job_opportunity.company.name} — {self.job_opportunity.job_role}"
        return 'Opportunity'

    @property
    def company(self):
        if self.internship:
            return self.internship.company
        if self.job_opportunity:
            return self.job_opportunity.company
        return None

    def clean(self):
        if bool(self.internship_id) == bool(self.job_opportunity_id):
            raise ValidationError('Application must target either an internship or a job opportunity.')

    def __str__(self):
        return f"{self.student.register_number} -> {self.opportunity_title} [{self.status}]"


class Interview(models.Model):
    RESULT_SCHEDULED = 'Scheduled'
    RESULT_CLEARED = 'Cleared'
    RESULT_NOT_CLEARED = 'Not Cleared'
    RESULT_RESCHEDULED = 'Rescheduled'
    RESULT_CHOICES = [
        (RESULT_SCHEDULED, 'Scheduled'),
        (RESULT_CLEARED, 'Cleared'),
        (RESULT_NOT_CLEARED, 'Not Cleared'),
        (RESULT_RESCHEDULED, 'Rescheduled'),
    ]

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='interviews')
    round = models.CharField(max_length=80, help_text='e.g. Aptitude, Technical Round 1, HR')
    date = models.DateTimeField()
    mode = models.CharField(max_length=30, default='Online')
    meeting_link = models.CharField(max_length=250, blank=True, default='')
    result = models.CharField(max_length=20, choices=RESULT_CHOICES, default=RESULT_SCHEDULED)
    feedback = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f"{self.application.student.register_number} - {self.round} ({self.result})"


class Offer(models.Model):
    OFFER_TYPES = [
        ('Internship', 'Internship Offer'),
        ('Full-Time', 'Full-Time Placement'),
        ('PPO', 'Pre-Placement Offer (PPO)'),
    ]
    STATUS_CHOICES = [
        ('Issued', 'Issued'),
        ('Accepted', 'Accepted'),
        ('Declined', 'Declined'),
        ('Expired', 'Expired'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='placement_offers')
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='offers')
    application = models.OneToOneField(
        Application,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='offer',
    )
    offer_type = models.CharField(max_length=20, choices=OFFER_TYPES, default='Full-Time')
    role_title = models.CharField(max_length=140, blank=True, default='')
    package_details = models.CharField(max_length=100, blank=True, default='')
    offer_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Issued')

    class Meta:
        ordering = ['-offer_date']

    def __str__(self):
        return f"{self.student.register_number} - {self.company.name} ({self.offer_type} - {self.status})"
