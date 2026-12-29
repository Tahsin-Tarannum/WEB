from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import User, Profile, Skill, Availability, Session, Review

PASSWORD = "Unique!Example_98-Test"

class SkillSwapTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(email="admin@example.com", password=PASSWORD, full_name="Admin")
        cls.alice = User.objects.create_user(email="alice@example.com", password=PASSWORD, full_name="Alice")
        cls.bob = User.objects.create_user(email="bob@example.com", password=PASSWORD, full_name="Bob")
        cls.carol = User.objects.create_user(email="carol@example.com", password=PASSWORD, full_name="Carol")
        for user in (cls.alice, cls.bob, cls.carol):
            Profile.objects.create(user=user)
        cls.python = Skill.objects.create(name="Python", key="python")
        cls.bob.profile.teaches.add(cls.python)
        cls.when = timezone.localtime(timezone.now() + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
        Availability.objects.create(profile=cls.bob.profile, day=cls.when.weekday(), start="09:00", end="13:00")

    def set_user(self, user):
        self.client.force_login(user)

    def test_signup_and_hash_and_no_role_escalation(self):
        r = self.client.post(reverse("signup"), {"full_name":"New student","email":"NEW@example.com","password":PASSWORD,"confirm":PASSWORD,"is_staff":"true","is_superuser":"true"})
        self.assertRedirects(r, reverse("profile"))
        user = User.objects.get(email="new@example.com")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(Profile.objects.filter(user=user).exists())

    def test_duplicate_email_and_weak_password(self):
        response = self.client.post(reverse("signup"), {"full_name":"New student","email":"ALICE@example.com","password":"12345678","confirm":"12345678"})
        self.assertContains(response, "already exists")
        self.assertEqual(User.objects.filter(email="alice@example.com").count(), 1)
        response = self.client.post(reverse("signup"), {"full_name":"New","email":"new@example.com","password":"12345678","confirm":"12345678"})
        self.assertFalse(User.objects.filter(email="new@example.com").exists())
        self.assertEqual(response.status_code, 200)

    def test_direct_role_access(self):
        for url in ("profile", "find_skills", "sessions"):
            self.assertRedirects(self.client.get(reverse(url)), reverse("login"))
        self.assertRedirects(self.client.get(reverse("admin_dashboard")), reverse("admin_login"))
        self.set_user(self.alice)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin_toggle", args=[self.bob.pk]), {"action":"deactivate"}).status_code, 403)
        self.set_user(self.admin)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)
        for url in ("profile", "find_skills", "sessions"):
            self.assertEqual(self.client.get(reverse(url)).status_code, 403)

    def test_login_logout_and_error(self):
        response = self.client.post(reverse("admin_login"), {"email":"admin@example.com","password":PASSWORD})
        self.assertRedirects(response, reverse("admin_dashboard"))
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))
        response = self.client.post(reverse("admin_login"), {"email":"admin@example.com","password":"wrong"})
        self.assertContains(response, "Invalid email or password")

    def test_separate_login_pages(self):
        self.assertContains(self.client.get(reverse("login")), "User Login")
        self.assertContains(self.client.get(reverse("admin_login")), "Admin Login")
        self.assertNotContains(self.client.get(reverse("login")), 'name="user_type"')
        self.assertNotContains(self.client.get(reverse("admin_login")), 'name="user_type"')
        self.assertContains(self.client.get(reverse("admin_login")), reverse("admin_signup"))

    def test_wrong_role_login_rejected_and_student_stays_student(self):
        credentials = {"email":"alice@example.com","password":PASSWORD}
        response = self.client.post(reverse("admin_login"), {**credentials,"is_staff":"true"})
        self.assertContains(response, "other login page")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("login"), {**credentials,"user_type":"admin"}), reverse("profile"))
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        self.alice.refresh_from_db()
        self.assertFalse(self.alice.is_staff)

    def test_admin_cannot_use_student_login(self):
        credentials = {"email":"admin@example.com","password":PASSWORD}
        response = self.client.post(reverse("login"), credentials)
        self.assertContains(response, "other login page")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("admin_login"), credentials), reverse("admin_dashboard"))
        self.assertEqual(self.client.get(reverse("profile")).status_code, 403)

    def admin_signup_data(self, **overrides):
        return {"full_name":"New Admin", "email":"newadmin@example.com", "password":PASSWORD,
                "confirm":PASSWORD, **overrides}

    def test_admin_signup_blocked_without_authorization(self):
        self.assertEqual(self.client.get(reverse("admin_signup")).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin_signup"), self.admin_signup_data()).status_code, 403)
        self.set_user(self.alice)
        self.assertEqual(self.client.post(reverse("admin_signup"), self.admin_signup_data()).status_code, 403)
        self.assertFalse(User.objects.filter(email="newadmin@example.com").exists())

    def test_existing_admin_can_create_admin_without_changing_own_session(self):
        self.set_user(self.admin)
        self.assertRedirects(self.client.post(reverse("admin_signup"), self.admin_signup_data()), reverse("admin_dashboard"))
        created = User.objects.get(email="newadmin@example.com")
        self.assertTrue(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertTrue(created.check_password(PASSWORD))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.admin.pk)

    @override_settings(DEBUG=True, ALLOWED_HOSTS=["127.0.0.1"])
    def test_local_owner_setup_requires_code_and_loopback(self):
        code = "local-test-setup-secret-123456789"
        with TemporaryDirectory() as tmp, patch.dict("os.environ", {"SKILLSWAP_LOCAL_ADMIN_SETUP":"1"}):
            (Path(tmp) / "Admin_Setup_Code.txt").write_text(code)
            with override_settings(BASE_DIR=Path(tmp)):
                local = {"HTTP_HOST":"127.0.0.1:8000", "REMOTE_ADDR":"127.0.0.1"}
                response = self.client.get(reverse("admin_signup"), **local)
                self.assertContains(response, "Admin setup code")
                bad = self.client.post(reverse("admin_signup"), self.admin_signup_data(setup_code="incorrect"), **local)
                self.assertContains(bad, "Incorrect admin setup code")
                self.assertFalse(User.objects.filter(email="newadmin@example.com").exists())
                remote = {**local, "REMOTE_ADDR":"192.0.2.20"}
                self.assertEqual(self.client.post(reverse("admin_signup"), self.admin_signup_data(setup_code=code), **remote).status_code, 403)
                forwarded = {**local, "HTTP_X_FORWARDED_FOR":"192.0.2.20"}
                self.assertEqual(self.client.post(reverse("admin_signup"), self.admin_signup_data(setup_code=code), **forwarded).status_code, 403)
                response = self.client.post(reverse("admin_signup"), self.admin_signup_data(setup_code=code), **local)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, reverse("admin_login"))
                new = User.objects.get(email="newadmin@example.com")
                self.assertTrue(new.is_staff)
                self.assertTrue(new.check_password(PASSWORD))
                self.assertEqual(self.client.post(reverse("admin_login"), {"email":new.email,"password":PASSWORD}, **local).url, reverse("admin_dashboard"))

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["127.0.0.1"], SECURE_SSL_REDIRECT=False)
    def test_local_admin_bootstrap_disabled_in_production(self):
        with patch.dict("os.environ", {"SKILLSWAP_LOCAL_ADMIN_SETUP":"1"}):
            self.assertEqual(self.client.get(reverse("admin_signup"), HTTP_HOST="127.0.0.1:8000").status_code, 403)

    def test_admin_signup_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(reverse("admin_signup"), self.admin_signup_data()).status_code, 403)

    def test_csrf_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        for url in (reverse("profile"), reverse("logout"), reverse("request_session", args=[self.bob.pk])):
            response = client.post(url, {})
            self.assertEqual(response.status_code, 403)

    def test_profile_validation_and_deduplication(self):
        self.set_user(self.alice)
        values = {"full_name":"Alice","department":"Physics","bio":"<script>alert(1)</script>","teach":"Python, python, PYTHON","learn":"Python","days":["0","0"],"start":"09:00","end":"11:00"}
        self.assertRedirects(self.client.post(reverse("profile"), values), reverse("profile"))
        self.assertEqual(Skill.objects.filter(key="python").count(), 1)
        self.assertEqual(self.alice.profile.teaches.count(), 1)
        self.assertEqual(self.alice.profile.availability.count(), 1)
        values["end"] = "08:00"
        response = self.client.post(reverse("profile"), values)
        self.assertContains(response, "Start time must be earlier")
        self.assertEqual(str(self.alice.profile.availability.get().end), "11:00:00")
        self.set_user(self.bob)
        html = self.client.get(reverse("find_skills")).content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_search_filters_and_injection(self):
        self.set_user(self.alice)
        self.assertContains(self.client.get(reverse("find_skills"), {"skill":"programming","days":self.when.weekday(),"start":"10:00","end":"11:00"}), "Bob")
        self.assertNotContains(self.client.get(reverse("find_skills"), {"start":"14:00"}), "Bob")
        r = self.client.get(reverse("find_skills"), {"skill":"' OR 1=1 --"})
        self.assertContains(r, "0 students found")
        self.assertEqual(User.objects.count(), 4)
        self.assertNotContains(self.client.get(reverse("find_skills"), {"rating":"4"}), "Bob")

    def test_session_workflow_and_object_ownership(self):
        self.set_user(self.alice)
        data = {"skill":self.python.pk,"scheduled_at":self.when.strftime("%Y-%m-%dT%H:%M"),"note":"Learn Python"}
        self.assertRedirects(self.client.post(reverse("request_session", args=[self.bob.pk]), data), reverse("sessions"))
        s = Session.objects.get()
        self.assertContains(self.client.post(reverse("request_session", args=[self.bob.pk]), data), "already exists")
        self.client.post(reverse("session_action", args=[s.pk]), {"action":"accept"})
        s.refresh_from_db()
        self.assertEqual(s.status, Session.Status.PENDING)
        self.set_user(self.carol)
        self.assertEqual(self.client.post(reverse("session_action", args=[s.pk]), {"action":"cancel"}).status_code,404)
        self.set_user(self.bob)
        self.assertRedirects(self.client.post(reverse("session_action", args=[s.pk]), {"action":"accept"}), reverse("sessions"))
        s.refresh_from_db()
        self.assertEqual(s.status, Session.Status.ACCEPTED)
        self.client.post(reverse("session_action", args=[s.pk]), {"action":"complete"})
        s.refresh_from_db()
        self.assertEqual(s.status, Session.Status.ACCEPTED)
        Session.objects.filter(pk=s.pk).update(scheduled_at=timezone.now()-timedelta(hours=1))
        self.client.post(reverse("session_action", args=[s.pk]), {"action":"complete"})
        s.refresh_from_db()
        self.assertEqual(s.status, Session.Status.COMPLETED)
        self.set_user(self.alice)
        self.client.post(reverse("rate_session", args=[s.pk]), {"score":5})
        self.client.post(reverse("rate_session", args=[s.pk]), {"score":2})
        self.assertEqual(Review.objects.get(session=s).score,5)
        self.assertContains(self.client.get(reverse("find_skills"), {"rating":"4.5"}), "Bob")

    def test_admin_controls(self):
        self.set_user(self.admin)
        self.assertRedirects(self.client.post(reverse("admin_toggle", args=[self.bob.pk]), {"action":"deactivate"}), reverse("admin_dashboard"))
        self.bob.refresh_from_db()
        self.assertFalse(self.bob.is_active)
        self.assertEqual(self.client.post(reverse("admin_toggle", args=[self.admin.pk]), {"action":"deactivate"}).status_code,404)
        self.client.post(reverse("admin_toggle", args=[self.bob.pk]), {"action":"activate"})
        self.bob.refresh_from_db()
        self.assertTrue(self.bob.is_active)

    @override_settings(CLOUDINARY_URL="cloudinary://test:test@example")
    @patch("core.views.upload_avatar", return_value=("https://res.cloudinary.com/example/image/upload/avatar.jpg","avatar"))
    def test_avatar_saves_only_remote_reference(self, uploader):
        self.set_user(self.alice)
        buffer = BytesIO()
        Image.new("RGB",(20,20)).save(buffer,format="JPEG")
        upload = SimpleUploadedFile("avatar.jpg", buffer.getvalue(), content_type="image/jpeg")
        self.assertRedirects(self.client.post(reverse("profile"), {"full_name":"Alice","avatar":upload}), reverse("profile"))
        uploader.assert_called_once()
        self.alice.profile.refresh_from_db()
        self.assertTrue(self.alice.profile.avatar_url.startswith("https://res.cloudinary.com/"))
        self.assertEqual(self.alice.profile.avatar_public_id,"avatar")

    def test_pages_render(self):
        for url in ("home","signup","login"):
            self.assertEqual(self.client.get(reverse(url)).status_code,200)
        self.set_user(self.alice)
        for url in ("home","profile","find_skills","sessions"):
            self.assertEqual(self.client.get(reverse(url)).status_code,200)
        self.assertEqual(self.client.get(reverse("request_session", args=[self.bob.pk])).status_code,200)
