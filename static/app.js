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

let currentPlan = null;   // the latest response from Flask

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
    voiceBanner.hidden = true;
    roadmapFromVoice = false;
    skipped.clear();
    await showPathway(request);
  } catch (err) {
    showPlanStatus(err.message, "error");
  } finally {
    planButton.disabled = false;
    planButton.textContent = "Build my roadmap";
  }
});

// ---------- 7e. The pathway graph ----------
// Shows only the courses that lead to the student's university program:
//
//   Grade 10 ──▶ Grade 11 ──▶ Grade 12 ──▶ University program
//    MPM2D  ──▶  MCR3U   ──▶  MHF4U ──▶ MCV4U ──▶  Engineering
//
// Click a course to "skip" it: Flask works out what that blocks, and any
// program that needed a blocked course turns red.


const roadmapSection = document.getElementById("roadmap");
const roadmapTitle = document.getElementById("roadmap-title");
const roadmapTree = document.getElementById("roadmap-tree");
const voiceBanner = document.getElementById("voice-banner");
const impactBanner = document.getElementById("impact-banner");
const resetSkipsButton = document.getElementById("reset-skips");
const roadmapLegend = document.getElementById("roadmap-legend");

let pathwayRequest = null;    // the student's answers the graph was built from
let skipped = new Set();      // courses the student clicked to skip
let edges = [];               // lines to draw: [{ from, to, className }]

// Real Ontario programs for the goal, with their published course requirements.
// From Flask (GET /api/programs) – the VoiceOS plugin uses the same endpoint.
// Each requirement is a group: { label: "Grade 12 university mathematics", options: [...], count: 1 }
async function fetchPrograms(goal) {
  const response = await fetch("/api/programs?interest=" + encodeURIComponent(goal || "all"));
  if (!response.ok) throw new Error("Can't load university programs right now. Please try again.");
  return (await response.json()).programs;
}

// Which course(s) of a requirement group to draw: ones already taken first,
// then university-prep courses in the catalogue, then the order the school lists them.
function chooseCodes(requirement, completed) {
  const EVERYDAY = ["ENG", "ENL", "MHF", "MCV", "MDM", "MCR", "MPM", "MTH", "SPH", "SCH", "SBI", "SNC", "ICS"];
  const rank = code => completed.has(code) ? 0
    : (COURSES[code] && isUniversityRoute(code)) ? (EVERYDAY.includes(code.slice(0, 3)) ? 1 : 2)
    : 3;   // everyday course (ENG4U) before specialised ones (EAE4U)
  return [...requirement.options].sort((a, b) => rank(a) - rank(b)).slice(0, requirement.count);
}

// The common areas university students go into; each program is filed under one.
const SECTIONS = [
  { name: "Engineering",        match: /engineer/ },
  { name: "Computer Science",   match: /comput|software|programming/ },
  { name: "Health Sciences",    match: /nurs|health|medic|biomed|kinesi|pharm/ },
  { name: "Business",           match: /business|account|commerce|financ|management|econom/ },
  { name: "Science",            match: /scien|biolog|chemi|physic|math/ },
  { name: "Arts & Humanities",  match: /./ }
];
function sectionOf(program) {
  const text = (program.name + " " + (program.fields || []).join(" ")).toLowerCase();
  return SECTIONS.find(section => section.match.test(text)).name;
}

// Prefer university-prep alternatives when a course has several prerequisite options,
// using the backend's own "pathway" label.
function isUniversityRoute(code) {
  const course = COURSES[code];
  if (!course || !course.pathway) return true;
  return /university|academic|open/i.test(course.pathway);
}

function courseGrade(code, rowsByCode) {
  if (rowsByCode[code]) return rowsByCode[code].grade;
  return COURSES[code] ? COURSES[code].grade : null;
}

// Walk backwards from the program requirements to find every course on the way.
// When a course has alternatives ("MCR3U or MCT4C"), pick ONE so the graph stays simple:
// one already completed > a university-route one > the first listed.
// Grade 9 courses are left out: they're before the roadmap starts.
function buildChain(requiredCodes, rowsByCode, completed) {
  const chain = new Set();
  const picks = {};   // code -> the prerequisite codes we drew lines from
  const stack = [...requiredCodes];

  while (stack.length) {
    const code = stack.pop();
    if (chain.has(code)) continue;
    const grade = courseGrade(code, rowsByCode);
    if (grade === null || grade < 10) continue;   // Grade 9 or level-based: before the roadmap
    chain.add(code);
    if (completed.has(code) || !rowsByCode[code]) continue;

    const options = rowsByCode[code].prerequisite_options || [];
    if (!options.length) continue;
    const pick =
      options.find(option => option.every(c => completed.has(c))) ||
      options.find(option => option.every(c => isUniversityRoute(c) && (rowsByCode[c] || COURSES[c]))) ||
      options[0];
    picks[code] = pick;
    stack.push(...pick);
  }
  return { chain, picks };
}

// Build the graph: two calls to Flask.
//   1. Get every course's prerequisites, so we know which courses lead to the goal.
//   2. Send that path as "planned" (minus anything skipped) – Flask marks what's blocked.
// Taking a course means its prerequisites were taken too (Grade 12 English -> 11 -> 10 -> 9).
// Flask works that out, so a Grade 12 course never shows its own prerequisites as missing.
async function withPrerequisites(completedCodes) {
  try {
    const response = await fetch("/api/history/expand", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ completed: completedCodes })
    });
    if (response.ok) return (await response.json()).completed;
  } catch {
    // fall back to what the student entered
  }
  return completedCodes;
}

async function showPathway(request, { scroll = true } = {}) {
  request = { ...request, completed: await withPrerequisites(request.completed) };
  pathwayRequest = request;
  const completed = new Set(request.completed);
  const goal = request.interests === "all" ? "all" : request.interests;
  const programs = await fetchPrograms(goal);
  if (!programs.length) {
    throw new Error(`No university programs match "${goal}" yet. Try a goal like engineering, computer science, nursing or business.`);
  }
  programs.forEach(program => {
    program.chosen = [...new Set(program.requirements.flatMap(r => chooseCodes(r, completed)))];
  });
  const required = [...new Set(programs.flatMap(program => program.chosen))];

  const base = { grade: request.grade, completed: request.completed, interests: "all" };
  const first = await requestPlan(base);
  const firstRows = {};
  first.roadmap.forEach(row => { firstRows[row.code] = row; });

  const { chain, picks } = buildChain(required, firstRows, completed);
  const planned = [...chain].filter(code => firstRows[code] && !completed.has(code));
  skipped = new Set([...skipped].filter(code => planned.includes(code)));

  const plan = await requestPlan({
    ...base,
    planned: planned.filter(code => !skipped.has(code)),
    previous_planned: planned
  });
  currentPlan = plan;
  renderPathway({ request, plan, chain, picks, programs, completed, scroll });
}

// What state each course is in, for colour and lines.
function courseState(code, rowsByCode, completed, grade) {
  if (completed.has(code)) return "done";
  if (skipped.has(code)) return "skipped";
  const row = rowsByCode[code];
  if (!row) return (courseGrade(code, rowsByCode) || 0) < grade ? "missing" : "unknown";
  if (row.status === "blocked") return "blocked";
  if (row.status === "unknown") return "unknown";
  return "ok";
}

const STATE_TEXT = {
  done: "Done ✓",
  ok: "On track",
  blocked: "Blocked",
  missing: "Missing",
  skipped: "Skipped",
  unknown: "Check with guidance"
};
const LOST = new Set(["blocked", "missing", "skipped"]);

// ----- Subject lanes: one coloured row per subject, so lines run straight across -----
// Science sits between Chemistry and Physics so its branches fan out without crossing.
const LANES = [
  { name: "English",          color: "#60a5fa" },
  { name: "Math",             color: "#a78bfa" },
  { name: "Computer Science", color: "#5eead4" },
  { name: "Chemistry",        color: "#f472b6" },
  { name: "Science",          color: "#94a3b8" },
  { name: "Physics",          color: "#fb923c" },
  { name: "Biology",          color: "#4ade80" },
  { name: "Business",         color: "#facc15" }
];
const OTHER_LANE_COLOR = "#cbd5e1";
const SCIENCE_LANES = { SCH: "Chemistry", SPH: "Physics", SBI: "Biology", SNC: "Science" };
const SUBJECT_LANES = { "Mathematics": "Math", "Computer Studies": "Computer Science", "Business Studies": "Business" };

function laneOf(code) {
  if (SCIENCE_LANES[code.slice(0, 3)]) return SCIENCE_LANES[code.slice(0, 3)];
  const subject = COURSES[code] ? COURSES[code].subject : "Other";
  return SUBJECT_LANES[subject] || subject;
}
function laneColor(name) {
  const lane = LANES.find(l => l.name === name);
  return lane ? lane.color : OTHER_LANE_COLOR;
}
function laneRank(name) {
  const i = LANES.findIndex(l => l.name === name);
  return i === -1 ? LANES.length : i;
}

function makeNode(code, label, state, clickable, color, isRequired) {
  const node = document.createElement(clickable ? "button" : "div");
  if (clickable) {
    node.type = "button";
    node.title = state === "skipped" ? "Click to take this course again" : "Click to see what happens if you skip this";
    node.addEventListener("click", () => toggleSkip(code));
  }
  node.className = "node state-" + state;
  node.dataset.code = code;
  node.style.setProperty("--lane-color", color);

  const top = document.createElement("span");
  top.className = "node-top";
  const codeEl = document.createElement("span");
  codeEl.className = "node-code";
  codeEl.textContent = code;
  const stateEl = document.createElement("span");
  stateEl.className = "node-state";
  stateEl.textContent = STATE_TEXT[state];
  top.append(codeEl, stateEl);

  const nameEl = document.createElement("span");
  nameEl.className = "node-name";
  nameEl.textContent = label;
  node.append(top, nameEl);
  if (isRequired) {
    const badge = document.createElement("span");
    badge.className = "node-required";
    badge.textContent = "🎓 Required";
    node.append(badge);
  }
  return node;
}

// Put an element in a grid cell (rows/columns start at 1)
function place(element, row, column, rowSpan = 1) {
  element.style.gridRow = `${row} / span ${rowSpan}`;
  element.style.gridColumn = String(column);
  return element;
}

// Progress bar: how many courses on the path are done (and how many are blocked)
function renderProgress(codes, states, programNames) {
  const total = codes.length;
  const done = codes.filter(code => states[code] === "done").length;
  const blocked = codes.filter(code => LOST.has(states[code])).length;
  document.getElementById("progress-label").textContent =
    "Progress to " + (programNames.length === 1 ? programNames[0] : "university");
  document.getElementById("progress-count").textContent =
    `${done} of ${total} courses done` + (blocked ? ` · ${blocked} blocked` : "");
  const fill = document.getElementById("progress-fill");
  fill.style.width = total ? `${Math.round((done / total) * 100)}%` : "0%";
  fill.classList.toggle("has-blocked", blocked > 0);
}

// Usual order when two courses of a subject are taken in the same grade
const SEQUENCE = { MHF4U: 0, MCV4U: 1, MDM4U: 1 };

function renderPathway({ request, plan, chain, picks, programs, completed, scroll }) {
  const rowsByCode = {};
  plan.roadmap.forEach(row => { rowsByCode[row.code] = row; });
  const codes = [...chain].filter(code => courseGrade(code, rowsByCode) !== null);
  const states = {};
  codes.forEach(code => { states[code] = courseState(code, rowsByCode, completed, request.grade); });
  const requiredCodes = new Set(programs.flatMap(program => program.chosen));

  // Programs: blocked if a requirement group no longer has enough possible courses
  const possible = code => completed.has(code) || (states[code] && !LOST.has(states[code]));
  const programResults = programs.map(program => ({
    ...program,
    missing: program.requirements.filter(r => r.options.filter(possible).length < r.count).map(r => r.label)
  }));

  // ----- Heading -----
  const names = programResults.map(program => program.name);
  roadmapTitle.textContent = names.length === 1 ? `Your path to ${names[0]}` : "Your paths to university";
  renderImpact(plan, states, programResults);
  renderProgress(codes, states, names);

  // Order inside a cell: a course that needs another course from the same grade comes after it
  const step = {};
  const stepOf = code => {
    if (step[code] !== undefined) return step[code];
    step[code] = 0;
    const sameGrade = (picks[code] || []).filter(p => chain.has(p) && courseGrade(p, rowsByCode) === courseGrade(code, rowsByCode));
    step[code] = sameGrade.length ? Math.max(...sameGrade.map(stepOf)) + 1 : 0;
    return step[code];
  };
  codes.forEach(stepOf);

  // ----- Table of subject tracks: one row per subject, one column per grade -----
  const grades = [];
  const firstGrade = Math.min(10, ...codes.map(code => courseGrade(code, rowsByCode)));
  for (let g = Math.max(firstGrade, 10); g <= 12; g++) grades.push(g);
  const laneNames = [...new Set(codes.map(laneOf))].sort((a, b) => laneRank(a) - laneRank(b));
  // Column widths fit the busiest cell of each grade (e.g. MHF4U → MCV4U), the same for every row
  const NODE_WIDTH = 170, ARROW_WIDTH = 26;
  const widths = grades.map(g => {
    const most = Math.max(1, ...laneNames.map(lane =>
      codes.filter(code => laneOf(code) === lane && courseGrade(code, rowsByCode) === g).length));
    return most * NODE_WIDTH + (most - 1) * ARROW_WIDTH;
  });
  const template = `110px ${widths.map(w => w + "px").join(" ")} 36px`;

  roadmapTree.replaceChildren();
  roadmapTree.className = "tracks";

  const header = document.createElement("div");
  header.className = "track track-header";
  header.style.gridTemplateColumns = template;
  header.append(document.createElement("span"));
  grades.forEach(g => {
    const h = document.createElement("span");
    h.textContent = g === request.grade ? `Grade ${g} · now` : g < request.grade ? `Grade ${g} · done` : `Grade ${g}`;
    if (g === request.grade) h.className = "is-now";
    header.append(h);
  });
  header.append(document.createElement("span"));
  roadmapTree.append(header);

  laneNames.forEach(lane => {
    const color = laneColor(lane);
    const inLane = codes.filter(code => laneOf(code) === lane);
    const track = document.createElement("div");
    track.className = "track";
    track.style.gridTemplateColumns = template;
    track.style.setProperty("--lane-color", color);

    const label = document.createElement("span");
    label.className = "track-label";
    label.textContent = lane;
    track.append(label);

    // the straight line through the row, from its first course to the end of the row
    const firstIndex = grades.findIndex(g => inLane.some(code => courseGrade(code, rowsByCode) === g));
    const line = document.createElement("span");
    const laneLost = inLane.some(code => requiredCodes.has(code) && LOST.has(states[code]));
    line.className = "track-line" + (laneLost ? " lost" : "");
    line.style.gridColumn = `${firstIndex + 2} / -1`;
    track.append(line);

    grades.forEach((g, i) => {
      const cell = document.createElement("div");
      cell.className = "track-cell";
      cell.style.gridColumn = String(i + 2);
      inLane.filter(code => courseGrade(code, rowsByCode) === g)
        .sort((a, b) => step[a] - step[b] || (SEQUENCE[a] || 0) - (SEQUENCE[b] || 0) || a.localeCompare(b))
        .forEach((code, k) => {
          if (k > 0) {
            const then = document.createElement("span");
            then.className = "track-then";
            then.textContent = "→";
            cell.append(then);
          }
          const name = rowsByCode[code] ? rowsByCode[code].name : (COURSES[code] ? COURSES[code].name : "");
          const clickable = !completed.has(code) && g >= request.grade;
          const node = makeNode(code, name, states[code], clickable, color, requiredCodes.has(code));
          const needs = (picks[code] || []).filter(p => laneOf(p) !== lane);
          if (needs.length) node.title = (node.title ? node.title + " · " : "") + "Needs " + needs.join(", ");
          cell.append(node);
        });
      track.append(cell);
    });

    // end of row: is this subject's university requirement met?
    const end = document.createElement("span");
    const requiredHere = inLane.filter(code => requiredCodes.has(code));
    end.className = "track-end";
    if (requiredHere.length) {
      const ok = requiredHere.every(code => !LOST.has(states[code]));
      end.textContent = ok ? "✓" : "✗";
      end.classList.add(ok ? "ok" : "lost");
      end.title = ok ? "Requirement on track" : "Requirement blocked";
    }
    end.style.gridColumn = String(grades.length + 2);
    track.append(end);
    roadmapTree.append(track);
  });

  renderGoalPanel(programResults, states, completed);

  edges = [];   // no lines to draw: each row has its own straight track
  resetSkipsButton.hidden = skipped.size === 0;
  roadmapSection.hidden = false;
  if (scroll) roadmapSection.scrollIntoView({ behavior: "smooth" });
}

// "Where this leads": programs grouped by area. Each requirement is a chip in its
// subject's colour, with ✓ (taken or on track) or ✗ (blocked by a skip or a missing course).
function renderGoalPanel(programResults, states, completed) {
  const goalPanel = document.getElementById("goal-panel");
  goalPanel.replaceChildren();
  const heading = document.createElement("h3");
  heading.className = "tree-header";
  heading.textContent = "Where this leads";
  goalPanel.append(heading);

  const bySection = {};
  programResults.forEach(program => { (bySection[sectionOf(program)] = bySection[sectionOf(program)] || []).push(program); });

  SECTIONS.map(section => section.name).filter(name => bySection[name]).forEach(name => {
    const group = document.createElement("section");
    group.className = "goal-section";
    const title = document.createElement("h4");
    title.textContent = name;
    group.append(title);

    bySection[name].forEach(program => {
      const card = document.createElement("article");
      card.className = "program-card " + (program.missing.length ? "program-blocked" : "program-open");

      const top = document.createElement("div");
      top.className = "program-top";
      const programName = document.createElement("span");
      programName.className = "program-name";
      programName.textContent = program.name;
      const status = document.createElement("span");
      status.className = "program-status";
      status.textContent = program.missing.length ? "Blocked" : "Open";
      top.append(programName, status);

      const school = document.createElement("span");
      school.className = "program-school";
      school.textContent = `University program · requirements most schools share`;

      const chips = document.createElement("ul");
      chips.className = "req-chips";
      program.requirements.forEach(requirement => {
        const ok = !program.missing.includes(requirement.label);
        const shown = chooseCodes(requirement, completed);
        const chip = document.createElement("li");
        chip.className = "req-chip" + (ok ? "" : " missing");
        chip.title = requirement.label + (requirement.options.length > 1 ? " – any of " + requirement.options.join(", ") : "");
        chip.style.setProperty("--lane-color", laneColor(laneOf(shown[0])));
        chip.textContent = (ok ? "✓ " : "✗ ") + shown.join(" + ") + (requirement.options.length > shown.length ? " or…" : "");
        chips.append(chip);
      });

      card.append(top, school, chips);
      if (program.missing.length) {
        const needs = document.createElement("p");
        needs.className = "program-needs";
        needs.textContent = "Needs " + program.missing.join(", ");
        card.append(needs);
      }
      group.append(card);
    });
    goalPanel.append(group);
  });
}

// Smooth curve from the right edge of one box to the left edge of the next.
function drawLines() {
  const svg = roadmapTree.querySelector(".tree-lines");
  if (!svg) return;
  svg.replaceChildren();
  svg.setAttribute("width", roadmapTree.scrollWidth);
  svg.setAttribute("height", roadmapTree.scrollHeight);

  const base = roadmapTree.getBoundingClientRect();
  const nodes = {};
  roadmapTree.querySelectorAll(".node").forEach(node => { nodes[node.dataset.code] = node; });

  // Draw "lost" lines last so red sits on top
  [...edges].sort((a, b) => a.className.includes("lost") - b.className.includes("lost")).forEach(edge => {
    const a = nodes[edge.from];
    const b = nodes[edge.to];
    if (!a || !b) return;
    const r1 = a.getBoundingClientRect();
    const r2 = b.getBoundingClientRect();
    const x1 = r1.right - base.left;
    const y1 = r1.top + r1.height / 2 - base.top;
    const x2 = r2.left - base.left;
    const y2 = r2.top + r2.height / 2 - base.top;
    if (x2 <= x1) return;
    const bend = (x2 - x1) / 2;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M ${x1} ${y1} C ${x1 + bend} ${y1}, ${x2 - bend} ${y2}, ${x2} ${y2}`);
    path.setAttribute("class", edge.className);
    if (!edge.className.includes("lost")) path.style.stroke = edge.color;   // subject colour
    svg.append(path);
  });
}

// One plain sentence about what the skips changed.
function renderImpact(plan, states, programResults) {
  if (skipped.size === 0) {
    impactBanner.hidden = true;
    return;
  }
  const blockedCourses = (plan.impact || []).filter(row => row.status === "blocked").map(row => row.code)
    .filter(code => states[code]);
  const blockedPrograms = programResults.filter(program => program.missing.length).map(program => program.name);
  let text = `Skipping ${[...skipped].join(", ")}`;
  if (blockedCourses.length) text += ` blocks ${blockedCourses.join(", ")}`;
  text += blockedPrograms.length ? ` → ${blockedPrograms.join(", ")} closed.` : ". Your programs are still open.";
  impactBanner.textContent = text;
  impactBanner.hidden = false;
}

// Redraw after a skip changes, without scrolling the page
async function rebuildPathway() {
  try {
    await showPathway(pathwayRequest, { scroll: false });
  } catch (err) {
    impactBanner.textContent = err.message;
    impactBanner.hidden = false;
  }
}

function toggleSkip(code) {
  if (skipped.has(code)) skipped.delete(code);
  else skipped.add(code);
  rebuildPathway();
}

resetSkipsButton.addEventListener("click", () => {
  skipped.clear();
  rebuildPathway();
});

window.addEventListener("resize", drawLines);

// ---------- 7f. Voice: the conversation with VoiceOS ----------
// The GCai plugin in VoiceOS sends each step of the conversation to Flask.
// Every 2 seconds we ask Flask for the latest one (GET /api/latest) and show
// "What VoiceOS heard". "Build my roadmap" then draws the same graph as the form.
// After that, follow-ups ("what if I skip Functions?") update the graph live.
const voiceCard = document.getElementById("voice-card");
const voiceStatus = document.getElementById("voice-status");
const voiceHeard = document.getElementById("voice-heard");
const voiceBuildButton = document.getElementById("voice-build");

let lastLatestId = null;
let heardRequest = null;      // latest voice request not yet (or already) drawn
let roadmapFromVoice = false; // true once the student pressed "Build my roadmap" for voice
const PAUSE_BEFORE_BUILD_MS = 2000;   // build the roadmap after a 2-second pause in the conversation
let pauseTimer = null;

// Clicking "Talk to VoiceOS" scrolls to the voice section and asks Flask to start a
// VoiceOS Agent conversation (it double-taps VoiceOS's Agent shortcut on this Mac).
// If that isn't allowed, we open the app and show the shortcut to press instead.
const voiceShortcut = document.getElementById("voice-shortcut");

async function startVoiceConversation() {
  voiceStatus.textContent = "Opening VoiceOS…";
  try {
    const response = await fetch("/api/voice/start", { method: "POST" });
    const result = await response.json();
    voiceShortcut.textContent = result.shortcut || "Control + Option";
    if (result.started) {
      voiceStatus.textContent = "🎙️ VoiceOS is listening – just talk. Say “I'm done” when you're finished.";
      return;
    }
  } catch {
    // Flask unreachable: fall through to opening the app
  }
  voiceStatus.textContent = "Press the shortcut below twice quickly, then just talk.";
}

voiceCard.addEventListener("click", () => setTimeout(startVoiceConversation, 400));
document.getElementById("voice-start").addEventListener("click", startVoiceConversation);

function fillFormFrom(request) {
  const gradeRadio = document.querySelector(`input[name="grade"][value="${request.grade}"]`);
  if (gradeRadio) gradeRadio.checked = true;
  selected = (request.completed || []).filter(code => COURSES[code]);
  renderChips();
  const undecided = request.interests === "all";
  undecidedBox.checked = undecided;
  interestsInput.disabled = undecided;
  interestsInput.value = undecided ? "" : request.interests;
}

// Courses skipped in the conversation = planned before, minus planned now
function skippedIn(request) {
  const planned = request.planned || [];
  return (request.previous_planned || []).filter(code => !planned.includes(code));
}

function showHeard(request) {
  const goal = request.goal && request.goal !== "all" ? request.goal : "Not sure yet";
  const skips = skippedIn(request);
  document.getElementById("heard-grade").textContent = "Grade " + request.grade;
  document.getElementById("heard-courses").textContent = request.completed.length ? request.completed.join(", ") : "None yet";
  document.getElementById("heard-goal").textContent = goal;
  document.getElementById("heard-skipped").textContent = skips.join(", ");
  document.getElementById("heard-skipped-row").hidden = skips.length === 0;
  voiceHeard.hidden = false;
  voiceBuildButton.disabled = false;
}

async function drawVoiceRoadmap(request) {
  fillFormFrom({ ...request, interests: request.goal || request.interests });
  skipped = new Set(skippedIn(request));
  voiceBanner.hidden = false;
  await showPathway(readForm(), { scroll: !roadmapFromVoice });
  roadmapFromVoice = true;
}

voiceBuildButton.addEventListener("click", async () => {
  if (!heardRequest) return;
  voiceBuildButton.disabled = true;
  voiceBuildButton.textContent = "Building…";
  try {
    roadmapFromVoice = false;
    await drawVoiceRoadmap(heardRequest);
    voiceStatus.textContent = "Keep talking – changes show up on your roadmap.";
  } catch (err) {
    voiceStatus.textContent = err.message;
  } finally {
    voiceBuildButton.disabled = false;
    voiceBuildButton.textContent = "Build my roadmap";
  }
});

async function pollLatest() {
  try {
    const response = await fetch("/api/latest");
    if (response.status === 404) {     // no conversation yet: the very next one is new
      if (lastLatestId === null) lastLatestId = 0;
      return;
    }
    if (!response.ok) return;          // some other problem – try again in 2 seconds
    const latest = await response.json();
    if (lastLatestId === null) {       // page just opened: ignore older conversations
      lastLatestId = latest.id;
      return;
    }
    if (latest.id === lastLatestId || !latest.request) return;
    lastLatestId = latest.id;

    heardRequest = latest.request;
    showHeard(heardRequest);
    // Build the roadmap once the conversation pauses for 2 seconds:
    // every new piece of the conversation restarts the timer.
    clearTimeout(pauseTimer);
    voiceStatus.textContent = "Got it… building your roadmap when you pause.";
    pauseTimer = setTimeout(async () => {
      voiceStatus.textContent = "Building your roadmap…";
      try {
        await drawVoiceRoadmap(heardRequest);
        voiceStatus.textContent = "Roadmap ready. To say more, use Control + Option.";
      } catch (err) {
        voiceStatus.textContent = err.message;
      }
    }, PAUSE_BEFORE_BUILD_MS);
  } catch {
    // Flask is down: stay quiet, the page keeps showing what it has
  }
}

setInterval(pollLatest, 2000);
pollLatest();

// ---------- 8. Start: fetch the courses as soon as the page loads ----------
loadCourses();
