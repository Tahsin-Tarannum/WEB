from datetime import timedelta
import logging
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Avg, OuterRef, Subquery, FloatField, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_http_methods
from .access import admin_required, student_required
from .cloud import upload_avatar, remove_avatar
from .forms import SignupForm, AdminSignupForm, LoginForm, ProfileForm, SearchForm, SessionForm, RatingForm
from .models import User, Profile, Skill, Availability, Session, Review

logger = logging.getLogger(__name__)

def destination(user):
    return "admin_dashboard" if user.is_staff else "profile"

@never_cache
def home(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("admin_dashboard")
    return render(request, "core/home.html")

@never_cache
@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect(destination(request.user))
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = User.objects.create_user(email=form.cleaned_data["email"], password=form.cleaned_data["password"], full_name=form.cleaned_data["full_name"])
                Profile.objects.create(user=user)
        except IntegrityError:
            form.add_error("email", "This email is already registered.")
        else:
            auth_login(request, user)
            messages.success(request, "Account created. Set up your profile to get started.")
            return redirect("profile")
    return render(request, "core/auth.html", {"form": form, "signup": True})


def _login_role(request, admin):
    if request.user.is_authenticated:
        return redirect(destination(request.user))
    form = LoginForm(request.POST if request.method == "POST" else None, request=request, admin=admin)
    if request.method == "POST" and form.is_valid():
        auth_login(request, form.user)
        messages.success(request, "You are logged in.")
        return redirect(destination(form.user))
    return render(request, "core/auth.html", {"form": form, "admin_login": admin})


@never_cache
@require_http_methods(["GET", "POST"])
def login(request):
    return _login_role(request, False)


@never_cache
@require_http_methods(["GET", "POST"])
def admin_login(request):
    return _login_role(request, True)


def _local_setup_code(request):
    """Owner setup mode: never accept a setup code on a remotely hosted site."""
    import os
    if not settings.DEBUG or os.getenv("SKILLSWAP_LOCAL_ADMIN_SETUP") != "1":
        return None
    if request.META.get("REMOTE_ADDR") not in {"127.0.0.1", "::1"}:
        return None
    if any(request.META.get(key) for key in ("HTTP_FORWARDED", "HTTP_X_FORWARDED_FOR", "HTTP_X_FORWARDED_HOST")):
        return None
    host = request.get_host().lower()
    if host not in {"localhost", "127.0.0.1", "[::1]", "localhost:8000", "127.0.0.1:8000", "[::1]:8000"}:
        return None
    try:
        code = (settings.BASE_DIR / "Admin_Setup_Code.txt").read_text(encoding="utf-8").strip()
        return code if len(code) >= 24 else None
    except OSError:
        return None


@never_cache
@require_http_methods(["GET", "POST"])
def admin_signup(request):
    owner = request.user.is_authenticated and request.user.is_active and request.user.is_staff
    # A signed-in ordinary user may not create admins. Log out to use local owner setup.
    if request.user.is_authenticated and not owner:
        raise PermissionDenied("Only an administrator may create an admin account.")
    setup_code = None if owner else _local_setup_code(request)
    if not owner and not setup_code:
        return render(request, "core/error.html", {
            "title": "Admin registration is restricted",
            "description": "Sign in as an existing administrator to create another admin account, or use your local owner setup."
        }, status=403)
    form = AdminSignupForm(request.POST if request.method == "POST" else None,
                           expected_code=setup_code, authorized=owner)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                # The server grants this role only after verifying the owner code or admin session.
                # No role values submitted by the browser are trusted.
                new_admin = User.objects.create_user(email=form.cleaned_data["email"],
                    password=form.cleaned_data["password"], full_name=form.cleaned_data["full_name"],
                    is_staff=True)
        except IntegrityError:
            form.add_error("email", "This email is already registered.")
        else:
            messages.success(request, "Admin account created. You can now use Admin Login.")
            if owner:
                return redirect("admin_dashboard")
            return redirect("admin_login")
    return render(request, "core/auth.html", {
        "form": form, "admin_signup": True, "owner_setup": not owner
    })


@require_POST
def logout(request):
    auth_logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("home")


@student_required
@require_http_methods(["GET", "POST"])
def profile(request):
    p, _ = Profile.objects.get_or_create(user=request.user)
    slots = list(p.availability.all())
    initial = {
        "full_name": request.user.full_name, "department": p.department, "bio": p.bio,
        "teach": ", ".join(p.teaches.values_list("name", flat=True)),
        "learn": ", ".join(p.learns.values_list("name", flat=True)),
        "days": [s.day for s in slots], "start": slots[0].start if slots else None, "end": slots[0].end if slots else None,
    }
    form = ProfileForm(request.POST if request.method == "POST" else None, request.FILES if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        new_avatar = None
        old_id = p.avatar_public_id
        if data["avatar"]:
            try:
                new_avatar = upload_avatar(data["avatar"])
            except Exception:
                logger.warning("Avatar upload failed.")
                form.add_error("avatar", "Photo upload failed. Check that Cloudinary is configured, or save without a photo.")
        if not form.errors:
            try:
                with transaction.atomic():
                    request.user.full_name = data["full_name"]
                    request.user.save(update_fields=["full_name"])
                    p.department = data["department"]
                    p.bio = data["bio"]
                    if new_avatar:
                        p.avatar_url, p.avatar_public_id = new_avatar
                    p.save()
                    for relation in ("teach", "learn"):
                        skills = [Skill.objects.get_or_create(key=key, defaults={"name": name})[0] for key, name in data[relation]]
                        getattr(p, {"teach": "teaches", "learn": "learns"}[relation]).set(skills)
                    p.availability.all().delete()
                    Availability.objects.bulk_create([Availability(profile=p, day=day, start=data["start"], end=data["end"]) for day in set(data["days"])])
            except IntegrityError:
                if new_avatar:
                    remove_avatar(new_avatar[1])
                form.add_error(None, "Profile could not be saved. Try again.")
            else:
                if new_avatar and old_id and old_id != new_avatar[1]:
                    remove_avatar(old_id)
                messages.success(request, "Profile saved successfully.")
                return redirect("profile")
    return render(request, "core/profile.html", {"form": form, "profile": p, "photos_enabled": bool(settings.CLOUDINARY_URL)})


ALIASES = {
    "design": ["design", "ui/ux", "figma", "illustration", "photoshop"],
    "programming": ["programming", "python", "web development", "javascript", "java", "coding", "data analysis", "html", "css", "c++"],
    "mathematics": ["mathematics", "math", "calculus", "statistics", "algebra", "geometry"],
    "languages": ["languages", "english", "bangla", "french", "spanish", "conversation", "public speaking"],
}

@student_required
def find_skills(request):
    form = SearchForm(request.GET)
    profiles = Profile.objects.none()
    if form.is_valid():
        data = form.cleaned_data
        ratings = Review.objects.filter(session__teacher=OuterRef("user_id")).order_by().values("session__teacher").annotate(avg=Avg("score")).values("avg")
        profiles = Profile.objects.filter(user__is_active=True, user__is_staff=False, teaches__isnull=False).exclude(user=request.user)
        query = data["skill"].strip().lower()
        if query:
            condition = Q()
            for word in ALIASES.get(query, [query]):
                condition |= Q(teaches__name__icontains=word)
            profiles = profiles.filter(condition)
        time_filter = {}
        if data["days"]:
            time_filter["availability__day__in"] = data["days"]
        if data["start"]:
            time_filter.update(availability__start__lte=data["start"], availability__end__gt=data["start"])
        if data["end"]:
            time_filter.update(availability__end__gte=data["end"], availability__start__lt=data["end"])
        if time_filter:
            profiles = profiles.filter(**time_filter)
        profiles = profiles.annotate(rating=Subquery(ratings, output_field=FloatField()))
        if data["rating"] is not None:
            profiles = profiles.filter(rating__gte=data["rating"])
        profiles = profiles.select_related("user").prefetch_related("teaches", "learns", "availability").distinct().order_by("user__full_name", "pk")
    page = Paginator(profiles, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "core/find.html", {"form": form, "page": page, "query_string": params.urlencode()})


@student_required
@require_http_methods(["GET", "POST"])
def request_session(request, pk):
    teacher = get_object_or_404(User.objects.select_related("profile").filter(is_staff=False, is_active=True, profile__isnull=False).exclude(pk=request.user.pk), pk=pk)
    form = SessionForm(request.POST if request.method == "POST" else None, teacher=teacher)
    if request.method == "POST" and form.is_valid():
        start = form.cleaned_data["scheduled_at"]
        try:
            with transaction.atomic():
                Session.objects.create(requester=request.user, teacher=teacher, skill=form.cleaned_data["skill"], scheduled_at=start, note=form.cleaned_data["note"])
        except IntegrityError:
            form.add_error(None, "An active request for this skill and time already exists.")
        else:
            messages.success(request, "Session request sent.")
            return redirect("sessions")
    return render(request, "core/request_session.html", {"teacher": teacher, "form": form})

@student_required
def sessions(request):
    incoming = Session.objects.filter(teacher=request.user).select_related("requester", "skill", "review")
    outgoing = Session.objects.filter(requester=request.user).select_related("teacher", "skill", "review")
    return render(request, "core/sessions.html", {
        "incoming": Paginator(incoming, 10).get_page(request.GET.get("incoming")),
        "outgoing": Paginator(outgoing, 10).get_page(request.GET.get("outgoing")),
        "now": timezone.now(),
    })

@student_required
@require_POST
def session_action(request, pk):
    session = get_object_or_404(Session.objects.filter(Q(requester=request.user) | Q(teacher=request.user)), pk=pk)
    action = request.POST.get("action")
    old = session.status
    new = None
    if session.teacher_id == request.user.pk and old == Session.Status.PENDING:
        if action == "accept" and session.scheduled_at > timezone.now():
            # Do not accept overlapping accepted 30-minute sessions for either participant.
            people = [session.requester_id, session.teacher_id]
            busy = Session.objects.filter(status=Session.Status.ACCEPTED, scheduled_at__gt=session.scheduled_at-timedelta(minutes=30),
                                          scheduled_at__lt=session.scheduled_at+timedelta(minutes=30)).exclude(pk=pk).filter(Q(teacher_id__in=people) | Q(requester_id__in=people)).exists()
            local = timezone.localtime(session.scheduled_at)
            end = local + timedelta(minutes=30)
            available = Availability.objects.filter(profile__user=session.teacher, day=local.weekday(), start__lte=local.time(), end__gte=end.time()).exists() and local.date() == end.date()
            if busy or not available or not session.requester.is_active or not session.teacher.is_active:
                messages.error(request, "This time is no longer available. Please reject and request another time.")
                return redirect("sessions")
            new = Session.Status.ACCEPTED
        elif action == "reject":
            new = Session.Status.REJECTED
    if action == "cancel" and old in (Session.Status.PENDING, Session.Status.ACCEPTED):
        if session.requester_id == request.user.pk or old == Session.Status.ACCEPTED:
            new = Session.Status.CANCELLED
    if action == "complete" and old == Session.Status.ACCEPTED and session.scheduled_at + timedelta(minutes=30) <= timezone.now():
        new = Session.Status.COMPLETED
    if new and Session.objects.filter(pk=pk, status=old).update(status=new):
        messages.success(request, f"Session {new}.")
    else:
        messages.error(request, "That action is not allowed for this session.")
    return redirect("sessions")

@student_required
@require_POST
def rate_session(request, pk):
    session = get_object_or_404(Session, pk=pk, requester=request.user, status=Session.Status.COMPLETED)
    form = RatingForm(request.POST)
    if form.is_valid():
        _, created = Review.objects.get_or_create(session=session, defaults={"score": form.cleaned_data["score"]})
        if created:
            messages.success(request, "Rating saved.")
        else:
            messages.error(request, "You have already rated this session.")
    else:
        messages.error(request, "Choose a rating from 1 to 5.")
    return redirect("sessions")

@admin_required
def admin_dashboard(request):
    students = User.objects.filter(is_staff=False).order_by("-date_joined")
    q = request.GET.get("q", "").strip()[:120]
    filtered = students.filter(Q(full_name__icontains=q) | Q(email__icontains=q)) if q else students
    return render(request, "core/admin.html", {
        "student_count": students.count(), "active_count": students.filter(is_active=True).count(),
        "session_count": Session.objects.count(), "pending_count": Session.objects.filter(status=Session.Status.PENDING).count(),
        "students": Paginator(filtered, 20).get_page(request.GET.get("page")), "q": q,
        "sessions": Paginator(Session.objects.select_related("requester", "teacher", "skill"), 20).get_page(request.GET.get("sessions")),
    })

@admin_required
@require_POST
def admin_toggle(request, pk):
    student = get_object_or_404(User, pk=pk, is_staff=False)
    desired = request.POST.get("action")
    if desired not in ("activate", "deactivate"):
        messages.error(request, "Invalid account action.")
    else:
        student.is_active = desired == "activate"
        student.save(update_fields=["is_active"])
        messages.success(request, "Student account activated." if student.is_active else "Student account deactivated.")
    return redirect("admin_dashboard")

def error_page(request, status, title, description):
    return render(request, "core/error.html", {"title": title, "description": description}, status=status)

def forbidden(request, exception):
    return error_page(request, 403, "Access denied", "Your account does not have access to this page.")
def csrf_failure(request, reason=""):
    return error_page(request, 403, "Form could not be submitted", "Reload the page and try again. Your security token may have expired.")
def not_found(request, exception):
    return error_page(request, 404, "Page not found", "This page is unavailable or you do not have access.")
def server_error(request):
    return error_page(request, 500, "Something went wrong", "Please try again in a moment.")
