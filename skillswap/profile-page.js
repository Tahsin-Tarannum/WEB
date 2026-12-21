(function () {
  "use strict";

  // Only logged-in students can see this page
  var user = window.SkillSwapAuth && window.SkillSwapAuth.currentUser();
  if (!user) {
    window.location.replace("login.html");
    return;
  }
  var PROFILE_KEY = "skillswapProfile:" + user.email;

  /* ---------- Add / remove skill chips ---------- */
  function makeChip(text) {
    var li = document.createElement("li");
    li.className = "chip";
    li.appendChild(document.createTextNode(text + " "));

    var btn = document.createElement("button");
    btn.type = "button";
    btn.setAttribute("aria-label", "Remove " + text);
    btn.textContent = "×";
    li.appendChild(btn);
    return li;
  }

  function addSkill(group) {
    var input = group.querySelector("input[type='text']");
    var list = group.querySelector(".chips");
    var value = input.value.trim();
    if (!value) return;

    var exists = Array.prototype.some.call(list.children, function (chip) {
      return chip.firstChild.textContent.trim().toLowerCase() === value.toLowerCase();
    });

    if (!exists) list.appendChild(makeChip(value));
    input.value = "";
    input.focus();
  }

  document.querySelectorAll(".skill-group").forEach(function (group) {
    group.querySelector(".add-btn").addEventListener("click", function () {
      addSkill(group);
    });

    // Enter adds the skill instead of submitting the form
    group.querySelector("input[type='text']").addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        addSkill(group);
      }
    });

    // Remove chip
    group.querySelector(".chips").addEventListener("click", function (e) {
      var btn = e.target.closest("button");
      if (btn) btn.parentElement.remove();
    });
  });

  /* ---------- Day toggles ---------- */
  document.querySelectorAll(".day").forEach(function (day) {
    day.addEventListener("click", function () {
      var on = day.classList.toggle("selected");
      day.setAttribute("aria-pressed", on ? "true" : "false");
    });
  });

  /* ---------- Save profile ---------- */
  var form = document.getElementById("profile-form");
  var msg = document.getElementById("save-msg");

  function chipsOf(groupName) {
    return Array.prototype.map.call(
      document.querySelectorAll("[data-group='" + groupName + "'] .chip"),
      function (chip) { return chip.firstChild.textContent.trim(); }
    );
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();

    var name = document.getElementById("fullname").value.trim();
    if (!name) {
      msg.textContent = "Enter your full name to save your profile.";
      msg.className = "save-msg error";
      document.getElementById("fullname").focus();
      return;
    }

    var profile = {
      fullName: name,
      department: document.getElementById("department").value.trim(),
      bio: document.getElementById("bio").value.trim(),
      teach: chipsOf("teach"),
      learn: chipsOf("learn"),
      days: Array.prototype.map.call(
        document.querySelectorAll(".day.selected"),
        function (d) { return d.textContent; }
      ),
      timeFrom: document.getElementById("time-from").value,
      timeTo: document.getElementById("time-to").value
    };

    // Saved in this browser for now. Send `profile` to your PHP/MySQL backend later.
    try {
      localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
    } catch (err) { /* storage unavailable */ }

    msg.textContent = "";
    msg.className = "save-msg";
    savedDialog.showModal();
  });

  /* ---------- "Profile saved" dialog ---------- */
  var savedDialog = document.getElementById("saved-dialog");
  document.getElementById("saved-done").addEventListener("click", function () {
    savedDialog.close();
    // To go to the home page after saving, use: window.location.href = "index.html";
  });

  /* ---------- Restore a saved profile ---------- */
  document.getElementById("fullname").value = user.name;

  try {
    var saved = JSON.parse(localStorage.getItem(PROFILE_KEY));
    if (saved) {
      document.getElementById("fullname").value = saved.fullName || "";
      document.getElementById("department").value = saved.department || "";
      document.getElementById("bio").value = saved.bio || "";
      document.getElementById("time-from").value = saved.timeFrom || "16:00";
      document.getElementById("time-to").value = saved.timeTo || "18:00";

      [["teach", saved.teach], ["learn", saved.learn]].forEach(function (pair) {
        var list = document.querySelector("[data-group='" + pair[0] + "'] .chips");
        if (!pair[1]) return;
        list.innerHTML = "";
        pair[1].forEach(function (s) { list.appendChild(makeChip(s)); });
      });

      document.querySelectorAll(".day").forEach(function (d) {
        var on = (saved.days || []).indexOf(d.textContent) !== -1;
        d.classList.toggle("selected", on);
        d.setAttribute("aria-pressed", on ? "true" : "false");
      });
    }
  } catch (err) { /* no saved profile */ }
})();
