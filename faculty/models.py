from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from academics.models import Subject
from students.models import Student


class FacultyMember(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='faculty_member',
    )
    employee_id = models.CharField(max_length=30, unique=True, null=True, blank=True)
    department = models.CharField(max_length=50, blank=True, default='')
    designation = models.CharField(max_length=80, blank=True, default='Assistant Professor')
    phone = models.CharField(max_length=20, blank=True, default='')
    assigned_subjects = models.ManyToManyField(
        Subject,
        blank=True,
        related_name='faculty_members',
    )
    is_placement_coordinator = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['department', 'user__first_name', 'user__username']

    def __str__(self):
        name = self.user.get_full_name() or self.user.username
        return f"{name} ({self.employee_id or self.department or 'Faculty'})"


class StudentAssignment(models.Model):
    faculty = models.ForeignKey(
        FacultyMember,
        on_delete=models.CASCADE,
        related_name='student_assignments',
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='faculty_assignments',
    )
    academic_year = models.CharField(max_length=20, default='2026-2027')
    assigned_date = models.DateField(default=timezone.localdate)
    notes = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-assigned_date', 'student__register_number']
        constraints = [
            models.UniqueConstraint(
                fields=['faculty', 'student', 'academic_year'],
                name='unique_faculty_student_assignment',
            )
        ]

    def __str__(self):
        return f"{self.faculty} -> {self.student.register_number} ({self.academic_year})"
