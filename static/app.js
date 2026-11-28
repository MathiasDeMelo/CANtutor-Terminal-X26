// ============================================================
// app.js – course search with suggestions (form page)
// ============================================================

// ---------- 1. Course list ----------
// PLACEHOLDER: same shape as Mathias' data/computing_courses.json
// (course code -> { grade, name }). When the backend has an endpoint that
// sends the full list, we replace this object with the real data.
const COURSES = {
  ICD2O: { grade: 10, name: "Digital Technology and Innovations in the Changing World" },
  ICS2O: { grade: 10, name: "Introduction to Computer Studies" },
  MPM2D: { grade: 10, name: "Principles of Mathematics" },
  ENG2D: { grade: 10, name: "English" },
  SNC2D: { grade: 10, name: "Science" },
  ICS3U: { grade: 11, name: "Introduction to Computer Science" },
  MCR3U: { grade: 11, name: "Functions" },
  ENG3U: { grade: 11, name: "English" },
  SPH3U: { grade: 11, name: "Physics" },
  ICS4U: { grade: 12, name: "Computer Science" },
  MHF4U: { grade: 12, name: "Advanced Functions" },
  MCV4U: { grade: 12, name: "Calculus and Vectors" },
  ENG4U: { grade: 12, name: "English" },
  SPH4U: { grade: 12, name: "Physics" },
  SCH4U: { grade: 12, name: "Chemistry" }
};

const MAX_SUGGESTIONS = 6;

// ---------- 2. Page elements ----------
const searchInput = document.getElementById("course-search");
const suggestionList = document.getElementById("course-suggestions");
const chipList = document.getElementById("selected-courses");

// ---------- 3. State: what the page currently "knows" ----------
let selected = [];     // codes the student picked, e.g. ["ICS3U", "MCR3U"]
let matches = [];      // codes currently shown in the dropdown
let activeIndex = -1;  // which suggestion is highlighted by the arrow keys (-1 = none)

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
    gradeEl.textContent = "Gr " + COURSES[code].grade;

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
