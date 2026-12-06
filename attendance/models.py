from django.db import models
from django.core.exceptions import ValidationError
from students.models import Student
from academics.models import Subject

class AttendanceRecord(models.Model):
    PRESENT = 'P'
    ABSENT = 'A'
    OD = 'OD'
    LEAVE = 'L'
    STATUS_CHOICES = [(PRESENT, 'Present'), (ABSENT, 'Absent'), (OD, 'On Duty'), (LEAVE, 'Leave')]
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance_records')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='attendance_records', null=True, blank=True)
    date = models.DateField()
    status = models.CharField(max_length=2, choices=STATUS_CHOICES, default=PRESENT)
    remarks = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', 'student__name']
        constraints = [models.UniqueConstraint(fields=['student', 'subject', 'date'], name='unique_student_subject_attendance_date')]
        indexes = [
            models.Index(fields=['date', 'status'], name='attendance_date_status_idx'),
            models.Index(fields=['student', 'date'], name='attendance_student_date_idx'),
        ]

    def clean(self):
        if self.student_id and self.subject_id:
            s, sub = self.student, self.subject
            if (s.department, s.year, s.semester) != (sub.department, sub.year, sub.semester):
                raise ValidationError('Student and subject must belong to the same department, year and semester.')

    def __str__(self):
        return f'{self.student} - {self.date} - {self.get_status_display()}'
