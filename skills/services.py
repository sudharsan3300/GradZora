from .models import SkillAssessment, StudentSkill


def promote_skill_from_assessment(assessment):
    """Ensure a faculty SkillAssessment updates StudentSkill as Faculty-Assessed."""
    obj, _ = StudentSkill.objects.update_or_create(
        student=assessment.student,
        skill=assessment.skill,
        defaults={
            'proficiency_level': assessment.proficiency_level,
            'source_type': StudentSkill.SOURCE_FACULTY,
            'verified': True,
            'evidence_note': f'Faculty skill assessment ({assessment.score}/100 on {assessment.date})',
        },
    )
    return obj


def promote_skills_from_evidence(student, skills_iterable, evidence_label):
    """Promote skills backed by verified projects, certificates, or approved activities."""
    promoted = []
    for skill in skills_iterable:
        existing = StudentSkill.objects.filter(student=student, skill=skill).first()
        if existing:
            if existing.source_type != StudentSkill.SOURCE_FACULTY:
                existing.source_type = StudentSkill.SOURCE_EVIDENCE
                existing.verified = True
                existing.evidence_note = evidence_label[:250]
                if existing.proficiency_level == StudentSkill.PROFICIENCY_BEGINNER:
                    existing.proficiency_level = StudentSkill.PROFICIENCY_INTERMEDIATE
                existing.save()
            promoted.append(existing)
        else:
            obj = StudentSkill.objects.create(
                student=student,
                skill=skill,
                proficiency_level=StudentSkill.PROFICIENCY_INTERMEDIATE,
                source_type=StudentSkill.SOURCE_EVIDENCE,
                verified=True,
                evidence_note=evidence_label[:250],
            )
            promoted.append(obj)
    return promoted
