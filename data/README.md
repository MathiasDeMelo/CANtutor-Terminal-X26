# Ontario course data

`course_rules.json` contains the course metadata and sourced rules for Grades 9–12 across subjects. For rules derived from published focus or emphasis course codes, `source` identifies the curriculum that defines the prerequisite and `mapping_source` identifies the course-code list.

Download the English TXT from the [Ministry Defined Courses catalogue](https://data.ontario.ca/dataset/ministry-defined-courses), save it here as `ontario_courses.txt`, and restart Flask to load the bulk catalogue. The loader reads a delimited file with course code, name or description, and grade columns. A CSV export of the same columns also works when saved under that filename. The ministry catalogue is published under the Open Government Licence – Ontario. It supplies course metadata. Sourced prerequisite options stay in `course_rules.json`.

`GET /api/courses` provides course names, codes, grades, and subjects. Courses organized by level have `grade: null` and a numeric `level` for the picker. Transcript equivalency codes are excluded from course selection. Level-based credits can be submitted in `completed`. The timeline displays courses with assigned grades.

In `POST /api/plan`, `prerequisite_options` is a list of alternatives. Every code within an alternative is required, and meeting any one alternative is enough. An empty list means verified no prerequisites. A null value means eligibility cannot be calculated from course codes. When a sourced condition is available, `prerequisite_note` and `prerequisite_source` explain what else the student needs to check. `requires` lists all referenced codes for drawing the roadmap. Same-grade planned courses are evaluated in possible prerequisite order.

Catalogue entries with `history_only: true` can be selected in completed course history. Exclude these entries from future course choices. Flask also excludes them from the roadmap and from projected credits.

When a roadmap row includes `prerequisite_label`, show it as the student-facing status and display or read `prerequisite_note` alongside it. Use `status` for planner logic. A `prerequisite_source` is included when the note has a source.
