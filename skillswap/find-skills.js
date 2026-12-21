(function () {
  "use strict";

  var auth = window.SkillSwapAuth;
  var user = auth && auth.currentUser();
  if (!user) {
    window.location.replace("login.html");
    return;
  }

  var form = document.getElementById("search-form");
  var search = document.getElementById("skill-search");
  var rating = document.getElementById("min-rating");
  var from = document.getElementById("filter-from");
  var to = document.getElementById("filter-to");
  var timeError = document.getElementById("time-error");
  var days = Array.from(form.querySelectorAll(".day"));
  var results = document.getElementById("student-results");
  var empty = document.getElementById("empty-results");
  var heading = document.getElementById("results-heading");

  // Example profiles plus real profiles registered and saved in this same browser.
  // Never display account emails or password information in discovery.
  var students = window.SKILLSWAP_STUDENTS.slice();
  try {
    var accounts = JSON.parse(localStorage.getItem("skillswapUsers")) || {};
    Object.keys(accounts).forEach(function (email) {
      if (email === user.email) return;
      var p = JSON.parse(localStorage.getItem("skillswapProfile:" + email));
      if (!p || !Array.isArray(p.teach) || !p.teach.length) return;
      students.push({
        name: p.fullName || accounts[email].name,
        department: p.department || "",
        skills: p.teach,
        categories: [],
        learn: Array.isArray(p.learn) ? p.learn : [],
        bio: p.bio || "",
        rating: null,
        days: Array.isArray(p.days) ? p.days : [],
        from: p.timeFrom || "",
        to: p.timeTo || ""
      });
    });
  } catch (err) { /* sample data still works if saved profiles cannot be read */ }

  function normalized(value) { return String(value || "").trim().toLowerCase(); }

  // Category aliases also make the original homepage's four Explore links useful.
  var aliases = {
    design: ["design", "ui/ux", "figma", "illustration", "photoshop"],
    programming: ["programming", "python", "web development", "javascript", "java", "coding", "data analysis", "html", "css", "c++"],
    mathematics: ["mathematics", "math", "calculus", "statistics", "algebra", "geometry"],
    languages: ["languages", "english", "bangla", "french", "spanish", "conversation", "public speaking"]
  };

  function matchesQuery(student, q) {
    if (!q) return true;
    var words = student.skills.concat(student.categories || []).map(normalized);
    return words.some(function (word) { return word.includes(q); }) ||
      !!(aliases[q] && aliases[q].some(function (alias) {
        return words.some(function (word) { return word.includes(alias); });
      }));
  }

  function matches(student, query, minimum, selectedDays, start, end) {
    if (!matchesQuery(student, query)) return false;
    if (minimum !== "" && (student.rating === null || student.rating < Number(minimum))) return false;
    if (selectedDays.length && !selectedDays.some(function (d) { return student.days.includes(d); })) return false;

    if (start || end) {
      if (!student.days.length || !student.from || !student.to || student.from >= student.to) return false;
      // The student has to be free for the entire requested range.
      if (start && (student.from > start || student.to <= start)) return false;
      if (end && (student.to < end || student.from >= end)) return false;
    }
    return true;
  }

  function el(tag, className, value) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = value;
    return node;
  }

  function formatTime(value) {
    var parts = value.split(":");
    var hour = Number(parts[0]);
    return (hour % 12 || 12) + ":" + parts[1] + (hour < 12 ? " AM" : " PM");
  }

  function skillList(label, skills) {
    var block = el("div");
    block.appendChild(el("p", "label", label));
    var list = el("ul", "chips");
    skills.forEach(function (s) { list.appendChild(el("li", "chip", s)); });
    block.appendChild(list);
    return block;
  }

  function renderCard(student) {
    var card = el("article", "card student-card");
    var top = el("div", "student-top");
    var initials = student.name.split(/\s+/).slice(0, 2).map(function (s) { return s[0] || ""; }).join("").toUpperCase();
    var avatar = el("span", "student-avatar", initials);
    avatar.setAttribute("aria-hidden", "true");
    var identity = el("div");
    identity.appendChild(el("h3", "student-name", student.name));
    if (student.department) identity.appendChild(el("p", "student-department", student.department));
    top.append(avatar, identity);
    card.appendChild(top);

    var ratingLine = el("div", "student-rating");
    if (student.rating !== null) {
      var star = el("span", "star", "★");
      star.setAttribute("aria-hidden", "true");
      ratingLine.append(star, el("span", "", student.rating.toFixed(1) + " / 5 · Sample student"));
    } else {
      ratingLine.appendChild(el("span", "", "Not rated yet"));
    }
    card.appendChild(ratingLine);
    if (student.bio) card.appendChild(el("p", "student-bio", student.bio));
    card.appendChild(skillList("Can teach", student.skills));
    if (student.learn && student.learn.length) card.appendChild(skillList("Wants to learn", student.learn));

    var availability = el("div", "availability-info");
    availability.appendChild(el("p", "label", "Availability"));
    if (student.days.length && student.from && student.to) {
      availability.append(el("p", "", student.days.join(", ")), el("p", "", formatTime(student.from) + " – " + formatTime(student.to)));
    } else {
      availability.appendChild(el("p", "", "Not set"));
    }
    card.appendChild(availability);
    return card;
  }

  function update() {
    var invalid = !!(from.value && to.value && from.value >= to.value);
    timeError.hidden = !invalid;
    from.setAttribute("aria-invalid", String(invalid));
    to.setAttribute("aria-invalid", String(invalid));
    var activeDays = days.filter(function (button) { return button.getAttribute("aria-pressed") === "true"; })
      .map(function (button) { return button.textContent; });
    var list = invalid ? [] : students.filter(function (student) {
      return matches(student, normalized(search.value), rating.value, activeDays, from.value, to.value);
    });
    heading.textContent = list.length + " student" + (list.length === 1 ? "" : "s") + " found";
    results.replaceChildren();
    list.forEach(function (student) { results.appendChild(renderCard(student)); });
    empty.hidden = list.length > 0 || invalid;
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); update(); });
  [search, from, to].forEach(function (input) {
    input.addEventListener("input", update);
    input.addEventListener("change", update);
  });
  rating.addEventListener("change", update);
  days.forEach(function (button) {
    button.addEventListener("click", function () {
      var on = button.classList.toggle("selected");
      button.setAttribute("aria-pressed", String(on));
      update();
    });
  });
  document.getElementById("clear-filters").addEventListener("click", function () {
    form.reset();
    search.value = "";
    days.forEach(function (button) {
      button.classList.remove("selected");
      button.setAttribute("aria-pressed", "false");
    });
    update();
  });

  search.value = new URLSearchParams(window.location.search).get("skill") || "";
  update();
  document.getElementById("find-main").hidden = false;
})();
