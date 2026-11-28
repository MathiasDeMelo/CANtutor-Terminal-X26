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

    const programResponse = await fetch("/api/programs");
    if (!programResponse.ok) throw new Error("Server answered " + programResponse.status);
    PROGRAMS = (await programResponse.json()).programs;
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

// University programs and the Grade 12 courses they require.
// Loaded from Flask (GET /api/programs) – the VoiceOS plugin uses the same list.
let PROGRAMS = [];

const roadmapSection = document.getElementById("roadmap");
const roadmapTitle = document.getElementById("roadmap-title");
const roadmapSummary = document.getElementById("roadmap-summary");
const roadmapTree = document.getElementById("roadmap-tree");
const voiceBanner = document.getElementById("voice-banner");
const impactBanner = document.getElementById("impact-banner");
const resetSkipsButton = document.getElementById("reset-skips");

let pathwayRequest = null;    // the student's answers the graph was built from
let skipped = new Set();      // courses the student clicked to skip
let edges = [];               // lines to draw: [{ from, to, className }]

// Which programs to show: the ones matching the goal, or all of them if undecided/no match.
function programsFor(goal) {
  const text = (goal || "").toLowerCase();
  const matches = PROGRAMS.filter(program =>
    program.keywords.some(word => new RegExp("\\b" + word).test(text)));
  return matches.length ? matches : PROGRAMS;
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
async function showPathway(request, { scroll = true } = {}) {
  pathwayRequest = request;
  const completed = new Set(request.completed);
  const programs = programsFor(request.interests === "all" ? "" : request.interests);
  const required = [...new Set(programs.flatMap(program => program.requires))];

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

function makeNode(code, label, state, clickable) {
  const node = document.createElement(clickable ? "button" : "div");
  if (clickable) {
    node.type = "button";
    node.title = state === "skipped" ? "Click to take this course again" : "Click to see what happens if you skip this";
    node.addEventListener("click", () => toggleSkip(code));
  }
  node.className = "node state-" + state;
  node.dataset.code = code;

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
  return node;
}

function makeColumn(title, nodes) {
  const column = document.createElement("div");
  column.className = "tree-col";
  const heading = document.createElement("h3");
  heading.textContent = title;
  column.append(heading, ...nodes);
  return column;
}

function renderPathway({ request, plan, chain, picks, programs, completed, scroll }) {
  const rowsByCode = {};
  plan.roadmap.forEach(row => { rowsByCode[row.code] = row; });
  const states = {};
  chain.forEach(code => { states[code] = courseState(code, rowsByCode, completed, request.grade); });

  // Programs: blocked if any required course is lost
  const programResults = programs.map(program => ({
    ...program,
    missing: program.requires.filter(code => !states[code] || LOST.has(states[code]))
  }));

  // ----- Heading -----
  const names = programs.map(program => program.name);
  const years = 13 - request.grade;
  roadmapTitle.textContent = names.length === 1 ? `Your path to ${names[0]}` : "Your paths to university";
  roadmapSummary.textContent =
    `Grade ${request.grade} → Grade 12 → University · ${years} school year${years === 1 ? "" : "s"} to go`;
  renderImpact(plan, states, programResults);

  // ----- Columns -----
  roadmapTree.replaceChildren();
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("tree-lines");
  roadmapTree.append(svg);

  const grades = [...new Set([...chain].map(code => courseGrade(code, rowsByCode)))]
    .filter(grade => grade !== null)
    .sort((a, b) => a - b);

  grades.forEach(grade => {
    const codes = [...chain].filter(code => courseGrade(code, rowsByCode) === grade).sort();
    const nodes = codes.map(code => {
      const name = rowsByCode[code] ? rowsByCode[code].name : (COURSES[code] ? COURSES[code].name : "");
      const clickable = !completed.has(code) && grade >= request.grade;
      return makeNode(code, name, states[code], clickable);
    });
    const label = grade < request.grade ? `Grade ${grade} · before now` : `Grade ${grade}`;
    roadmapTree.append(makeColumn(label, nodes));
  });

  const programNodes = programResults.map(program => {
    const node = document.createElement("div");
    node.className = "node program " + (program.missing.length ? "program-blocked" : "program-open");
    node.dataset.code = "program:" + program.name;
    const title = document.createElement("span");
    title.className = "program-name";
    title.textContent = program.name;
    const status = document.createElement("span");
    status.className = "program-status";
    status.textContent = program.missing.length ? "Blocked · needs " + program.missing.join(", ") : "Open";
    node.append(title, status);
    return node;
  });
  roadmapTree.append(makeColumn("University", programNodes));

  // ----- Lines -----
  edges = [];
  chain.forEach(code => {
    (picks[code] || []).forEach(from => {
      if (!chain.has(from)) return;
      const lost = LOST.has(states[from]) || LOST.has(states[code]);
      edges.push({ from, to: code, className: "edge" + (lost ? " lost" : "") });
    });
  });
  programResults.forEach(program => {
    program.requires.forEach(code => {
      const lost = !states[code] || LOST.has(states[code]);
      edges.push({ from: code, to: "program:" + program.name, className: "edge to-program" + (lost ? " lost" : "") });
    });
  });

  resetSkipsButton.hidden = skipped.size === 0;
  roadmapSection.hidden = false;
  requestAnimationFrame(drawLines);   // wait a frame so the boxes have their final positions
  if (scroll) roadmapSection.scrollIntoView({ behavior: "smooth" });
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

// ---------- 7f. Voice: show plans made through VoiceOS ----------
// Every 2 seconds, ask Flask for the latest plan. When a NEW plan arrives that
// came from VoiceOS (request.source === "voice"), fill in the form to match
// and build the same pathway graph – so form and voice end in the same place.
let lastLatestId = null;
const voiceStatus = document.getElementById("voice-status");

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

async function pollLatest() {
  try {
    const response = await fetch("/api/latest");
    if (response.status === 404) {     // no plan yet: the very next plan is new
      if (lastLatestId === null) lastLatestId = 0;
      return;
    }
    if (!response.ok) return;          // some other problem – try again in 2 seconds
    const latest = await response.json();
    if (lastLatestId === null) {       // first check: remember where we are, don't redraw old plans
      lastLatestId = latest.id;
      return;
    }
    if (latest.id === lastLatestId) return;
    lastLatestId = latest.id;

    if (latest.request && latest.request.source === "voice") {
      const request = latest.request;
      fillFormFrom({ ...request, interests: request.goal || request.interests });
      // Courses skipped in the conversation = planned before, minus planned now
      const planned = request.planned || [];
      skipped = new Set((request.previous_planned || []).filter(code => !planned.includes(code)));
      voiceBanner.hidden = false;
      voiceStatus.textContent = "Got it! Your roadmap is below.";
      await showPathway(readForm());
    }
  } catch {
    // Flask is down: stay quiet, the page keeps showing what it has
  }
}

setInterval(pollLatest, 2000);
pollLatest();

// ---------- 8. Start: fetch the courses as soon as the page loads ----------
loadCourses();
