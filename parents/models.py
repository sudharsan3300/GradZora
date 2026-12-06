from django.contrib.auth.models import User
from django.db import models

from students.models import Student


class ParentProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='parent_profile',
    )
    phone = models.CharField(max_length=20, blank=True, default='')
    contact_details = models.TextField(blank=True, default='')
    occupation = models.CharField(max_length=100, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['user__first_name', 'user__username']

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} (Parent/Guardian)"


class GuardianStudent(models.Model):
    RELATIONSHIP_CHOICES = [
        ('Father', 'Father'),
        ('Mother', 'Mother'),
        ('Guardian', 'Legal Guardian'),
        ('Sibling', 'Sibling'),
        ('Other', 'Other'),
    ]

    parent = models.ForeignKey(
        ParentProfile,
        on_delete=models.CASCADE,
        related_name='ward_links',
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='guardian_links',
    )
    relationship = models.CharField(max_length=30, choices=RELATIONSHIP_CHOICES, default='Guardian')
    verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_guardian_links',
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-verified', 'student__register_number']
        constraints = [
            models.UniqueConstraint(
                fields=['parent', 'student'],
                name='unique_parent_student_guardian',
            )
        ]

    def __str__(self):
        status = 'Verified' if self.verified else 'Pending'
        return f"{self.parent} -> {self.student.register_number} ({self.relationship}, {status})"
