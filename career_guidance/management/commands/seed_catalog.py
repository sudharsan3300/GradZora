from django.core.management.base import BaseCommand

from accounts.permissions import ensure_role_groups
from career_guidance.seed_catalog import ensure_curated_catalog


class Command(BaseCommand):
    help = 'Seed canonical Django role groups, activity categories, skills, careers, courses, and learning resources.'

    def handle(self, *args, **options):
        ensure_role_groups()
        ensure_curated_catalog()
        self.stdout.write(self.style.SUCCESS('Role groups and AI career/skill/resource catalog seeded successfully.'))
