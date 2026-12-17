# Workbook reference and site coverage audit

## Result

The site is **not a complete replacement** for the green sheets in BIT Planning. It covers the main capstone, graduate, next-semester, Summer and timetable analysis, with the gaps below. This is an information/feature audit against the local site code, not a row-by-row numerical reconciliation of the two calculation engines.

## Heading key and scope

- Bright green (`#00FF00`): the site directly imports/accesses values in that column. This includes conditional source-detail/fallback reads and the complete email-exclusion scan; importing only the sheet name is not sufficient.
- Bright green italic: the site reads it and a formula in another sheet also references its values.
- Blue (`#66B2FF`): only working sheets reference the values in cross-sheet formulas.
- Purple (`#D9A0FF`): at least one non-working sheet references the values; purple takes priority over blue.
- Unchanged: no direct site read or cross-sheet formula reference was found. This does **not** mean safe to delete: same-sheet formulas, query outputs, manual use, macros and other/external workbooks are outside this classification.

The original audit covered Excel Table heading cells on the 15 blue/cyan tabs (195 columns). A follow-up correction also coloured the five directly read CRT review headings outside the table, W7:AA7, bright green without italics. Green, black, grey and uncoloured tabs were excluded. CIV, CIVProvided and CIVStrata are currently uncoloured and were left alone. A working sheet means a tab whose name contains “working”, including StudentsWebWorkings and the grey helper tabs. No table data, formulas, table definitions, queries or other native workbook parts were edited. Header fills and existing font families/sizes/bold remain as supplied; the blue/purple shades are light enough for the dark table headers.

Cross-sheet references include table columns/ranges, direct A1 ranges, defined names and named functions. A reference to an entire data table (including a whole-table error check) includes every data column. References solely to headers/totals and same-sheet formulas do not count. Local defined-name scopes are respected. No INDIRECT formulas were found in this workbook.

The site reads the CRT **review area outside the CreditTransfers table**, rather than its raw query columns. Those review headings sit outside the Excel Table and were initially omitted. This omission is now corrected: Review Student ID (W7), Proposed credit codes (X7), Credit document (Y7), Amendment codes (Z7), and Amendment document (AA7) are bright green. No cross-sheet formulas consume those five review columns, so they are not italic. All CreditTransfers table columns are purple because Stats!EL7 checks the entire query table for errors; its Working Student ID / Working SharePointUrl also feed Triage and StudentsWebWorkings.

### Counts (original 195 Excel Table headings)

| Classification | Headers |
|---|---:|
| site | 117 |
| working only | 35 |
| no cross-sheet reference found | 26 |
| other sheet | 17 |

Of the original 117 green table headings, 98 are italic. The five additional CRT review headings bring the current green total to 122; the italic total remains 98.

## BIT Planning gaps that matter

1. **Independent Summer timetable testing:** the workbook’s Summer Timetable offering day/time grid, clash-free loads and specific 1/2/5/6/7-subject issue flags are not supplied by the site Summer planner. The site tests subject choices and complete pathways; its regular-semester validator is a different view.
2. **Manual Summer overrides and common-subject summaries:** forced per-student Selected values, per-student Summer Major override, and the two common-to-all / ignore-blanks subject summaries are missing. The BIT371 Plan / major control does not replace Summer overrides.
3. **Timetable-change workflow:** the site cannot edit proposed rooms/teachers in its timetable proposal rows, and has no saved Contacted / Agreed / Enrolment updated / Status / Notes resolution log. The credit-review log is separate.
4. **Next-semester demand detail:** the site supplies counts for its proposed/problem subject lists, but not the same complete, separate core/major/elective demand tables and combined potential-student counts.
5. **Specific statistics and graduate fields:** the site lacks some reduced-load and major/elective semester breakdowns, a displayed Summer past-year median, ordinal graduate award ranks and the graduate table’s provisional-versus-confirmed completion counts. Entry cohort is based on recorded intake dates in the site; the workbook first-study field is inferred from result dates.

Both systems use a 24-subject model (14 core, 6 major, 4 electives), but cohort, pending-pass, major-inference and completion rules are not identical. Site planning assumptions are explicit and previews/overrides are generally temporary; workbook manual overrides and recorded resolution logs are not imported. The site’s full pathway forecasts may be stronger in some areas without making the workbook information redundant.

## Green-sheet overview

| Green sheet | Site location | Coverage |
|---|---|---|
| BIT371 | BIT371 likelies | Most capstone fields; Plan / major is temporary; candidate/major presentation differs. |
| graduates | Graduate Results; Full student details | Scores, top-three/ties, majors/history/dates; rank/provisional counts and first-study semantics differ. |
| Next semester - Students | Next Semester; Full student details | Main remaining-requirement/pathway information; no individual Selected override and some list/count fields differ. |
| Next semester - Subjects | Next Semester > Show all | Partial subject/count lists; not the full category demand model. |
| Summer Timetable | Summer planner / regular Timetable validator | No equivalent independent Summer day/time clash analysis. |
| Summer planning - Students | Summer planner | Main remaining/eligible/pathway fields; manual Summer overrides, median display, dense matrix and common-subject summaries differ/missing. |
| Summer planning - Subjects | Summer planner > In demand subjects | Separate category need/ready counts available; no identical combined total-potential table. |
| Timetable Changes | Timetable validator | Proposal impacts/options; no proposed room/teacher editing or saved resolution log. |
| Timetable clashes | Timetable validator | Most eligibility/clash/forecast data; several historical/breakdown measures differ or are absent. |

BIT371 uses theme accent3 (green); graduates uses theme accent6 (dark green). Both were included along with the seven explicit green RGB tabs. The planning workbook itself was not modified.

## Detailed planning field comparison

Available means the business information is displayed/computed somewhere in the site, not necessarily with the same label or on the same page. Partial / different means an alternative presentation, calculation or cohort; Missing means no equivalent field/workflow was found. Internal-only rows are worksheet implementation details.

### BIT371

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| BIT371Students / Row # | Internal only | Workbook row/source helper or spare column; no corresponding site field is needed for the business output. |
| BIT371Students / Student ID | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Family Name | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Given Name | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Emails | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Prerequisites | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Stream | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Past-year mean grade | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Semesters Remaining (stream sensitive) | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Count of passed | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / NS | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / BA | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / SD | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / BIT242 pass | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Subjects passed - code and grade | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Current enrolments | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Major | Partial / different | The selected/inferred Stream and NS/BA/SD counts provide this information, without the two separate workbook columns. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |
| BIT371Students / Major count | Partial / different | The selected/inferred Stream and NS/BA/SD counts provide this information, without the two separate workbook columns. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |
| BIT371Students / Too many electives at graduation? | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Concurrent majors needed | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Eligible major choices | Partial / different | Viable major counts are bold and Plan / major can test a stream. The site does not display the same separate eligible-major list. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |
| BIT371Students / Subjects remaining | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Requirements still needed | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Planning enrolments | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Planned concurrent subjects | Available | script.js:37670 / renderStaffCapstone and analyseBit371Candidate; planning/concurrent choices are available under Plan / major and are temporary site overrides. |
| BIT371Students / Candidate | Partial / different | The site uses candidate/review/completed/current statuses and filters; it is not the same Yes/No workbook field or guaranteed identical cohort. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |

### graduates

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| GraduatesStudents / Student ID | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Family name | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Given name | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Average score - all BIT study | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Overall award rank | Missing | Graduate Results sorts by score and offers Best 3 views, but does not display an ordinal overall-rank column for every student. |
| GraduatesStudents / Major | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Award highlight | Partial / different | Best 3 and Best 3 by major identify leaders/ties, but there is no equivalent combined gold/darker-gold award flag on the All students table. script.js:36897 / Graduate Results |
| GraduatesStudents / Emails | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Completion count (planning) | Partial / different | History/completed/current information is elsewhere in the site; Graduate Results does not reproduce the workbook provisional-completion count and confirmed-count columns. It selects confirmed graduates using passed subjects/earned credits. script.js:38339 / Full student details |
| GraduatesStudents / Confirmed completed | Partial / different | History/completed/current information is elsewhere in the site; Graduate Results does not reproduce the workbook provisional-completion count and confirmed-count columns. It selects confirmed graduates using passed subjects/earned credits. script.js:38339 / Full student details |
| GraduatesStudents / Suspension | Available | Available in Full student details > Status and Triage, rather than the graduate table. script.js:38339 / Full student details |
| GraduatesStudents / First semester of enrolment | Partial / different | Site entry-cohort filtering uses the recorded intake date, while this workbook infers first study from non-credit result dates. First/last result dates are displayed, but the inferred semester field is not. script.js:36897 / Graduate Results |
| GraduatesStudents / Passed results - code and score | Available | script.js:36897 / Graduate Results; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date. |
| GraduatesStudents / Current enrolments | Partial / different | History/completed/current information is elsewhere in the site; Graduate Results does not reproduce the workbook provisional-completion count and confirmed-count columns. It selects confirmed graduates using passed subjects/earned credits. script.js:38339 / Full student details |
| GraduatesStudents / "" | Internal only | Workbook row/source helper or spare column; no corresponding site field is needed for the business output. |

### Next semester - Students

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| NextSemesterStudents / Student ID | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Family name | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Given name | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Emails | Available | Available via Full student details / Email & Phone Chaser, rather than as Next Semester columns. script.js:38339 / Full student details |
| NextSemesterStudents / Mobile | Available | Available via Full student details / Email & Phone Chaser, rather than as Next Semester columns. script.js:38339 / Full student details |
| NextSemesterStudents / Status | Available | Available via Full student details / Email & Phone Chaser, rather than as Next Semester columns. script.js:38339 / Full student details |
| NextSemesterStudents / Suspension flag | Available | Available via Full student details / Email & Phone Chaser, rather than as Next Semester columns. script.js:38339 / Full student details |
| NextSemesterStudents / Selected | Missing | Next Semester has cohort/count/problem filters, but no per-student manual Selected override. |
| NextSemesterStudents / Subjects completed (in Strata) | Partial / different | Completed/remaining information and an explicit pending-pass assumption are available across planning/details views; the same count, assumed-completed list and stream-sensitive semester estimate are not separate Next Semester columns. script.js:37493 / Next Semester, Show all and See details |
| NextSemesterStudents / Subjects remaining - assuming passes this semester | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Semesters Remaining (stream sensitive) | Partial / different | Completed/remaining information and an explicit pending-pass assumption are available across planning/details views; the same count, assumed-completed list and stream-sensitive semester estimate are not separate Next Semester columns. script.js:37493 / Next Semester, Show all and See details |
| NextSemesterStudents / Core subjects not completed | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Major assumed to be | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Major subjects not completed | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Electives not completed | Partial / different | Next Semester shows elective places and compatible recommended subjects; it does not expose the same complete elective-option list in its table. script.js:37493 / Next Semester, Show all and See details |
| NextSemesterStudents / Subjects not completed | Partial / different | Completed/remaining information and an explicit pending-pass assumption are available across planning/details views; the same count, assumed-completed list and stream-sensitive semester estimate are not separate Next Semester columns. script.js:37493 / Next Semester, Show all and See details |
| NextSemesterStudents / Current enrolments (Holds are shown with 'H') | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Completed (assumed will pass this semester) | Partial / different | Completed/remaining information and an explicit pending-pass assumption are available across planning/details views; the same count, assumed-completed list and stream-sensitive semester estimate are not separate Next Semester columns. script.js:37493 / Next Semester, Show all and See details |
| NextSemesterStudents / Failed subjects count | Available | script.js:37493 / Next Semester, Show all and See details; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct. |
| NextSemesterStudents / Failed subjects (detail) | Partial / different | Failed count and full scored study history are available, but Next Semester does not show a separate failed-code/attempt-detail list. script.js:37493 / Next Semester, Show all and See details |
| NextSemesterStudents / First semester of enrolment | Partial / different | The site exposes intake and first result dates; it does not reproduce the workbook inferred-first-study semester column. script.js:38339 / Full student details |
| NextSemesterStudents / Student source index | Internal only | Workbook row/source helper or spare column; no corresponding site field is needed for the business output. |

### Next semester - Subjects

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| NextCoreDemand / Students | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |
| NextCoreDemand / Code | Available | script.js:37493 / Next Semester, Show all and See details; subject codes/names in Show all. |
| NextCoreDemand / Subject name | Available | script.js:37493 / Next Semester, Show all and See details; subject codes/names in Show all. |
| NextMajorDemand / Students | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |
| NextMajorDemand / Code | Available | script.js:37493 / Next Semester, Show all and See details; subject codes/names in Show all. |
| NextMajorDemand / Subject name | Available | script.js:37493 / Next Semester, Show all and See details; subject codes/names in Show all. |
| NextElectiveDemand / Students | Missing | No separate next-semester elective-demand table with these per-subject student counts. Summer demand is for a different planning period. |
| NextElectiveDemand / Code | Missing | No separate next-semester elective-demand table with these per-subject student counts. Summer demand is for a different planning period. |
| NextElectiveDemand / Subject name | Missing | No separate next-semester elective-demand table with these per-subject student counts. Summer demand is for a different planning period. |
| NextDemand / Subject | Available | script.js:37493 / Next Semester, Show all and See details; subject codes/names in Show all. |
| NextDemand / Subject name | Available | script.js:37493 / Next Semester, Show all and See details; subject codes/names in Show all. |
| NextDemand / Category | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |
| NextDemand / Required core | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |
| NextDemand / Major options | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |
| NextDemand / Elective options | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |
| NextDemand / Total potential students | Partial / different | Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. script.js:37493 / Next Semester, Show all and See details |

### Summer Timetable

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| SummerTimetableStudents / Student ID | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Family name | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Given name | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Emails | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Subjects left | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Major / planning stream | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Core left | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Major left | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Electives left | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Core not completed | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Major not completed | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Electives not completed | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Current enrolments | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Failed attempts | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Past 1 Year's grade average | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Needs BIT372 | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Needs BIT371 | Partial / different | Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. script.js:37313 / Summer planner and remaining-subject popups |
| SummerTimetableStudents / Matching summer offers | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / Maximum clash-free summer load | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / Suggested subjects and times | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / Issue to explore | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / 1 left: unavailable | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / 2 left: cannot take both | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / 5 left: cannot take one | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / 6 left: cannot take one | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / 7 left: cannot take two | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |
| SummerTimetableStudents / Assessment | Missing | No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times. |

### Summer planning - Students

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| SummerStudents / Student ID | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Family name | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Given name | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Emails | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Selected | Missing | Summer planner has group filters but no per-student forced inclusion comparable to the workbook Yes override. |
| SummerStudents / Assumed subject count needed after this semester | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Semesters Remaining (stream sensitive) | Partial / different | Remaining requirements and full completion pathways are available, but the workbook count/ceil-by-four summaries are not all separate Summer columns. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Fails History | Partial / different | Summer displays failed-attempt count; full results are in student details, without the same Summer fail-history cell. script.js:38339 / Full student details |
| SummerStudents / Median grade - past year | Missing | The displayed past-year Summer average is numeric mean. Favourable overload assessment can calculate letter median/mode, but their numeric/letter values are not shown as this column. |
| SummerStudents / Not completed in Strata | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Current Enrolments in Strata | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Core needed | Partial / different | Remaining requirements and full completion pathways are available, but the workbook count/ceil-by-four summaries are not all separate Summer columns. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Assumed major | Partial / different | The site distinguishes unsure/assumed majors and can compare feasible pathways, but does not reproduce all workbook tie/override/automatic-major fields. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Major status | Partial / different | The site distinguishes unsure/assumed majors and can compare feasible pathways, but does not reproduce all workbook tie/override/automatic-major fields. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Majors needed | Partial / different | Remaining requirements and full completion pathways are available, but the workbook count/ceil-by-four summaries are not all separate Summer columns. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Electives needed | Partial / different | Remaining requirements and full completion pathways are available, but the workbook count/ceil-by-four summaries are not all separate Summer columns. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Needs BIT371 | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Needs BIT372 | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Core subjects needed | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Major subjects needed | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Elective subjects needed | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Current enrolments2 | Available | script.js:37313 / Summer planner and remaining-subject popups; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere. |
| SummerStudents / Tie / planning notes | Partial / different | The site distinguishes unsure/assumed majors and can compare feasible pathways, but does not reproduce all workbook tie/override/automatic-major fields. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Major override | Missing | No per-student Summer major override. Plan / major overrides belong to BIT371 candidates and are not shared with Summer planner. |
| SummerStudents / Automatic major | Partial / different | The site distinguishes unsure/assumed majors and can compare feasible pathways, but does not reproduce all workbook tie/override/automatic-major fields. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / Major tie | Partial / different | The site distinguishes unsure/assumed majors and can compare feasible pathways, but does not reproduce all workbook tie/override/automatic-major fields. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / NS completed | Available | Counts are available in BIT371 candidates / student major details, rather than Summer planner. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |
| SummerStudents / BA completed | Available | Counts are available in BIT371 candidates / student major details, rather than Summer planner. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |
| SummerStudents / SD completed | Available | Counts are available in BIT371 candidates / student major details, rather than Summer planner. script.js:37670 / renderStaffCapstone and analyseBit371Candidate |
| SummerStudents / BIT105 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT106 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT108 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT111 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT112 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT121 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT230 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT231 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT233 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT236 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT235 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT242 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT213 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT214 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT245 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT246 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT371 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT372 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT352 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT314 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT313 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT353 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT362 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT357 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT356 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT355 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT363 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT358 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT351 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT364 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |
| SummerStudents / BIT241 | Partial / different | Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. script.js:37313 / Summer planner and remaining-subject popups |

### Summer planning - Subjects

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| SummerDemand / Subject | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerDemand / Subject name | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerDemand / Category | Partial / different | Core, major and elective need counts are shown in three separate demand tables. There is no identical combined row or deduplicated total-potential-students column. script.js:37418 / Summer planner > In demand subjects |
| SummerDemand / Required core | Partial / different | Core, major and elective need counts are shown in three separate demand tables. There is no identical combined row or deduplicated total-potential-students column. script.js:37418 / Summer planner > In demand subjects |
| SummerDemand / Major options | Partial / different | Core, major and elective need counts are shown in three separate demand tables. There is no identical combined row or deduplicated total-potential-students column. script.js:37418 / Summer planner > In demand subjects |
| SummerDemand / Elective options | Partial / different | Core, major and elective need counts are shown in three separate demand tables. There is no identical combined row or deduplicated total-potential-students column. script.js:37418 / Summer planner > In demand subjects |
| SummerDemand / Total potential students | Partial / different | Core, major and elective need counts are shown in three separate demand tables. There is no identical combined row or deduplicated total-potential-students column. script.js:37418 / Summer planner > In demand subjects |
| SummerCoreDemand / Students | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerCoreDemand / Code | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerCoreDemand / Subject name | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerMajorDemand / Students | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerMajorDemand / Code | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerMajorDemand / Subject name | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerElectiveDemand / Students | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerElectiveDemand / Code | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |
| SummerElectiveDemand / Subject name | Available | script.js:37418 / Summer planner > In demand subjects; separate core/major/elective tables give code, name, need count and prerequisite-ready count. |

### Timetable Changes

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| ProposedTimetableChanges / Change ID | Partial / different | Multiple proposals can be tested using selected/blank subject rows, but there is no named, saved change record or Active flag. |
| ProposedTimetableChanges / Subject | Available | script.js:36754 / timetable-change input fields |
| ProposedTimetableChanges / Change type | Partial / different | The validator reports invalid inputs, clashes and operational warnings, but not the workbook change-type/status record schema. script.js:36526 / Timetable validator |
| ProposedTimetableChanges / New day / time | Available | script.js:36754 / timetable-change input fields |
| ProposedTimetableChanges / New room | Missing | The site can inspect the saved room/teacher allocation but its proposal inputs only accept subject, rotation, day and time; it cannot propose these room/teacher changes. |
| ProposedTimetableChanges / New teacher(s) | Missing | The site can inspect the saved room/teacher allocation but its proposal inputs only accept subject, rotation, day and time; it cannot propose these room/teacher changes. |
| ProposedTimetableChanges / Active | Partial / different | Multiple proposals can be tested using selected/blank subject rows, but there is no named, saved change record or Active flag. |
| ProposedTimetableChanges / Input status | Partial / different | The validator reports invalid inputs, clashes and operational warnings, but not the workbook change-type/status record schema. script.js:36526 / Timetable validator |
| ProposedTimetableChanges / Operational status | Partial / different | The validator reports invalid inputs, clashes and operational warnings, but not the workbook change-type/status record schema. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Student ID | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Family name | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Given name | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Emails | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Mobile | Available | Available in Full student details / Chaser, not a validator column. script.js:38339 / Full student details |
| TimetableChangeStudents / Suspension flag | Available | Available in Full student details / Chaser, not a validator column. script.js:38339 / Full student details |
| TimetableChangeStudents / Major | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolment count | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Affected subjects | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Impact | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolment 1 | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolment 2 | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolment 3 | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolment 4 | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolment 5 | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Enrolments beyond five | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Eligible Core | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Eligible Major | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Eligible Electives | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Eligible All | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Replacement option 1 | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Replacement option 2 | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Replacement option 3 | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Replacement option 4 | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Replacement option 5 | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Suggested timetable / options to explore | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Plan status | Available | script.js:36526 / Timetable validator; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere. |
| TimetableChangeStudents / Eligible subjects count | Partial / different | The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. script.js:36526 / Timetable validator |
| TimetableChangeStudents / Source index | Internal only | Workbook row/source helper or spare column; no corresponding site field is needed for the business output. |
| TimetableResolutionLog / Change ID | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Student ID | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Original subject | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Proposed replacement | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Contacted | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Agreed | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Enrolment updated | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Status | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Notes | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Record key | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |
| TimetableResolutionLog / Student | Missing | No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature. |

### Timetable clashes

| Workbook table / field | Coverage | Site evidence / distinction |
|---|---|---|
| TimetableClashStudents / Student ID | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Family name | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Given name | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Emails | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Mobile | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Suspension flag | Available | Full student details > Status. script.js:38339 / Full student details |
| TimetableClashStudents / Subjects available count | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Core available count | Partial / different | Subject lists, completed count/history and major certainty are available; some counts/flags must be read from those fields rather than a matching dedicated column. script.js:36526 / Timetable validator |
| TimetableClashStudents / Core subjects available | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Core clashes | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Major locked in | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Major most likely | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Major available count | Partial / different | Subject lists, completed count/history and major certainty are available; some counts/flags must be read from those fields rather than a matching dedicated column. script.js:36526 / Timetable validator |
| TimetableClashStudents / Major subjects available | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Major clashes | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Major undecided | Partial / different | Subject lists, completed count/history and major certainty are available; some counts/flags must be read from those fields rather than a matching dedicated column. script.js:36526 / Timetable validator |
| TimetableClashStudents / Electives available count | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Electives available list | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Elective clashes | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Clash | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Subjects completed count | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Column1 | Internal only | Workbook row/source helper or spare column; no corresponding site field is needed for the business output. |
| TimetableClashStudents / Semesters Remaining (stream sensitive) | Partial / different | The site shows load-only minimum semesters and bounded prerequisite/timetable completion estimates. These are differently defined measures and need not equal the workbook formulas. script.js:36526 / Timetable validator |
| TimetableClashStudents / Minimum semesters to Complete | Partial / different | The site shows load-only minimum semesters and bounded prerequisite/timetable completion estimates. These are differently defined measures and need not equal the workbook formulas. script.js:36526 / Timetable validator |
| TimetableClashStudents / Max core chain length | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Max major chain length | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Major/_x000a_Elective sem's | Missing | The validator does not expose this workbook reduced-load-history / major-elective semester-breakdown column. |
| TimetableClashStudents / Subjects completed | Partial / different | Subject lists, completed count/history and major certainty are available; some counts/flags must be read from those fields rather than a matching dedicated column. script.js:36526 / Timetable validator |
| TimetableClashStudents / Failed subject count | Available | Available in the other planning tools and full history, rather than a validator column. script.js:37493 / Next Semester, Show all and See details |
| TimetableClashStudents / Failed subject list | Partial / different | Full study history supplies failed attempts; there is no dedicated failed-code list in the validator table. script.js:38339 / Full student details |
| TimetableClashStudents / Reduced load sem's | Missing | The validator does not expose this workbook reduced-load-history / major-elective semester-breakdown column. |
| TimetableClashStudents / Forecast status | Available | script.js:36526 / Timetable validator; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status. |
| TimetableClashStudents / Student source index | Internal only | Workbook row/source helper or spare column; no corresponding site field is needed for the business output. |
| TimetableChangeInputs / Subject | Available | script.js:36754 / timetable-change input fields; subject/day/time proposal rows. |
| TimetableChangeInputs / Day / time | Available | script.js:36754 / timetable-change input fields; subject/day/time proposal rows. |

## Blue-table column reference register

Examples identify consuming sheet/cell locations. Named-range/function references are resolved to the source columns; this register records direct cross-sheet dependencies, not every downstream sheet after an intermediate working cell.

### EmailsAdd

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| EmailAdditions / Email | A8 | Green italic | MailEngineWorkings!DB5, DO5; EmailsAddWorkings!HA9, HD9 | enrichStudentRecords: per-header source-detail values (workbook-parser-worker.js and script.js fallback) |
| EmailAdditions / Category | B8 | Green italic | EmailsAddWorkings!HA9, HD9 | enrichStudentRecords: per-header source-detail values (workbook-parser-worker.js and script.js fallback) |
| EmailAdditions / Notes | C8 | Green italic | EmailsAddWorkings!HA9, HD9 | enrichStudentRecords: per-header source-detail values (workbook-parser-worker.js and script.js fallback) |
| EmailAdditions / Effective category | D8 | Green italic | MailEngineWorkings!DO5; EmailsAddWorkings!HA9, HD9 | enrichStudentRecords: per-header source-detail values (workbook-parser-worker.js and script.js fallback) |

### EmailExclusions

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| emailsToExclude / Enter email address here.  | B5 | Green italic | EmailExclusionsWorkings!O6, Q6 | buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details (workbook-parser-worker.js and script.js fallback) |
| emailsToExclude / Reason | C5 | Green italic | EmailExclusionsWorkings!O6, Q6 | buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details (workbook-parser-worker.js and script.js fallback) |
| emailsToExclude / Column1 | D5 | Green | None found | buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details (workbook-parser-worker.js and script.js fallback) |
| emailsToExclude / Column2 | E5 | Green | None found | buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details (workbook-parser-worker.js and script.js fallback) |
| emailsToExclude / Column3 | F5 | Green | None found | buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details (workbook-parser-worker.js and script.js fallback) |
| emailsToExclude / Column4 | G5 | Green | None found | buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details (workbook-parser-worker.js and script.js fallback) |

### EmailNextSem

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| emailsToExclude5 / Enter email address here.  | B6 | Blue | EmailNextSemWorkings!J7, L7 | None |
| emailsToExclude5 / StudentID | C6 | Unchanged | None found | None |
| emailsToExclude5 / Family Name | D6 | Unchanged | None found | None |
| emailsToExclude5 / Given Name | E6 | Unchanged | None found | None |
| emailsToExclude5 / Reason | F6 | Unchanged | None found | None |

### StudentFlagsNextSem

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| StudentFlagsNextSemester / Student Number | A6 | Blue | StudentFlagsNextSemWorkings!K7, L7 | None |
| StudentFlagsNextSemester / First Name | B6 | Unchanged | None found | None |
| StudentFlagsNextSemester / Family Name | C6 | Unchanged | None found | None |
| StudentFlagsNextSemester / Notes | D6 | Unchanged | None found | None |

### StudentFlags

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| NotesOnStudents / Student ID | B3 | Green | None found | buildStudentRecordsFromWorkbook: first matching student-ID and Note columns (workbook-parser-worker.js) |
| NotesOnStudents / Family Name | C3 | Unchanged | None found | None |
| NotesOnStudents / Given Name | D3 | Unchanged | None found | None |
| NotesOnStudents / Institute Email Address | E3 | Unchanged | None found | None |
| NotesOnStudents / Primary Email | F3 | Unchanged | None found | None |
| NotesOnStudents / Note | G3 | Green italic | StudentsWebWorkings!AT2; chaserWorkings!U5, U6 | buildStudentRecordsFromWorkbook: first matching student-ID and Note columns (workbook-parser-worker.js) |
| NotesOnStudents / Column2 | H3 | Unchanged | None found | None |
| NotesOnStudents / Column1 | I3 | Unchanged | None found | None |
| NotesOnStudents / Student ID as String | J3 | Blue | StudentsWebWorkings!AT2; chaserWorkings!AC5 | None |

### CRT

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| CreditTransfers / Modified | A7 | Purple | Stats!EL7 | None |
| CreditTransfers / Name | B7 | Purple | Stats!EL7 | None |
| CreditTransfers / SharePointUrl | C7 | Purple | Stats!EL7 | None |
| CreditTransfers / StudentID as String | D7 | Purple | Stats!EL7 | None |
| CreditTransfers / Modified By | E7 | Purple | Stats!EL7 | None |
| CreditTransfers / StudentFolderName | F7 | Purple | Stats!EL7 | None |
| CreditTransfers / Import Source | G7 | Purple | Stats!EL7 | None |
| CreditTransfers / Imported Student ID | H7 | Purple | Stats!EL7 | None |
| CreditTransfers / Saved Library Link | I7 | Purple | Stats!EL7 | None |
| CreditTransfers / Source record | J7 | Purple | Stats!EL7 | None |
| CreditTransfers / URL status | K7 | Purple | Stats!EL7 | None |
| CreditTransfers / Working spacer | L7 | Purple | Stats!EL7 | None |
| CreditTransfers / Working Student ID | M7 | Purple | Triage!CT5, CT6; Stats!EL7; StudentsWebWorkings!AN2 | None |
| CreditTransfers / Working SharePointUrl | N7 | Purple | Triage!P5, P6; Stats!EL7; StudentsWebWorkings!AN2 | None |
| CreditTransfers / Has usable link | O7 | Purple | Stats!EL7 | None |
| CreditTransfers / Is student folder | P7 | Purple | Stats!EL7 | None |
| CreditTransfers / Links for student | Q7 | Purple | Stats!EL7 | None |

### APP APR

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| APRAPP / Year | A3 | Green | None found | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / Semester | B3 | Green | None found | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / APP or APR | C3 | Green italic | StudentsWebWorkings!AQ2 | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / Student ID | D3 | Green italic | MailEngineWorkings!DA5; StudentWorkings!JI5 | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / First name | E3 | Green | None found | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / Last Name | F3 | Green | None found | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / Excluded | G3 | Green | None found | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |
| APRAPP / Conditions Set | H3 | Green italic | StudentsWebWorkings!AR2 | enrichStudentRecords: per-header academic-progress detail values (workbook-parser-worker.js and script.js fallback) |

### APP APR History

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| APP_History / Year | A5 | Green italic | APPHistoryWorkings!K7 | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / Semester | B5 | Green italic | APPHistoryWorkings!K7 | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / APP or APR | C5 | Green | None found | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / Student ID | D5 | Green italic | MailEngineWorkings!DA5; StudentWorkings!JJ5 | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / First name | E5 | Green | None found | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / Last Name | F5 | Green | None found | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / Excluded | G5 | Green italic | APPHistoryWorkings!K7 | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |
| APP_History / Conditions Set | H5 | Green | None found | enrichStudentRecords: per-header academic-progress history values (workbook-parser-worker.js and script.js fallback) |

### Supps&Holds

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| SuppsAndHolds / Student ID | C8 | Unchanged | None found | None |
| SuppsAndHolds / Family Name | D8 | Unchanged | None found | None |
| SuppsAndHolds / Given Name | E8 | Unchanged | None found | None |
| SuppsAndHolds / Enrolment Unit | F8 | Unchanged | None found | None |
| SuppsAndHolds / FS | G8 | Unchanged | None found | None |
| SuppsAndHolds / Cp | H8 | Unchanged | None found | None |
| SuppsAndHolds / CN | I8 | Unchanged | None found | None |
| SuppsAndHolds / Previous Final Mark | J8 | Unchanged | None found | None |
| SuppsAndHolds / Previous Result ID | K8 | Unchanged | None found | None |
| SuppsAndHolds / Comments | L8 | Unchanged | None found | None |
| SuppsAndHolds / Current Final Marks | M8 | Unchanged | None found | None |
| SuppsAndHolds / Supplementary and Assignment Exam Marks | N8 | Unchanged | None found | None |
| SuppsAndHolds / Grade | O8 | Unchanged | None found | None |
| SuppsAndHolds / Student ID as String2 | P8 | Blue | SuppsHoldsWorkings!R9 | None |

### Results

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| Results / Student ID | B4 | Green italic | StudentFactsWorkings!BA5; ResultsWorkings!T6 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Family Name | C4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Given Name | D4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Enrolment Unit | E4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Result ID | F4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Final Mark | G4 | Green italic | StudentFactsWorkings!BA5; ResultsWorkings!W6 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Result Date | H4 | Green italic | StudentFactsWorkings!BA5; ResultsWorkings!T1, U1 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Year | I4 | Green italic | StudentFactsWorkings!BA5; ResultsWorkings!V1, V6 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / CN | J4 | Green italic | StudentFactsWorkings!BA5; ResultsWorkings!U6 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Cp | K4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Status | L4 | Green italic | StudentFactsWorkings!BA5; MailEngineWorkings!EF5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / FS | M4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Credit Points Earned | N4 | Green italic | StudentFactsWorkings!BA5; MailEngineWorkings!EX5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Credit Points Enrolled | O4 | Green italic | MailEngineWorkings!EX5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Enrolled Class Hours | P4 | Green | None found | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |
| Results / Latest Commencement Date | Q4 | Green italic | StudentFactsWorkings!BA5 | enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools (workbook-parser-worker.js and script.js fallback) |

### Students

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| Student / Student ID | B4 | Green italic | StudentWorkings!A5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Family Name | C4 | Green italic | StudentFlagsNextSem!C7, C8; StudentsWebWorkings!S2; StudentWorkings!B5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Given Name(s) | D4 | Green italic | StudentFlagsNextSem!B7, B8; StudentsWebWorkings!T2; StudentWorkings!C5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Status (E599) | E4 | Green italic | StudentWorkings!D5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Allow Enrol? | F4 | Green italic | StudentsWebWorkings!AK2; StudentWorkings!E5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Suspension Flag | G4 | Green italic | StudentsWebWorkings!AI2; StudentFactsWorkings!BA5; StudentWorkings!F5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Suspension Names | H4 | Green italic | StudentsWebWorkings!AJ2; StudentWorkings!G5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Primary Email | I4 | Green italic | StudentsWebWorkings!U2; StudentFactsWorkings!BA5; MailEngineWorkings!DB5; StudentWorkings!J5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Institute Email Address | J4 | Green italic | StudentsWebWorkings!V2; StudentFactsWorkings!BA5; MailEngineWorkings!DB5; StudentWorkings!K5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Secondary Email | K4 | Green italic | StudentsWebWorkings!W2; MailEngineWorkings!CR5, DB5; StudentWorkings!L5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Mobile | L4 | Green italic | StudentsWebWorkings!X2; StudentWorkings!M5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Date of Birth | M4 | Green italic | StudentWorkings!Q5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Gender | N4 | Green italic | StudentWorkings!N5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Verified USI | O4 | Green italic | StudentWorkings!H5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Visa Type | P4 | Green italic | StudentsWebWorkings!AA2; StudentWorkings!I5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Citizen/Residency Status (E358) | Q4 | Green italic | StudentsWebWorkings!Z2; StudentWorkings!R5 | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Country of Birth | R4 | Green | None found | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Earliest MP course | S4 | Green | None found | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Earliest MP enrolled date | T4 | Green | None found | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |
| Student / Allow Statement Of Results? | U4 | Green | None found | enrichStudentRecords: per-header student detail values (workbook-parser-worker.js and script.js fallback) |

### InternationalOffice

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| InternationalsIO / Directorate | A7 | Green italic | Stats!EL7; InternationalOfficeWorkings!AR8, AS8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Department | B7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Accepted/Offered | C7 | Green italic | Stats!EL7; StudentsWebWorkings!AC2; MailEngineWorkings!CB5, CK5; InternationalOfficeWorkings!BB8, CQ8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Course Code | D7 | Green italic | Stats!EL7; StudentsWebWorkings!J2; MailEngineWorkings!CB5, CL5; InternationalOfficeWorkings!AR8, AT8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Course Description | E7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / External Code | F7 | Green italic | Stats!EL7; InternationalOfficeWorkings!CQ8, CQ9 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Campus | G7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / New/Continuing | H7 | Green italic | Stats!DL7, EL7; MailEngineWorkings!CB5, CK5; InternationalOfficeWorkings!BA8, CQ8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Start Date | I7 | Green italic | Stats!EL7; StudentsWebWorkings!AD2; MailEngineWorkings!CB5, CG5 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / End Date | J7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Location as at 1-Jul | K7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Student ID | L7 | Green italic | Triage!I5, K5; Email&PhoneChaser!AW176, AX176; Stats!ED7, EL7; StudentsWebWorkings!J2; chaserWorkings!N5, O5; ContactRegisterWorkings!A5, R5; MailEngineWorkings!CC5, DA5; EmailExclusionsWorkings!AD6, AD7; StudentFlagsNextSemWorkings!K7, L7; InternationalOfficeWorkings!AR8, AS8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Family + Given Name | M7 | Green italic | Email&PhoneChaser!AW176, AX176; Stats!EL7; chaserWorkings!N5, O5; InternationalOfficeWorkings!AS8, AT8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Birth Date | N7 | Green italic | Stats!EL7; StudentsWebWorkings!Y2; ContactRegisterWorkings!R5 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Gender | O7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Passport | P7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Nationality | Q7 | Green italic | Triage!N5, N6; Stats!EL7; StudentsWebWorkings!Z2; ContactRegisterWorkings!R5 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Primary Email | R7 | Green italic | Triage!I5, K5; Email&PhoneChaser!BA176, BA177; Stats!EK7, EL7; StudentsWebWorkings!U2; chaserWorkings!F5, R5; ContactRegisterWorkings!A5, R5; MailEngineWorkings!CG5, CM5; EmailsAddWorkings!DM10, EB10; EmailExclusionsWorkings!AD6, AD7; InternationalOfficeWorkings!EY2, BE8; ApplicationsWorkings!AJ6, AJ7; AcceptedInternationalWorkings!AD7, AH7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Institute Email | S7 | Green italic | Triage!L5, L6; Email&PhoneChaser!AZ176, AZ177; Stats!EL7; StudentsWebWorkings!V2; chaserWorkings!F5, Q5; ContactRegisterWorkings!A5, R5; MailEngineWorkings!CG5, CM5; EmailsAddWorkings!DM10, EB10; EmailExclusionsWorkings!AD6, AD7; InternationalOfficeWorkings!BF8, BF9 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Mobile | T7 | Green italic | Email&PhoneChaser!AY176, AY177; Stats!EL7; chaserWorkings!P5, P6; ContactRegisterWorkings!R5; InternationalOfficeWorkings!AW8, CM8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Term Address | U7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Term Suburb | V7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Term Pcode | W7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Term Council | X7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Agent  | Y7 | Green italic | Triage!R5, R6; Stats!EL7; InternationalOfficeWorkings!BQ8, CR8 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Agent Contact | Z7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Agent Email | AA7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Visa Type | AB7 | Green italic | Stats!EL7; StudentsWebWorkings!AA2; ContactRegisterWorkings!R5 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Visa Expiry | AC7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Online Offshore? | AD7 | Green italic | Stats!EL7 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / USI | AE7 | Green italic | Stats!EL7; ContactRegisterWorkings!R5 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |
| InternationalsIO / Notes | AF7 | Green italic | Stats!EL7; StudentsWebWorkings!AG2 | enrichStudentRecords: per-header international detail values (workbook-parser-worker.js and script.js fallback) |

### Applications

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| StrataApplications / Created | A5 | Green italic | ApplicationsWorkings!Z6, AA6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Earliest Intake Start Date | B5 | Green italic | ApplicationsWorkings!AL6, DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Earliest Mainstream Intake | C5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Student ID | D5 | Green italic | ApplicationsWorkings!AA6, AO6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Given Name | E5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Family Name | F5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Status | G5 | Green italic | ApplicationsWorkings!BC6, BD6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Email Address | H5 | Green italic | MailEngineWorkings!DB5; ApplicationsWorkings!Z6, AG6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Enrolment Form | I5 | Green italic | ApplicationsWorkings!BK6, DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Verified USI | J5 | Green italic | ApplicationsWorkings!BJ6, DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Basis | K5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Type | L5 | Green italic | ApplicationsWorkings!AK6, CB6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Sex | M5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Mobile | N5 | Green italic | ApplicationsWorkings!AC6, BP6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Name | O5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Birth Date | P5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Description | Q5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Family + Given Name | R5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Column1 | S5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Column2 | T5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |
| StrataApplications / Column3 | U5 | Green italic | ApplicationsWorkings!DK6 | enrichStudentRecords: per-header application detail values (workbook-parser-worker.js and script.js fallback) |

### AcceptedInternational

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| InternationalsStrataAccepted / Student ID | A6 | Blue | MailEngineWorkings!CK5; AcceptedInternationalWorkings!W7, X7 | None |
| InternationalsStrataAccepted / Given Name | B6 | Blue | AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Family Name | C6 | Blue | AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Code | D6 | Blue | AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Status | E6 | Blue | MailEngineWorkings!CK5; AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Visa Type | F6 | Blue | AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Institute Email Address | G6 | Blue | MailEngineWorkings!DB5; AcceptedInternationalWorkings!W7, AR7 | None |
| InternationalsStrataAccepted / Primary Email | H6 | Blue | MailEngineWorkings!DB5; AcceptedInternationalWorkings!W7, AC7 | None |
| InternationalsStrataAccepted / Secondary Email | I6 | Blue | MailEngineWorkings!DB5; AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Mobile | J6 | Blue | AcceptedInternationalWorkings!Y7, AR7 | None |
| InternationalsStrataAccepted / Family + Given Name2 | K6 | Blue | AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Family + Given Name3 | L6 | Blue | AcceptedInternationalWorkings!AR7 | None |
| InternationalsStrataAccepted / Family + Given Name4 | M6 | Blue | AcceptedInternationalWorkings!AR7 | None |

### Diploma

| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |
|---|---|---|---|---|
| MPDiplomaGraduates / Student ID | B6 | Blue | StudentsWebWorkings!J2; ContactRegisterWorkings!A5, R5; MailEngineWorkings!DA5; EmailExclusionsWorkings!AD6, AD7; DiplomaWorkings!AX4, AX5 | None |
| MPDiplomaGraduates / Family Name provided or from Strata | C6 | Blue | DiplomaWorkings!AY4, AY5 | None |
| MPDiplomaGraduates / Given Name provided or from Strata | D6 | Blue | DiplomaWorkings!AZ4, AZ5 | None |
| MPDiplomaGraduates / Full Name provided or from Strata | E6 | Blue | DiplomaWorkings!BA4, BA5 | None |
| MPDiplomaGraduates / Primary email provided or from Strata | F6 | Blue | MailEngineWorkings!DB5; DiplomaWorkings!BB4, BB5 | None |
| MPDiplomaGraduates / Status (ES99) | G6 | Blue | DiplomaWorkings!BC4, BC5 | None |
| MPDiplomaGraduates / Suspension Flag | H6 | Blue | DiplomaWorkings!BD4, BD5 | None |
| MPDiplomaGraduates / Suspension Name | I6 | Blue | DiplomaWorkings!BE4, BE5 | None |
| MPDiplomaGraduates / Mobile | J6 | Blue | ContactRegisterWorkings!R5; DiplomaWorkings!BF4, BF5 | None |
| MPDiplomaGraduates / Do include in mail outs (YN) | K6 | Blue | DiplomaWorkings!BG4, BG5 | None |
| MPDiplomaGraduates / Family Name | L6 | Blue | StudentsWebWorkings!S2; ContactRegisterWorkings!R5; DiplomaWorkings!BH4, BH5 | None |
| MPDiplomaGraduates / Given Name | M6 | Blue | StudentsWebWorkings!T2; ContactRegisterWorkings!R5; DiplomaWorkings!BI4, BI5 | None |
| MPDiplomaGraduates / Institute Email | N6 | Blue | StudentsWebWorkings!V2; ContactRegisterWorkings!A5, R5; MailEngineWorkings!DB5; EmailsAddWorkings!DM10, EB10; EmailExclusionsWorkings!AD6, AD7; DiplomaWorkings!BJ4, BJ5 | None |
| MPDiplomaGraduates / Primary Email | O6 | Blue | StudentsWebWorkings!U2; ContactRegisterWorkings!A5, R5; MailEngineWorkings!DB5; DiplomaWorkings!BK4, BK5 | None |
| MPDiplomaGraduates / Split family name | P6 | Blue | DiplomaWorkings!BL4, BL5 | None |
| MPDiplomaGraduates / Split given name | Q6 | Blue | DiplomaWorkings!BM4, BM5 | None |
| MPDiplomaGraduates / Column4 | R6 | Blue | DiplomaWorkings!BN4, BN5 | None |
| MPDiplomaGraduates / Column5 | S6 | Blue | DiplomaWorkings!BO4, BO5 | None |

## Source locations

- Tracking workbook: C:\Users\addve\OneDrive - Melbourne Polytechnic\General - Bachelor of Information Technology Operations\Enrol 27_S1\Enrolment System\Enrolment Data and Tracking.xlsx
- Planning workbook: C:\Users\addve\OneDrive - Melbourne Polytechnic\General - Bachelor of Information Technology Operations\Enrol 27_S1\Enrolment System\BIT planning, capstone, summer, graduates.xlsx
- Site: script.js, workbook-parser-worker.js and triage-parser-worker.js. Parser whitelists were distinguished from actual value reads.
- Unmodified input snapshots are retained in this audit output folder.
