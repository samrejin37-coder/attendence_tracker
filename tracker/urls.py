from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),

    # Teacher management (Admin only)
    path('teachers/', views.teacher_list, name='teacher_list'),
    path('teachers/add/', views.teacher_add, name='teacher_add'),
    path('teachers/edit/<int:pk>/', views.teacher_edit, name='teacher_edit'),
    path('teachers/delete/<int:pk>/', views.teacher_delete, name='teacher_delete'),

    # Student management (Admin only)
    path('students/', views.student_list, name='student_list'),
    path('students/add/', views.student_add, name='student_add'),
    path('students/edit/<int:pk>/', views.student_edit, name='student_edit'),
    path('students/delete/<int:pk>/', views.student_delete, name='student_delete'),
    path('students/assign/', views.assign_students, name='assign_students'),

    # Attendance (Teacher)
    path('attendance/mark/', views.mark_attendance, name='mark_attendance'),
    path('attendance/mark/save/', views.save_attendance, name='save_attendance'),

    # Reports
    path('reports/', views.reports, name='reports'),
    path('reports/student/<int:student_id>/', views.student_report, name='student_report'),
]