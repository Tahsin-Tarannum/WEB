from functools import wraps
from django.shortcuts import redirect
from django.core.exceptions import PermissionDenied
from django.views.decorators.cache import never_cache

def role_required(admin=False):
    def decorator(view):
        @never_cache
        @wraps(view)
        def checked(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("admin_login" if admin else "login")
            if not request.user.is_active or request.user.is_staff != admin:
                raise PermissionDenied("This page is for another account type.")
            return view(request, *args, **kwargs)
        return checked
    return decorator

student_required = role_required()
admin_required = role_required(admin=True)
