from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F
from django.db.models.functions import Lower

DAYS = [(0, "Mon"), (1, "Tue"), (2, "Wed"), (3, "Thu"), (4, "Fri"), (5, "Sat"), (6, "Sun")]


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        user = self.model(email=email.strip().lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Admin requires staff and superuser permissions.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    first_name = None
    last_name = None
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=120)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]
    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="unique_email_case_insensitive")]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name.split()[0] if self.full_name else self.email


class Skill(models.Model):
    name = models.CharField(max_length=60)
    key = models.CharField(max_length=120, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["name"]


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    department = models.CharField(max_length=120, blank=True)
    bio = models.CharField(max_length=300, blank=True)
    teaches = models.ManyToManyField(Skill, related_name="teachers", blank=True)
    learns = models.ManyToManyField(Skill, related_name="learners", blank=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    avatar_public_id = models.CharField(max_length=255, blank=True)

    @property
    def initials(self):
        return "".join(word[0].upper() for word in self.user.full_name.split()[:2]) or "SS"


class Availability(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="availability")
    day = models.PositiveSmallIntegerField(choices=DAYS)
    start = models.TimeField()
    end = models.TimeField()

    class Meta:
        ordering = ["day"]
        constraints = [
            models.UniqueConstraint(fields=["profile", "day"], name="one_slot_per_day"),
            models.CheckConstraint(condition=Q(start__lt=F("end")), name="valid_time_range"),
            models.CheckConstraint(condition=Q(day__gte=0, day__lte=6), name="valid_day"),
        ]


class Session(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    requester = models.ForeignKey(User, on_delete=models.PROTECT, related_name="requested_sessions")
    teacher = models.ForeignKey(User, on_delete=models.PROTECT, related_name="teaching_sessions")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT)
    scheduled_at = models.DateTimeField()
    note = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(requester=F("teacher")), name="different_participants"),
            models.CheckConstraint(condition=Q(status__in=["pending", "accepted", "rejected", "cancelled", "completed"]), name="valid_session_status"),
            models.UniqueConstraint(fields=["requester", "teacher", "skill", "scheduled_at"],
                                    condition=Q(status__in=["pending", "accepted"]), name="unique_active_request"),
        ]


class Review(models.Model):
    session = models.OneToOneField(Session, on_delete=models.CASCADE, related_name="review")
    score = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(score__gte=1, score__lte=5), name="valid_rating")]
