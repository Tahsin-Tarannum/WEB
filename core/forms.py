from datetime import timedelta
from django import forms
from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import User, DAYS, Skill

class SignupForm(forms.Form):
    full_name = forms.CharField(max_length=120, label="Full name", widget=forms.TextInput(attrs={"placeholder": "Enter your full name", "autocomplete": "name"}))
    email = forms.EmailField(max_length=254, widget=forms.EmailInput(attrs={"placeholder": "you@university.edu", "autocomplete": "email"}))
    password = forms.CharField(max_length=128, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "placeholder": "At least 8 characters"}))
    confirm = forms.CharField(max_length=128, strip=False, label="Confirm password", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        data = super().clean()
        pw = data.get("password")
        if pw and data.get("confirm") != pw:
            self.add_error("confirm", "Passwords do not match.")
        if pw:
            try:
                password_validation.validate_password(pw, User(email=data.get("email", ""), full_name=data.get("full_name", "")))
            except ValidationError as exc:
                self.add_error("password", exc)
        return data


class LoginForm(forms.Form):
    email = forms.EmailField(max_length=254, widget=forms.EmailInput(attrs={"placeholder": "you@university.edu", "autocomplete": "email"}))
    password = forms.CharField(max_length=128, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def __init__(self, *args, request=None, admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.admin = admin
        self.user = None

    def clean(self):
        data = super().clean()
        if data.get("email") and data.get("password"):
            user = authenticate(self.request, email=data["email"].lower(), password=data["password"])
            if user is None:
                raise ValidationError("Invalid email or password, or account inactive.")
            # The server determines the role; the URL never grants privileges.
            if user.is_staff != self.admin:
                raise ValidationError("This account belongs to the other login page. Please use the correct login.")
            self.user = user
        return data


class AdminSignupForm(SignupForm):
    setup_code = forms.CharField(
        label="Admin setup code", max_length=128, strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "off"}),
    )

    def __init__(self, *args, expected_code=None, authorized=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.expected_code = expected_code
        self.authorized = authorized
        if authorized:
            self.fields.pop("setup_code")

    def clean_setup_code(self):
        from secrets import compare_digest
        value = self.cleaned_data["setup_code"]
        if not self.expected_code or not compare_digest(value.encode("utf-8"), self.expected_code.encode("utf-8")):
            raise ValidationError("Incorrect admin setup code.")
        return value


class ProfileForm(forms.Form):
    full_name = forms.CharField(max_length=120)
    department = forms.CharField(max_length=120, required=False)
    bio = forms.CharField(max_length=300, required=False, widget=forms.Textarea(attrs={"rows": 4}))
    teach = forms.CharField(max_length=1000, required=False, label="Skills to teach", widget=forms.TextInput(attrs={"placeholder": "Python, Graphic design"}))
    learn = forms.CharField(max_length=1000, required=False, label="Skills to learn", widget=forms.TextInput(attrs={"placeholder": "Calculus, Public speaking"}))
    days = forms.TypedMultipleChoiceField(choices=DAYS, coerce=int, required=False, widget=forms.CheckboxSelectMultiple)
    start = forms.TimeField(required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}))
    end = forms.TimeField(required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}))
    avatar = forms.ImageField(required=False, label="Profile photo", widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))

    def clean_avatar(self):
        image = self.cleaned_data["avatar"]
        if image:
            if image.size > 4 * 1024 * 1024:
                raise ValidationError("Choose an image under 4 MB.")
            if image.image.format not in ("JPEG", "PNG", "WEBP"):
                raise ValidationError("Choose a JPEG, PNG or WebP image.")
            if image.image.width * image.image.height > 16_000_000:
                raise ValidationError("Choose an image under 16 megapixels.")
        return image

    def clean_skills(self, field):
        skills = {}
        for item in self.cleaned_data[field].split(","):
            name = " ".join(item.split())
            if name:
                if len(name) > 60 or len(name.casefold()) > 120:
                    raise ValidationError("Each skill must be 60 characters or fewer.")
                skills.setdefault(name.casefold(), name)
        if len(skills) > 15:
            raise ValidationError("Enter up to 15 skills in each list.")
        return list(skills.items())

    def clean_teach(self):
        return self.clean_skills("teach")

    def clean_learn(self):
        return self.clean_skills("learn")

    def clean(self):
        data = super().clean()
        days, start, end = data.get("days"), data.get("start"), data.get("end")
        if days and (not start or not end):
            raise ValidationError("Select a start and end time for your available days.")
        if (start or end) and not days:
            raise ValidationError("Choose at least one available day, or clear both times.")
        if start and end and start >= end:
            raise ValidationError("Start time must be earlier than end time.")
        return data


class SearchForm(forms.Form):
    skill = forms.CharField(max_length=120, required=False, widget=forms.TextInput(attrs={"type": "search", "placeholder": "e.g. Guitar, Python, or English"}))
    rating = forms.TypedChoiceField(required=False, choices=[("", "Any"), ("3", "3.0 and above"), ("4", "4.0 and above"), ("4.5", "4.5 and above"), ("5", "5.0")], coerce=float, empty_value=None)
    days = forms.TypedMultipleChoiceField(choices=DAYS, coerce=int, required=False, widget=forms.CheckboxSelectMultiple)
    start = forms.TimeField(required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}))
    end = forms.TimeField(required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}))

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["start"] >= data["end"]:
            raise ValidationError("From must be earlier than To.")
        return data


class SessionForm(forms.Form):
    skill = forms.ModelChoiceField(queryset=Skill.objects.none())
    scheduled_at = forms.DateTimeField(label="Start time (Bangladesh time)", widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"))
    note = forms.CharField(max_length=300, required=False, widget=forms.Textarea(attrs={"rows": 3, "placeholder": "What would you like to learn?"}))

    def __init__(self, *args, teacher, **kwargs):
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        self.fields["skill"].queryset = teacher.profile.teaches.all()

    def clean_scheduled_at(self):
        value = self.cleaned_data["scheduled_at"]
        if value <= timezone.now():
            raise ValidationError("Choose a future date and time.")
        local = timezone.localtime(value)
        end = local + timedelta(minutes=30)
        if local.date() != end.date() or not self.teacher.profile.availability.filter(day=local.weekday(), start__lte=local.time(), end__gte=end.time()).exists():
            raise ValidationError("Choose a 30-minute session within the student's listed availability.")
        return value


class RatingForm(forms.Form):
    score = forms.TypedChoiceField(choices=[(n, f"{n} / 5") for n in range(1, 6)], coerce=int)
