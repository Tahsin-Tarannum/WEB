/*
  SkillSwap auth (demo version)
  Accounts are stored in this browser's localStorage so you can build and test the flow
  in XAMPP. For a real site, move signUp/logIn to PHP + MySQL and use server sessions.
*/
(function () {
  "use strict";

  var USERS_KEY = "skillswapUsers";
  var SESSION_KEY = "skillswapSession";

  function getUsers() {
    try { return JSON.parse(localStorage.getItem(USERS_KEY)) || {}; }
    catch (e) { return {}; }
  }

  function saveUsers(users) {
    localStorage.setItem(USERS_KEY, JSON.stringify(users));
  }

  function hash(text) {
    return crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)).then(function (buf) {
      return Array.prototype.map.call(new Uint8Array(buf), function (b) {
        return ("0" + b.toString(16)).slice(-2);
      }).join("");
    });
  }

  var Auth = {
    currentUser: function () {
      var email = localStorage.getItem(SESSION_KEY);
      var users = getUsers();
      return email && users[email] ? { email: email, name: users[email].name } : null;
    },

    signUp: function (name, email, password) {
      email = email.trim().toLowerCase();
      var users = getUsers();
      if (users[email]) {
        return Promise.resolve({ ok: false, error: "An account with this email already exists. Log in instead." });
      }
      return hash(password).then(function (h) {
        users[email] = { name: name.trim(), password: h };
        saveUsers(users);
        localStorage.setItem(SESSION_KEY, email);
        return { ok: true };
      });
    },

    logIn: function (email, password) {
      email = email.trim().toLowerCase();
      var users = getUsers();
      if (!users[email]) {
        return Promise.resolve({ ok: false, error: "No account found with this email. Join SkillSwap to create one." });
      }
      return hash(password).then(function (h) {
        if (users[email].password !== h) return { ok: false, error: "Incorrect password. Try again." };
        localStorage.setItem(SESSION_KEY, email);
        return { ok: true };
      });
    },

    logOut: function () {
      localStorage.removeItem(SESSION_KEY);
    }
  };

  window.SkillSwapAuth = Auth;

  /* ---------- Navigation buttons ---------- */
  var user = Auth.currentUser();

  // "My profile": profile page if logged in, otherwise the log in page
  document.querySelectorAll("[data-my-profile]").forEach(function (a) {
    a.setAttribute("href", user ? "profile.html" : "login.html");
  });

  // "Join SkillSwap": sign up page, or straight to the profile if already logged in
  document.querySelectorAll("[data-join]").forEach(function (a) {
    a.setAttribute("href", user ? "profile.html" : "signup.html");
  });

  var logout = document.getElementById("logout-link");
  if (logout) {
    logout.addEventListener("click", function (e) {
      e.preventDefault();
      Auth.logOut();
      window.location.href = "index.html";
    });
  }

  /* ---------- Forms ---------- */
  function showError(form, message) {
    var box = form.querySelector(".form-error");
    box.textContent = message;
    box.hidden = !message;
  }

  var signup = document.getElementById("signup-form");
  if (signup) {
    signup.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = signup.elements.name.value.trim();
      var email = signup.elements.email.value.trim();
      var pw = signup.elements.password.value;
      var confirm = signup.elements.confirm.value;

      if (!name || !email) return showError(signup, "Enter your name and email.");
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return showError(signup, "Enter a valid email address.");
      if (pw.length < 6) return showError(signup, "Use a password with at least 6 characters.");
      if (pw !== confirm) return showError(signup, "The passwords don't match.");

      Auth.signUp(name, email, pw).then(function (res) {
        if (!res.ok) return showError(signup, res.error);
        window.location.href = "profile.html";
      });
    });
  }

  var login = document.getElementById("login-form");
  if (login) {
    login.addEventListener("submit", function (e) {
      e.preventDefault();
      var email = login.elements.email.value.trim();
      var pw = login.elements.password.value;

      if (!email || !pw) return showError(login, "Enter your email and password.");

      Auth.logIn(email, pw).then(function (res) {
        if (!res.ok) return showError(login, res.error);
        window.location.href = "profile.html";
      });
    });
  }

  // Already logged in? Skip the sign up / log in pages.
  if ((signup || login) && user) window.location.replace("profile.html");
})();
