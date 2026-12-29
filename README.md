# SkillSwap — Django edition

SkillSwap is now a database-backed web application. The original purple-and-white
homepage, illustration, account pages, profile panels and search-card theme are
retained. This copy is separate from the original HTML/CSS/JavaScript files.
The new features are session management, student-to-student ratings and an admin dashboard.

## 1. Open the website (Windows)

Double-click **Open_SkillSwap.bat** inside the project folder (next to
manage.py). On its first run, it creates a virtual environment, installs the
required packages, and creates the local SQLite database. Python 3.13 or 3.12
must be installed and internet access is needed for package installation.
It then starts the local server and opens the website in your browser.
There is no launcher menu or account-creation command to remember.
Keep the server window open while using SkillSwap.

- **User Login** leads to a dedicated student login. Use **Create User Account**
  to register as a student, then fill in your profile.
- **Admin Login** leads to a dedicated administrator login. Use **Create Admin
  Account** to register an administrator on your own local development computer.
  The local opener generates an owner-only code in Admin_Setup_Code.txt; copy
  this code into the form. Keep it private and never upload it to GitHub.
- An existing administrator can create additional admin accounts after signing
  in, using the **Create Admin** navigation option.
- Django checks the stored is_staff role; submitting a login form never changes
  permissions. Student and Admin accounts cannot enter each other's pages.
- The owner-code signup is disabled outside the loopback-only local development
  mode. Public users cannot create administrator accounts.
- This fresh package starts with an empty database. Every new account must use
  an email not already registered. Reopening the same folder retains all data.

To stop the server, close its command window. Reopen by double-clicking the
same file. The server is local to your computer at http://127.0.0.1:8000/.

## 2. How to test the two types of accounts

**Student:** click Join SkillSwap, create an ordinary account, then fill the
profile. Add teaching/learning skills and choose days and times. Save it.
Create another account in a separate browser or private window. Search the
first account's teaching skill. Request a session within its availability.
Return to the teacher's account and accept or reject from Incoming requests.
Both accounts can see their session status, cancel an accepted session, and
mark it complete once its 30-minute slot has ended. A requester can rate
the teacher once after completion; this updates skill-search ratings.

**Admin:** sign in with an Admin account from step 1. The admin dashboard shows
student counts, active accounts, session activity and student account management.
Deactivate or reactivate an ordinary account. Inactive accounts cannot log in.
Admins do not appear in student search results.

Try opening these URLs directly:

| URL | Guest | Student | Admin |
|---|---|---|---|
| / | Home | Home | Redirect to admin dashboard |
| /profile/ | Login | Allowed | Access denied |
| /find-skills/ | Login | Allowed | Access denied |
| /sessions/ | Login | Allowed | Access denied |
| /admin/ | Admin Login | Access denied | Allowed |

The /admin/ page is SkillSwap's custom Django admin dashboard, NOT the default
Django Admin interface. Admin creation is available to signed-in admins or the
local project owner with the setup code; public signup cannot grant admin privileges.

## 3. How Python, Django and SQLite fit together

The HTML/CSS controls the design. JavaScript provides small UI enhancements
(e.g. skill chips) but does not manage security. The browser submits forms
to Django, which validates them in Python. Django's ORM reads/writes SQLite
and sends the rendered response back.

```text
Browser → Django URL → Python view → validated form → Django ORM → SQLite
                       ↓
                HTML template + data
                       ↓
                     Browser
```

No separate SQLite server and no MySQL/PHP are needed. The `migrate` command
automatically creates **db.sqlite3** in the project folder. You can inspect that
file with a SQLite viewer in VS Code, but do not manually change its tables.

### Database relationships

| Table/model | Purpose and relationships |
|---|---|
| User | One unique email and hashed password; is_staff distinguishes admin from student. |
| Profile | One profile per student, connected to User by a one-to-one relationship. |
| Skill | Shared canonical skill name; unique normalized key avoids duplicate skills. |
| Profile.teaches / Profile.learns | Many-to-many join tables connecting profiles and skills. |
| Availability | Foreign key to Profile; one available time range per day. |
| Session | Foreign keys to requester User, teacher User and Skill; scheduled time and status. |
| Review | One review per completed session, with rating 1–5. |

The project uses Django's built-in password hashing (PBKDF2 with a unique salt),
authentication sessions, form validation and CSRF middleware. The ORM avoids
concatenating user input into SQL. Django's template escaping and restrictive
Content Security Policy help prevent XSS. Access checks run on the server for
every protected URL and every mutation. State changes use POST and CSRF tokens.
Session actions also verify that the authenticated user is one of the participants.

## 4. External image storage (Cloudinary)

No student-uploaded photo is saved inside the project. The app works without
an image provider, displaying student initials. To enable photo uploads:

1. Set up a Cloudinary account and obtain your **CLOUDINARY_URL** from your
   own Cloudinary dashboard. It resembles
   `cloudinary://API_KEY:API_SECRET@CLOUD_NAME`.
2. In the PowerShell terminal, before starting the server:
   ```powershell
   $env:CLOUDINARY_URL = "cloudinary://YOUR_KEY:YOUR_SECRET@YOUR_CLOUD_NAME"
   .\.venv\Scripts\python.exe manage.py runserver
   ```
3. Open Student profile. A Profile photo field appears. Upload a JPEG, PNG or
   WebP under 4 MB and save. The server validates/resizes/re-encodes the image
   and uploads it directly to Cloudinary. SQLite stores only the external URL
   and asset ID. If the external image fails to load, initials remain visible.
   When a photo is replaced the app attempts to remove the previous remote asset.

Keep your real key and secret private. Never put a CLOUDINARY_URL in GitHub.
Live Cloudinary upload needs your own credentials and has not been tested
against your account; an automated test mocks the external provider.

## 5. Important files

```text
SkillSwap_Django/
  manage.py               Django command runner
  requirements.txt        Python packages
  skillswap/
    settings.py           Database, app and security settings
    urls.py               Page routes
    wsgi.py               WSGI server entry point
  core/
    models.py             Database models
    forms.py              Server-side validation
    views.py              Page logic and database operations
    access.py             Student/admin role protection
    cloud.py              Cloudinary upload logic
    middleware.py         Content Security Policy
    tests.py              Authentication, data and security tests
    migrations/           Database schema created with Django
    templates/core/
      base.html           Shared header and footer
      home.html           Your original homepage content
      auth.html           Signup and login
      profile.html        Student profile
      find.html           Skill search and filtering
      request_session.html
      sessions.html
      admin.html
      error.html          Friendly error pages
    static/core/          Original theme CSS and UI-only JavaScript
```

The original demo localStorage accounts, demo students and old browser-stored
password hashes are not copied into SQLite. Register fresh accounts. This is
intentional, because the new passwords are securely hashed by Django and
existing demo/browser data should not be treated as real user records.

## 6. Automated tests

In PowerShell, inside this folder:
```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py check
```
All 19 automated tests passed under Python 3.12 and Django 5.2.20.
Responsive CSS is included, but a browser-rendered mobile/desktop check was not
possible in the build environment. Test the layouts on your device before submission.

Automated tests cover signup, login, password hashes, role restrictions,
CSRF, XSS escaping, search input, duplicate data, profile validation, admin
actions, session ownership and status lifecycle, page rendering, and mocked
Cloudinary upload. They set up a temporary test database and do not modify
your normal SQLite database.

## 7. GitHub submission and deployment

You can upload the entire extracted source project to a GitHub repository.
The included .gitignore excludes the database, local development secret,
virtual environment and generated static files. Commit the migrations and
requirements.txt.

**GitHub Pages cannot run this Django backend.** GitHub stores the code, but
the backend requires a running Python server. For coursework, use the local
Django development server above. For public deployment, use Django-capable
hosting with HTTPS, set DJANGO_DEBUG=0, DJANGO_SECRET_KEY and
DJANGO_ALLOWED_HOSTS via environment variables, serve collected static files,
persist/back up the SQLite database, configure Cloudinary, and add deployment
monitoring and login-abuse/rate-limiting controls. The development server and
local defaults are not suitable for production. SQLite is appropriate for
a small coursework app, not a high-concurrency scheduling service; for larger
deployment migrate the database to a production DB such as PostgreSQL.

No default credentials or test database are distributed. Create your own
admin account using the protected Admin registration form. Sessions use 30-minute slots and
Bangladesh local time as project defaults.
