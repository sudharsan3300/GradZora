
from django.db import models


class Subject(models.Model):

    COURSE_TYPES = [
        ('Theory', 'Theory'),
        ('Theory_Lab', 'Theory cum Lab'),
        ('Laboratory', 'Laboratory'),
        ('Project', 'Project Work'),
    ]

    subject_code = models.CharField(
        max_length=20,
        unique=True
    )

    subject_name = models.CharField(
        max_length=100
    )

    department = models.CharField(
        max_length=50
    )

    year = models.IntegerField()

    semester = models.IntegerField()

    credits = models.IntegerField()

    course_type = models.CharField(
        max_length=20,
        choices=COURSE_TYPES,
        default='Theory'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.subject_code} - {self.subject_name}"
