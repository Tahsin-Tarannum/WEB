from django.urls import path
from core import views

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.login, name="login"),
    path("admin/login/", views.admin_login, name="admin_login"),
    path("admin/signup/", views.admin_signup, name="admin_signup"),
    path("logout/", views.logout, name="logout"),
    path("profile/", views.profile, name="profile"),
    path("find-skills/", views.find_skills, name="find_skills"),
    path("request/<int:pk>/", views.request_session, name="request_session"),
    path("sessions/", views.sessions, name="sessions"),
    path("sessions/<int:pk>/action/", views.session_action, name="session_action"),
    path("sessions/<int:pk>/rate/", views.rate_session, name="rate_session"),
    path("admin/", views.admin_dashboard, name="admin_dashboard"),
    path("admin/student/<int:pk>/", views.admin_toggle, name="admin_toggle"),
]
handler403 = "core.views.forbidden"
handler404 = "core.views.not_found"
handler500 = "core.views.server_error"
