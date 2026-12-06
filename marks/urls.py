from django.urls import path
from . import views

urlpatterns = [

    # Marks
    path('', views.marks_list, name='marks_list'),
    path('add/', views.add_marks, name='add_marks'),
    path(
        'edit/<int:marks_id>/',
        views.edit_marks,
        name='edit_marks'
    ),
    path(
        'delete/<int:marks_id>/',
        views.delete_marks,
        name='delete_marks'
    ),

    # Assessments
    path(
        'assessments/',
        views.assessment_list,
        name='assessment_list'
    ),
    path(
        'assessments/add/',
        views.add_assessment,
        name='add_assessment'
    ),
    path(
        'assessments/edit/<int:assessment_id>/',
        views.edit_assessment,
        name='edit_assessment'
    ),
    path(
        'assessments/delete/<int:assessment_id>/',
        views.delete_assessment,
        name='delete_assessment'
    ),

    # Assessment Patterns
    path(
        'patterns/',
        views.pattern_list,
        name='pattern_list'
    ),
    path(
        'patterns/add/',
        views.add_pattern,
        name='add_pattern'
    ),

    # Assessment Components
    path(
        'components/',
        views.component_list,
        name='component_list'
    ),
    path(
        'components/add/',
        views.add_component,
        name='add_component'
    ),

    # Student Component Marks
    path(
        'component-marks/',
        views.component_marks_list,
        name='component_marks_list'
    ),
    path(
        'component-marks/add/',
        views.add_component_marks,
        name='add_component_marks'
    ),
]