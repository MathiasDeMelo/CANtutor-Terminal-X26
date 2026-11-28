// ============================================================
// app.js – course search with suggestions (form page)
// ============================================================

// ---------- 1. Course list (from Mathias' backend) ----------
// Filled in by loadCourses() from GET /api/courses.
// Stored as code -> course, e.g. COURSES["ICS3U"] = { code, name, grade, subject }
let COURSES = {};
const MAX_SUGGESTIONS = 8;

// ---------- 2. Page elements ----------
const searchInput = document.getElementById("course-search");
const suggestionList = document.getElementById("course-suggestions");
const chipList = document.getElementById("selected-courses");
const courseStatus = document.getElementById("course-status");

// ---------- 3. State: what the page currently "knows" ----------
let selected = [];     // codes the student picked, e.g. ["ICS3U", "MCR3U"]
let matches = [];      // codes currently shown in the dropdown
let activeIndex = -1;  // which suggestion is highlighted by the arrow keys (-1 = none)

// ---------- 3b. Load the course list from Flask ----------
// The search box stays disabled until the courses arrive, so the student
// can't type into an empty list. If Flask is down, we say so in plain words.
async function loadCourses() {
  searchInput.disabled = true;
  searchInput.placeholder = "Loading courses…";
  try {
    const response = await fetch("/api/courses");
    if (!response.ok) throw new Error("Server answered " + response.status);
    const data = await response.json();

    COURSES = {};
    data.courses.forEach(course => { COURSES[course.code] = course; });

    searchInput.disabled = false;
    searchInput.placeholder = "e.g. ICS3U or Computer Science";
    courseStatus.hidden = true;
  } catch (err) {
    console.error("Could not load courses:", err);
    searchInput.placeholder = "Courses unavailable";
    courseStatus.textContent = "Can't reach the course list right now. Make sure the backend is running, then refresh.";
    courseStatus.hidden = false;
  }
}

// Most courses have a grade; some (e.g. language levels) have a level instead.
function gradeLabel(course) {
  if (course.grade) return "Gr " + course.grade;
  if (course.level) return "Level " + course.level;
  return "";
}

// ---------- 4. Find courses that match what was typed ----------
// Best matches first: code starts with it > a word in the name starts with it > it appears anywhere.
function findMatches(query) {
  const q = query.trim().toLowerCase();
  if (!q) return [];

  const scored = [];
  for (const [code, course] of Object.entries(COURSES)) {
    if (selected.includes(code)) continue;   // don't suggest what's already picked

    const c = code.toLowerCase();
    const name = course.name.toLowerCase();
    let score;
    if (c.startsWith(q)) score = 0;
    else if (name.split(" ").some(word => word.startsWith(q))) score = 1;
    else if (c.includes(q) || name.includes(q)) score = 2;
    else continue;                            // no match – skip this course

    scored.push({ code, score });
  }

  scored.sort((a, b) => a.score - b.score || a.code.localeCompare(b.code));
  return scored.slice(0, MAX_SUGGESTIONS).map(item => item.code);
}

// Wrap the typed part in <mark> so it stands out, e.g. "Func" in "Functions".
// Builds elements instead of HTML strings, so course names can't break the page.
function highlight(text, query) {
  const fragment = document.createDocumentFragment();
  const start = text.toLowerCase().indexOf(query.trim().toLowerCase());
  if (!query.trim() || start === -1) {
    fragment.append(text);
    return fragment;
  }
  const end = start + query.trim().length;
  const mark = document.createElement("mark");
  mark.textContent = text.slice(start, end);
  fragment.append(text.slice(0, start), mark, text.slice(end));
  return fragment;
}

// ---------- 5. Draw the dropdown ----------
function renderSuggestions() {
  suggestionList.replaceChildren();   // clear old suggestions

  if (matches.length === 0) {
    const typed = searchInput.value.trim();
    if (typed) {
      const empty = document.createElement("li");
      empty.className = "suggestion-empty";
      empty.textContent = `No course matches "${typed}"`;
      suggestionList.append(empty);
    }
    setOpen(Boolean(typed));
    return;
  }

  matches.forEach((code, i) => {
    const item = document.createElement("li");
    item.id = "suggestion-" + i;
    item.className = "suggestion" + (i === activeIndex ? " active" : "");
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", i === activeIndex);

    const codeEl = document.createElement("span");
    codeEl.className = "suggestion-code";
    codeEl.append(highlight(code, searchInput.value));

    const nameEl = document.createElement("span");
    nameEl.className = "suggestion-name";
    nameEl.append(highlight(COURSES[code].name, searchInput.value));

    const gradeEl = document.createElement("span");
    gradeEl.className = "suggestion-grade";
    gradeEl.textContent = gradeLabel(COURSES[code]);

    item.append(codeEl, nameEl, gradeEl);
    // "mousedown" fires before the input loses focus, so the click isn't lost
    item.addEventListener("mousedown", event => {
      event.preventDefault();
      addCourse(code);
    });
    suggestionList.append(item);
  });

  setOpen(true);
  searchInput.setAttribute("aria-activedescendant", activeIndex >= 0 ? "suggestion-" + activeIndex : "");
}

function setOpen(isOpen) {
  suggestionList.hidden = !isOpen;
  searchInput.setAttribute("aria-expanded", isOpen);
}

// ---------- 6. Picked courses (chips) ----------
function addCourse(code) {
  selected.push(code);
  searchInput.value = "";
  matches = [];
  activeIndex = -1;
  renderSuggestions();
  renderChips();
  searchInput.focus();
}

function removeCourse(code) {
  selected = selected.filter(c => c !== code);
  renderChips();
}

function renderChips() {
  chipList.replaceChildren();
  selected.forEach(code => {
    const chip = document.createElement("li");
    chip.className = "chip";

    const codeEl = document.createElement("span");
    codeEl.className = "chip-code";
    codeEl.textContent = code;

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "chip-remove";
    removeBtn.setAttribute("aria-label", "Remove " + code);
    removeBtn.textContent = "×";
    removeBtn.addEventListener("click", () => removeCourse(code));

    chip.append(codeEl, " " + COURSES[code].name, removeBtn);
    chipList.append(chip);
  });
}

// ---------- 7. Listen to the search box ----------
// Every keystroke: recalculate matches and redraw the dropdown.
searchInput.addEventListener("input", () => {
  matches = findMatches(searchInput.value);
  activeIndex = matches.length > 0 ? 0 : -1;   // pre-highlight the best guess
  renderSuggestions();
});

// Keyboard: ↓ ↑ move, Enter picks, Esc closes, Backspace on empty removes the last chip.
searchInput.addEventListener("keydown", event => {
  if (event.key === "ArrowDown" && matches.length) {
    event.preventDefault();
    activeIndex = (activeIndex + 1) % matches.length;
    renderSuggestions();
  } else if (event.key === "ArrowUp" && matches.length) {
    event.preventDefault();
    activeIndex = (activeIndex - 1 + matches.length) % matches.length;
    renderSuggestions();
  } else if (event.key === "Enter") {
    event.preventDefault();
    if (activeIndex >= 0) addCourse(matches[activeIndex]);
  } else if (event.key === "Escape") {
    setOpen(false);
  } else if (event.key === "Backspace" && searchInput.value === "" && selected.length) {
    removeCourse(selected[selected.length - 1]);
  }
});

// Close the dropdown when you click somewhere else
searchInput.addEventListener("blur", () => setOpen(false));

// ---------- 7b. "What do you want to study?" ----------
const interestsInput = document.getElementById("interests");
const undecidedBox = document.getElementById("undecided");

// Ticking "Not sure yet" greys out the text box, since we'll show every option.
undecidedBox.addEventListener("change", () => {
  interestsInput.disabled = undecidedBox.checked;
});

// ---------- 7c. Collect the answers ----------
// Returns the request body for POST /api/plan, in the agreed shape:
// { grade: 11, completed: ["ICS3U"], interests: "computer science" }
// "all" is the backend's word for "show every course" (used when undecided).
function readForm() {
  const gradeChoice = document.querySelector('input[name="grade"]:checked');
  return {
    grade: gradeChoice ? Number(gradeChoice.value) : null,
    completed: [...selected],
    interests: undecidedBox.checked ? "all" : interestsInput.value.trim()
  };
}

// ---------- 7d. Send the form to Flask ----------
const planForm = document.getElementById("plan-form");
const planButton = document.getElementById("plan-btn");
const planStatus = document.getElementById("plan-status");

let currentPlan = null;   // the latest roadmap from Flask; drawn on screen in the next step

// kind = "error" (red) or "info" (grey). Empty text hides the line.
function showPlanStatus(text, kind) {
  planStatus.textContent = text;
  planStatus.className = "form-status" + (kind === "info" ? " info" : "");
  planStatus.hidden = !text;
}

// Check the answers before sending, so the student gets a clear message
// instead of an error from the server.
function findProblem(request) {
  if (!request.grade) return "Pick your grade first.";
  if (!request.interests) return "Tell us what you want to study, or tick \"Not sure yet\".";
  return "";
}

// POST the answers to /api/plan and return the roadmap.
// Throws an Error with a friendly message if anything goes wrong.
async function requestPlan(request) {
  let response;
  try {
    response = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request)
    });
  } catch {
    // fetch itself fails when Flask isn't running at all
    throw new Error("Can't reach the planner right now. Make sure the backend is running and try again.");
  }

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The planner sent back something unexpected. Please try again.");
  }
  if (!response.ok) {
    // Flask sends { "error": "..." } when the request is wrong
    throw new Error(data.error || "The planner couldn't build that roadmap.");
  }
  return data;
}

planForm.addEventListener("submit", async event => {
  event.preventDefault();   // stop the browser from reloading the page

  const request = readForm();
  const problem = findProblem(request);
  if (problem) {
    showPlanStatus(problem, "error");
    return;
  }

  planButton.disabled = true;
  planButton.textContent = "Building…";
  showPlanStatus("");

  try {
    currentPlan = await requestPlan(request);
    renderRoadmap(currentPlan, request);
  } catch (err) {
    showPlanStatus(err.message, "error");
  } finally {
    planButton.disabled = false;
    planButton.textContent = "Build my roadmap";
  }
});

// ---------- 7e. Draw the roadmap ----------
// Flask sends a flat list of courses: { grade, code, name, status, prerequisite_options, ... }
// We group them by grade and draw one card per course.
const roadmapSection = document.getElementById("roadmap");
const roadmapGrid = document.getElementById("roadmap-grid");
const roadmapSummary = document.getElementById("roadmap-summary");

// Short status text for the card. Flask's own label wins when it sends one.
const STATUS_TEXT = {
  eligible: "Ready",
  conditional: "Needs a course first",
  available_if_planned: "OK if you plan ahead",
  blocked: "Missing prerequisite",
  unknown: "Check with guidance"
};

// prerequisite_options is a list of alternatives: [["MCR3U"], ["MCF3M"]]
// -> "MCR3U or MCF3M". Codes inside one alternative are all required ("A and B").
// Long lists are shortened so the card stays readable.
function describeOptions(options) {
  const alternatives = options.map(option => option.join(" and "));
  if (alternatives.length > 3) {
    return alternatives.slice(0, 2).join(", ") + ` or ${alternatives.length - 2} others`;
  }
  if (alternatives.length > 1) {
    return alternatives.slice(0, -1).join(", ") + " or " + alternatives[alternatives.length - 1];
  }
  return alternatives[0];
}

function makeCourseCard(course) {
  const card = document.createElement("article");
  card.className = "course-card status-" + course.status;

  const top = document.createElement("div");
  top.className = "course-top";
  const code = document.createElement("span");
  code.className = "course-code";
  code.textContent = course.code;
  const pill = document.createElement("span");
  pill.className = "status-pill";
  pill.textContent = course.prerequisite_label || STATUS_TEXT[course.status] || course.status;
  top.append(code, pill);

  const name = document.createElement("div");
  name.className = "course-name";
  name.textContent = course.name;
  card.append(top, name);

  // "Needs ICS3U" – only when the student can't take it yet
  const options = course.prerequisite_options;
  if (course.status !== "eligible" && options && options.length) {
    const req = document.createElement("p");
    req.className = "course-req";
    const codes = document.createElement("strong");
    codes.textContent = describeOptions(options);
    req.append("Needs ", codes);
    card.append(req);
  }

  if (course.prerequisite_note) {
    const note = document.createElement("p");
    note.className = "course-note";
    note.textContent = course.prerequisite_note;
    card.append(note);
  }
  return card;
}

function renderRoadmap(plan, request) {
  roadmapGrid.replaceChildren();
  const courses = plan.roadmap || [];

  const goal = request.interests === "all" ? "every subject" : `"${request.interests}"`;
  roadmapSummary.textContent =
    `Grade ${request.grade} onward · ${goal} · ${courses.length} course${courses.length === 1 ? "" : "s"}`;

  if (courses.length === 0) {
    const empty = document.createElement("p");
    empty.className = "roadmap-empty";
    empty.textContent = "No courses matched that goal. Try another subject, or tick \"Not sure yet\".";
    roadmapGrid.append(empty);
  }

  // Group by grade: { 11: [...], 12: [...] }
  const byGrade = {};
  courses.forEach(course => {
    (byGrade[course.grade] = byGrade[course.grade] || []).push(course);
  });

  Object.keys(byGrade).sort((a, b) => a - b).forEach(grade => {
    const column = document.createElement("div");
    column.className = "roadmap-col";

    const heading = document.createElement("h3");
    const gradeText = document.createElement("span");
    gradeText.textContent = "Grade " + grade;
    heading.append(gradeText, ` · ${byGrade[grade].length}`);

    const cards = document.createElement("div");
    cards.className = "roadmap-cards";
    byGrade[grade].forEach(course => cards.append(makeCourseCard(course)));

    column.append(heading, cards);
    roadmapGrid.append(column);
  });

  roadmapSection.hidden = false;
  roadmapSection.scrollIntoView({ behavior: "smooth" });
}

// ---------- 8. Start: fetch the courses as soon as the page loads ----------
loadCourses();
