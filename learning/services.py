from datetime import timedelta
from django.utils import timezone

from skills.models import StudentSkill

from .models import LearningRoadmap, RoadmapGoal


def create_personalised_roadmap(student, career):
    """Build a personalised, step-by-step learning roadmap for a target career."""
    LearningRoadmap.objects.filter(student=student, target_career=career, is_active=True).update(is_active=False)

    roadmap = LearningRoadmap.objects.create(
        student=student,
        target_career=career,
        title=f"{career.name} Personalised Roadmap",
        is_active=True,
    )

    verified_skills = set(
        StudentSkill.objects.filter(student=student, verified=True).values_list('skill_id', flat=True)
    )
    self_skills = set(
        StudentSkill.objects.filter(student=student, verified=False).values_list('skill_id', flat=True)
    )

    today = timezone.localdate()
    reqs = list(career.required_skills.select_related('skill').order_by('-weight', 'id'))
    step = 1
    for req in reqs:
        if req.skill_id in verified_skills:
            status = RoadmapGoal.STATUS_COMPLETED
        elif req.skill_id in self_skills:
            status = RoadmapGoal.STATUS_IN_PROGRESS
        else:
            status = RoadmapGoal.STATUS_IN_PROGRESS if step <= 2 else RoadmapGoal.STATUS_PENDING

        RoadmapGoal.objects.create(
            roadmap=roadmap,
            step_order=step,
            goal=f"Master {req.skill.name}",
            description=f"{req.importance} skill for {career.name}. Complete curated learning resources and build evidence.",
            skill=req.skill,
            target_date=today + timedelta(days=14 * step),
            status=status,
        )
        step += 1

    # Add final capstone project milestone
    RoadmapGoal.objects.create(
        roadmap=roadmap,
        step_order=step,
        goal=f"Build & Deploy {career.name} Capstone Project",
        description="Publish an end-to-end project in your Student Portfolio and submit for verification.",
        skill=None,
        target_date=today + timedelta(days=14 * step),
        status=RoadmapGoal.STATUS_PENDING,
    )
    return roadmap
