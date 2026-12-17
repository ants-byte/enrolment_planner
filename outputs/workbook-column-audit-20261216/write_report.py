from pathlib import Path
import json,collections
ROOT=Path(__file__).resolve().parent
audit=json.loads((ROOT/'column-audit.json').read_text());plan=json.loads((ROOT/'planning-inventory.json').read_text())
script=Path('script.js').read_text(encoding='utf-8')
def line(text):return script[:script.index(text)].count('\n')+1
places={
 'capstone':f"script.js:{line('  const renderStaffCapstone=')} / renderStaffCapstone and analyseBit371Candidate",
 'graduates':f"script.js:{line('  const staffGraduateColumns =')} / Graduate Results",
 'next':f"script.js:{line('  const buildNextSemesterPlannerTable=')} / Next Semester, Show all and See details",
 'summer':f"script.js:{line('  const summerPlannerTable=')} / Summer planner and remaining-subject popups",
 'demand':f"script.js:{line('  const showSummerDemand=')} / Summer planner > In demand subjects",
 'timetable':f"script.js:{line('  const deliveryImpactColumns =')} / Timetable validator",
 'change':f"script.js:{line('  const readTimetableChanges=')} / timetable-change input fields",
 'details':f"script.js:{line('  const buildFullStudentDetails =')} / Full student details",
}
def result(status,text):return status,text
yes=lambda text:result('Available',text)
partial=lambda text:result('Partial / different',text)
no=lambda text:result('Missing',text)
internal=lambda text:result('Internal only',text)
def compare(sheet,table,column):
    c=column.lower()
    if c in ['row #','student source index','source index','column1','""']:
        return internal('Workbook row/source helper or spare column; no corresponding site field is needed for the business output.')
    if table=='TimetableResolutionLog':
        return no('No timetable-change resolution log in the site: change/student/replacement keys, contacted/agreed/enrolment-updated ticks, status and notes are not persisted together. Credit-review resolutions are a different feature.')
    if table=='ProposedTimetableChanges':
        if column in ['Subject','New day / time']:return yes(places['change'])
        if column in ['New room','New teacher(s)']:return no('The site can inspect the saved room/teacher allocation but its proposal inputs only accept subject, rotation, day and time; it cannot propose these room/teacher changes.')
        if column in ['Change ID','Active']:return partial('Multiple proposals can be tested using selected/blank subject rows, but there is no named, saved change record or Active flag.')
        return partial('The validator reports invalid inputs, clashes and operational warnings, but not the workbook change-type/status record schema. '+places['timetable'])
    if sheet=='Summer Timetable':
        if column in ['Student ID','Family name','Given name','Emails','Subjects left','Major / planning stream','Core left','Major left','Electives left','Core not completed','Major not completed','Electives not completed','Current enrolments','Failed attempts',"Past 1 Year's grade average",'Needs BIT372','Needs BIT371']:
            return partial('Underlying identity/requirements/history information is available in Summer planner, BIT371 candidates or Full student details. There is no independent Summer timetable view. '+places['summer'])
        return no('No independent Summer day/time offering grid, per-student clash-free Summer load or these 1/2/5/6/7-remaining timetable issue flags. Summer planner selects subject codes and checks course pathways, not Summer meeting times.')
    if sheet=='Next semester - Subjects':
        if table=='NextElectiveDemand':return no('No separate next-semester elective-demand table with these per-subject student counts. Summer demand is for a different planning period.')
        if column in ['Code','Subject','Subject name']:return yes(places['next']+'; subject codes/names in Show all.')
        return partial('Next Semester > Show all supplies student counts for its proposed/problem subject lists, not the workbook full core/major/elective demand breakdown or combined potential-student total. '+places['next'])
    if sheet=='Summer planning - Subjects':
        if table=='SummerDemand' and column in ['Category','Required core','Major options','Elective options','Total potential students']:
            return partial('Core, major and elective need counts are shown in three separate demand tables. There is no identical combined row or deduplicated total-potential-students column. '+places['demand'])
        return yes(places['demand']+'; separate core/major/elective tables give code, name, need count and prerequisite-ready count.')
    if table=='BIT371Students':
        if column in ['Major','Major count']:return partial('The selected/inferred Stream and NS/BA/SD counts provide this information, without the two separate workbook columns. '+places['capstone'])
        if column=='Eligible major choices':return partial('Viable major counts are bold and Plan / major can test a stream. The site does not display the same separate eligible-major list. '+places['capstone'])
        if column=='Candidate':return partial('The site uses candidate/review/completed/current statuses and filters; it is not the same Yes/No workbook field or guaranteed identical cohort. '+places['capstone'])
        return yes(places['capstone']+'; planning/concurrent choices are available under Plan / major and are temporary site overrides.')
    if table=='GraduatesStudents':
        if column=='Overall award rank':return no('Graduate Results sorts by score and offers Best 3 views, but does not display an ordinal overall-rank column for every student.')
        if column=='Award highlight':return partial('Best 3 and Best 3 by major identify leaders/ties, but there is no equivalent combined gold/darker-gold award flag on the All students table. '+places['graduates'])
        if column in ['Completion count (planning)','Confirmed completed','Current enrolments']:
            return partial('History/completed/current information is elsewhere in the site; Graduate Results does not reproduce the workbook provisional-completion count and confirmed-count columns. It selects confirmed graduates using passed subjects/earned credits. '+places['details'])
        if column=='First semester of enrolment':return partial('Site entry-cohort filtering uses the recorded intake date, while this workbook infers first study from non-credit result dates. First/last result dates are displayed, but the inferred semester field is not. '+places['graduates'])
        if column=='Suspension':return yes('Available in Full student details > Status and Triage, rather than the graduate table. '+places['details'])
        return yes(places['graduates']+'; score uses unrounded numeric marks for ranking; history includes code, grade, mark and date.')
    if table=='NextSemesterStudents':
        if column=='Selected':return no('Next Semester has cohort/count/problem filters, but no per-student manual Selected override.')
        if column in ['Status','Suspension flag','Mobile','Emails']:
            return yes('Available via Full student details / Email & Phone Chaser, rather than as Next Semester columns. '+places['details'])
        if column=='First semester of enrolment':return partial('The site exposes intake and first result dates; it does not reproduce the workbook inferred-first-study semester column. '+places['details'])
        if column=='Failed subjects (detail)':return partial('Failed count and full scored study history are available, but Next Semester does not show a separate failed-code/attempt-detail list. '+places['next'])
        if column in ['Subjects completed (in Strata)','Completed (assumed will pass this semester)','Subjects not completed','Semesters Remaining (stream sensitive)']:
            return partial('Completed/remaining information and an explicit pending-pass assumption are available across planning/details views; the same count, assumed-completed list and stream-sensitive semester estimate are not separate Next Semester columns. '+places['next'])
        if column=='Electives not completed':return partial('Next Semester shows elective places and compatible recommended subjects; it does not expose the same complete elective-option list in its table. '+places['next'])
        return yes(places['next']+'; remaining requirement lists, current enrolments, failed count, major variants and compatible pathways are available. Remaining lists and prerequisite-ready recommendations are distinct.')
    if table=='SummerStudents':
        if column=='Selected':return no('Summer planner has group filters but no per-student forced inclusion comparable to the workbook Yes override.')
        if column=='Major override':return no('No per-student Summer major override. Plan / major overrides belong to BIT371 candidates and are not shared with Summer planner.')
        if column=='Median grade - past year':return no('The displayed past-year Summer average is numeric mean. Favourable overload assessment can calculate letter median/mode, but their numeric/letter values are not shown as this column.')
        if column in ['NS completed','BA completed','SD completed']:return yes('Counts are available in BIT371 candidates / student major details, rather than Summer planner. '+places['capstone'])
        if column.startswith('BIT') and column[3:].isdigit():return partial('Remaining/eligible subject lists and demand popups expose subject information, but there is no matching student-by-subject matrix. '+places['summer'])
        if column in ['Tie / planning notes','Major tie','Major override','Automatic major','Major status','Assumed major']:
            return partial('The site distinguishes unsure/assumed majors and can compare feasible pathways, but does not reproduce all workbook tie/override/automatic-major fields. '+places['summer'])
        if column in ['Semesters Remaining (stream sensitive)','Core needed','Majors needed','Electives needed']:
            return partial('Remaining requirements and full completion pathways are available, but the workbook count/ceil-by-four summaries are not all separate Summer columns. '+places['summer'])
        if column=='Fails History':return partial('Summer displays failed-attempt count; full results are in student details, without the same Summer fail-history cell. '+places['details'])
        return yes(places['summer']+'; subject requirements/eligible choices, current enrolments, capstone need and remaining count are displayed or opened from subject popups; email contacts are elsewhere.')
    if table=='TimetableChangeInputs':return yes(places['change']+'; subject/day/time proposal rows.')
    if table=='TimetableChangeStudents':
        if column in ['Suspension flag','Mobile']:return yes('Available in Full student details / Chaser, not a validator column. '+places['details'])
        if column.startswith('Replacement option') or column in ['Suggested timetable / options to explore','Enrolments beyond five','Eligible subjects count']:
            return partial('The validator provides compatible options/counts, suggested timetable solutions and full current-enrolment lists, not the same five replacement fields/overflow column. '+places['timetable'])
        return yes(places['timetable']+'; impacted/current subjects, eligible core/major/electives, options and review/problem status; contact details elsewhere.')
    if table=='TimetableClashStudents':
        if column in ["Reduced load sem's","Major/_x000a_Elective sem's"]:
            return no('The validator does not expose this workbook reduced-load-history / major-elective semester-breakdown column.')
        if column in ['Core available count','Major available count','Subjects completed','Major undecided']:
            return partial('Subject lists, completed count/history and major certainty are available; some counts/flags must be read from those fields rather than a matching dedicated column. '+places['timetable'])
        if column=='Failed subject list':return partial('Full study history supplies failed attempts; there is no dedicated failed-code list in the validator table. '+places['details'])
        if column=='Failed subject count':return yes('Available in the other planning tools and full history, rather than a validator column. '+places['next'])
        if column in ['Semesters Remaining (stream sensitive)','Minimum semesters to Complete']:
            return partial('The site shows load-only minimum semesters and bounded prerequisite/timetable completion estimates. These are differently defined measures and need not equal the workbook formulas. '+places['timetable'])
        if column=='Suspension flag':return yes('Full student details > Status. '+places['details'])
        return yes(places['timetable']+'; eligibility/clash lists, major locked/possible, completion forecasts, prerequisite-chain lengths and review/verification status.')
    return partial('No exact field mapping established.')

green=[s for s in plan['sheets'] if s['color'].get('rgb') in ['FF00B050','FF92D050'] or s['name'] in ['BIT371','graduates']]
rows=[]
for s in green:
    for t in s['tables']:
        for c in t['columns']:
            status,note=compare(s['name'],t['name'],c);rows.append({'sheet':s['name'],'table':t['name'],'column':c,'status':status,'site':note})
(ROOT/'planning-comparison.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
def clean(value):return str(value).replace('|',' / ').replace('\n',' ')
lines=['# Workbook reference and site coverage audit','',
'## Result','',
'The site is **not a complete replacement** for the green sheets in BIT Planning. It covers the main capstone, graduate, next-semester, Summer and timetable analysis, with the gaps below. This is an information/feature audit against the local site code, not a row-by-row numerical reconciliation of the two calculation engines.','',
'## Heading key and scope','',
'- Bright green (`#00FF00`): the site directly imports/accesses values in that column. This includes conditional source-detail/fallback reads and the complete email-exclusion scan; importing only the sheet name is not sufficient.',
'- Bright green italic: the site reads it and a formula in another sheet also references its values.',
'- Blue (`#66B2FF`): only working sheets reference the values in cross-sheet formulas.',
'- Purple (`#D9A0FF`): at least one non-working sheet references the values; purple takes priority over blue.',
'- Unchanged: no direct site read or cross-sheet formula reference was found. This does **not** mean safe to delete: same-sheet formulas, query outputs, manual use, macros and other/external workbooks are outside this classification.',
'',
'Only Excel Table heading cells on the 15 blue/cyan tabs were considered (195 columns). Green, black, grey and uncoloured tabs were excluded. CIV, CIVProvided and CIVStrata are currently uncoloured and were left alone. A working sheet means a tab whose name contains “working”, including StudentsWebWorkings and the grey helper tabs. No table data, formulas, table definitions, queries or other native workbook parts were edited. Header fills and existing font families/sizes/bold remain as supplied; the blue/purple shades are light enough for the dark table headers.','',
'Cross-sheet references include table columns/ranges, direct A1 ranges, defined names and named functions. A reference to an entire data table (including a whole-table error check) includes every data column. References solely to headers/totals and same-sheet formulas do not count. Local defined-name scopes are respected. No INDIRECT formulas were found in this workbook.','',
'The site reads the CRT **review area outside the CreditTransfers table**, rather than its raw query columns. Those review headings are not Table headings and were not recoloured. All CreditTransfers table columns are purple because Stats!EL7 checks the entire query table for errors; its Working Student ID / Working SharePointUrl also feed Triage and StudentsWebWorkings.','',
'### Counts','',
'| Classification | Headers |','|---|---:|']
counts=collections.Counter(c['classification'] for c in audit['columns'])
for k,v in counts.items():lines.append(f'| {k} | {v} |')
lines+=['',f"Of the {counts['site']} green headings, {sum(c['italic'] for c in audit['columns'])} are italic.",'',
'## BIT Planning gaps that matter','',
'1. **Independent Summer timetable testing:** the workbook’s Summer Timetable offering day/time grid, clash-free loads and specific 1/2/5/6/7-subject issue flags are not supplied by the site Summer planner. The site tests subject choices and complete pathways; its regular-semester validator is a different view.',
'2. **Manual Summer overrides and common-subject summaries:** forced per-student Selected values, per-student Summer Major override, and the two common-to-all / ignore-blanks subject summaries are missing. The BIT371 Plan / major control does not replace Summer overrides.',
'3. **Timetable-change workflow:** the site cannot edit proposed rooms/teachers in its timetable proposal rows, and has no saved Contacted / Agreed / Enrolment updated / Status / Notes resolution log. The credit-review log is separate.',
'4. **Next-semester demand detail:** the site supplies counts for its proposed/problem subject lists, but not the same complete, separate core/major/elective demand tables and combined potential-student counts.',
'5. **Specific statistics and graduate fields:** the site lacks some reduced-load and major/elective semester breakdowns, a displayed Summer past-year median, ordinal graduate award ranks and the graduate table’s provisional-versus-confirmed completion counts. Entry cohort is based on recorded intake dates in the site; the workbook first-study field is inferred from result dates.',
'',
'Both systems use a 24-subject model (14 core, 6 major, 4 electives), but cohort, pending-pass, major-inference and completion rules are not identical. Site planning assumptions are explicit and previews/overrides are generally temporary; workbook manual overrides and recorded resolution logs are not imported. The site’s full pathway forecasts may be stronger in some areas without making the workbook information redundant.','',
'## Green-sheet overview','',
'| Green sheet | Site location | Coverage |','|---|---|---|',
f"| BIT371 | BIT371 likelies | Most capstone fields; Plan / major is temporary; candidate/major presentation differs. |",
'| graduates | Graduate Results; Full student details | Scores, top-three/ties, majors/history/dates; rank/provisional counts and first-study semantics differ. |',
'| Next semester - Students | Next Semester; Full student details | Main remaining-requirement/pathway information; no individual Selected override and some list/count fields differ. |',
'| Next semester - Subjects | Next Semester > Show all | Partial subject/count lists; not the full category demand model. |',
'| Summer Timetable | Summer planner / regular Timetable validator | No equivalent independent Summer day/time clash analysis. |',
'| Summer planning - Students | Summer planner | Main remaining/eligible/pathway fields; manual Summer overrides, median display, dense matrix and common-subject summaries differ/missing. |',
'| Summer planning - Subjects | Summer planner > In demand subjects | Separate category need/ready counts available; no identical combined total-potential table. |',
'| Timetable Changes | Timetable validator | Proposal impacts/options; no proposed room/teacher editing or saved resolution log. |',
'| Timetable clashes | Timetable validator | Most eligibility/clash/forecast data; several historical/breakdown measures differ or are absent. |','',
'BIT371 uses theme accent3 (green); graduates uses theme accent6 (dark green). Both were included along with the seven explicit green RGB tabs. The planning workbook itself was not modified.','',
'## Detailed planning field comparison','',
'Available means the business information is displayed/computed somewhere in the site, not necessarily with the same label or on the same page. Partial / different means an alternative presentation, calculation or cohort; Missing means no equivalent field/workflow was found. Internal-only rows are worksheet implementation details.','']
for s in green:
    lines+=['### '+s['name'],'','| Workbook table / field | Coverage | Site evidence / distinction |','|---|---|---|']
    for row in rows:
        if row['sheet']==s['name']:lines.append('| '+clean(row['table']+' / '+row['column'])+' | '+row['status']+' | '+clean(row['site'])+' |')
    lines.append('')
lines+=['## Blue-table column reference register','',
'Examples identify consuming sheet/cell locations. Named-range/function references are resolved to the source columns; this register records direct cross-sheet dependencies, not every downstream sheet after an intermediate working cell.','']
for sheet in dict.fromkeys(c['sheet'] for c in audit['columns']):
    lines+=['### '+sheet,'','| Table heading | Header cell | Marking | Other-sheet formula consumers / examples | Direct site evidence |','|---|---|---|---|---|']
    for c in audit['columns']:
        if c['sheet']!=sheet:continue
        marking=('Green italic' if c['italic'] else 'Green') if c['site'] else {'working only':'Blue','other sheet':'Purple'}.get(c['classification'],'Unchanged')
        consumers='; '.join(k+'!'+', '.join(v['examples']) for k,v in c['consumers'].items()) or 'None found'
        lines.append('| '+' | '.join(clean(v) for v in [c['table']+' / '+c['column'],c['address'],marking,consumers,'; '.join(c['siteEvidence']) or 'None'])+' |')
    lines.append('')
lines+=['## Source locations','',f"- Tracking workbook: {json.loads((ROOT/'tracking-inventory.json').read_text())['source']}",f"- Planning workbook: {plan['source']}",'- Site: script.js, workbook-parser-worker.js and triage-parser-worker.js. Parser whitelists were distinguished from actual value reads.',
'- Unmodified input snapshots are retained in this audit output folder.']
(ROOT/'Workbook audit and planning coverage.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Wrote detailed reference register and comparison of',len(green),'green sheets,',len(rows),'table fields.')
