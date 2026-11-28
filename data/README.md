# Ontario course data

`course_rules.json` contains the course metadata and sourced rules for Grades 9–12 across subjects. For rules derived from published focus or emphasis course codes, `source` identifies the curriculum that defines the prerequisite and `mapping_source` identifies the course-code list.

Download the English TXT from the [Ministry Defined Courses catalogue](https://data.ontario.ca/dataset/ministry-defined-courses), save it here as `ontario_courses.txt`, and restart Flask to load the bulk catalogue. The loader reads a delimited file with course code, name or description, and grade columns. A CSV export of the same columns also works when saved under that filename. The ministry catalogue is published under the Open Government Licence – Ontario. It supplies course metadata. Sourced prerequisite options stay in `course_rules.json`.

`GET /api/courses` provides course names, codes, grades, and subjects. Courses organized by level have `grade: null` and a numeric `level` for the picker. Transcript equivalency codes are excluded from course selection. Level-based credits can be submitted in `completed`. The timeline displays courses with assigned grades.

In `POST /api/plan`, `prerequisite_options` is a list of alternatives. Every code within an alternative is required, and meeting any one alternative is enough. An empty list means verified no prerequisites. A null value means eligibility cannot be calculated from course codes. When a sourced condition is available, `prerequisite_note` and `prerequisite_source` explain what else the student needs to check. `requires` lists all referenced codes for drawing the roadmap. Same-grade planned courses are evaluated in possible prerequisite order.

Catalogue entries with `history_only: true` can be selected in completed course history. Exclude these entries from future course choices. Flask also excludes them from the roadmap and from projected credits.

When a roadmap row includes `prerequisite_label`, show it as the student-facing status and display or read `prerequisite_note` alongside it. Use `status` for planner logic. A `prerequisite_source` is included when the note has a source.

# Grade 12 course history and postsecondary matching

`POST /api/plan` accepts `in_progress` for courses the student is taking now. Grade 12 responses include `course_history.checks` and `course_history.suggested_completed`. A check marked `inferred_met` can be checked off on the form. Ask the student to confirm an exact course code before adding it to `completed`. For a waived prerequisite, include the senior course code in `prerequisite_exceptions` to suppress its inference. A check marked `confirm_timing` means the prerequisite could have been taken concurrently.

`POST /api/postsecondary/matches` accepts a Grade 12 profile with `grade`, `completed`, `interests`, and optional `in_progress`, `planned`, and `prerequisite_exceptions`. Use a subject name such as `computing` or `nursing` as the interest. The response includes programs whose published course requirements are met or would be met by finishing the student's current courses and reachable planned courses. Each result includes the remaining course choices and any additional Grade 12 U/M or U credits needed. Grade requirements, the OSSD, and any supplemental requirements are listed for the student to verify with the institution.

`postsecondary_programs.json` covers selected first-year programs from Ontario universities, public colleges, and Indigenous institutes. University sources include [Ontario Universities' Info](https://ouinfo.ca/programs/) and official admissions pages. The `verified_program_subset` coverage label means the catalogue covers selected programs and campuses. The Royal Military College of Canada has [separate enrolment qualifications](https://www.rmc-cmr.ca/en/registrars-office/canadian-military-colleges) that the course profile cannot establish.

Keep an official admission source with each program. Use separate records when credentials, campuses, or intake rules differ. Each item in `course_requirements` requires the stated number of distinct courses from `options`. The default is one. List recommended courses, portfolios, interviews, and other criteria that require separate review in `additional_requirements`.
