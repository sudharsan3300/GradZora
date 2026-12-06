from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('', include('dashboard.urls')),
    path('students/', include('students.urls')),
    path('academics/', include('academics.urls')),
    path('marks/', include('marks.urls')),
    path('predictions/', include('predictions.urls')),
    path('attendance/', include('attendance.urls')),
    path('reports/', include('reports.urls')),
    path('faculty/', include('faculty.urls')),
    path('parents/', include('parents.urls')),
    path('activities/', include('activities.urls')),
    path('skills/', include('skills.urls')),
    path('portfolio/', include('portfolio.urls')),
    path('career/', include('career_guidance.urls')),
    path('learning/', include('learning.urls')),
    path('placements/', include('placements.urls')),
    path('notifications/', include('notifications.urls')),
    path('audit/', include('audit.urls')),
    path('assistant/', include('campusmind.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
