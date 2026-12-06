from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('setup-admin/', views.setup_initial_admin, name='setup_initial_admin'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.my_profile, name='my_profile'),
    path(
        'password/',
        auth_views.PasswordChangeView.as_view(
            template_name='accounts/password_change.html',
            success_url=reverse_lazy('accounts:my_profile'),
        ),
        name='password_change',
    ),
    path('faculty/', views.faculty_list, name='faculty_list'),
    path('faculty/add/', views.faculty_create, name='faculty_create'),
    path('faculty/<int:profile_id>/edit/', views.faculty_edit, name='faculty_edit'),
    path('faculty/<int:profile_id>/toggle/', views.faculty_toggle_active, name='faculty_toggle_active'),
    path('alerts/', views.alerts_center, name='alerts_center'),
    path('alerts/mark-all-read/', views.mark_all_alerts_read, name='mark_all_alerts_read'),
    path('alerts/<int:alert_id>/read/', views.mark_alert_read, name='mark_alert_read'),
    path('alerts/<int:alert_id>/resolve/', views.resolve_alert, name='resolve_alert'),
]
