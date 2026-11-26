#Region ;**** Directives created by AutoIt3Wrapper_GUI ****
#AutoIt3Wrapper_Icon=enrollogo.ico
#EndRegion ;**** Directives created by AutoIt3Wrapper_GUI ****
; StrataClassEnrolments_SendToExcel.au3
; AutoIt v3. Esc stops this script. Does not save/overwrite an Excel file.
#include <Excel.au3>
; Run the watcher separately: a modal Excel warning can block the COM Copy call.
If $CmdLine[0] > 0 Then
    If $CmdLine[1] = "--clipboard-guard" Then
        DismissCopyWarnings()
        Exit
    EndIf
EndIf
Opt("WinTitleMatchMode", 2)
Opt("SendKeyDelay", 100)
Opt("MouseCoordMode", 2) ; Client coordinates
HotKeySet("{ESC}", "StopScript")
Global $ExcelComError = False
Global $ExcelErrorHandler = ObjEvent("AutoIt.Error", "ExcelError")

Global Const $Config = @ScriptDir & "\config.ini"
Global Const $MainTitle = IniRead($Config, "Strata_Settings", "Strata_Main_Title", "Strata MP Production Horizon - Melbourne Polytechnic")
Global Const $Launcher = @ScriptDir & "\CiscoAndStrata - load n unlock.exe"
Global Const $ReportTitle = "Class Enrolment Listing Reports"
Global $ExportMode = "header" ; Alternatives: "keyboard", "coordinates"
Global $LaunchIfMissing = True ; Set False to require Strata already open.

Local $main = FindStrataMainWindow()
If $main = 0 Then
    If Not $LaunchIfMissing Then Fail("Open Strata before running this script.")
    RunStrataLauncher()
    $main = FindStrataMainWindow()
    If $main = 0 Then Fail("The launcher finished, but Strata's main window was not found.")
EndIf

If IsStrataLocked($main) Then
    RunStrataLauncher()
    $main = FindStrataMainWindow()
    If $main = 0 Or IsStrataLocked($main) Then Fail("Strata is still locked after the launcher finished.")
EndIf
Local $report = WinGetHandle($ReportTitle)
If $report = 0 Then
ActivateWindow($main)
; Do not assume Action has an Alt+A mnemonic. Start with menus closed, then
; select Action explicitly: first menu (File), next menu (Action), open it.
HotKeySet("{ESC}") ; Our own Escape must not trigger StopScript.
Send("{ESC 2}")
HotKeySet("{ESC}", "StopScript")
Send("{F10}{HOME}{RIGHT}{DOWN}")
Sleep(300)
Send("{HOME}{RIGHT}") ; Action > Strata.
Sleep(200)
Send("{HOME}{DOWN 9}{RIGHT}") ; Strata > Reports (10th item).
Sleep(200)
Send("{HOME}{DOWN}{RIGHT}") ; Reports > Enrolment Reports (2nd item).
Sleep(200)
Send("{HOME}{ENTER}") ; Class Enrolment Reports.
$report = WinWait($ReportTitle, "", 20)
If $report = 0 Then Fail("Class Enrolment Listing Reports did not open.")
EndIf
ActivateWindow($report)
Sleep(500)

; Reuse an existing Results view; only search when Search fields are visible.
If ControlCommand($report, "", "WindowsForms10.EDIT.app.0.3ce0bb8_r6_ad13", "IsVisible", "") Then
SetField($report, "WindowsForms10.EDIT.app.0.3ce0bb8_r6_ad13", "BIT105")
SetField($report, "WindowsForms10.EDIT.app.0.3ce0bb8_r6_ad14", "BIT372")
SetField($report, "WindowsForms10.EDIT.app.0.3ce0bb8_r6_ad16", "SS")
SetField($report, "WindowsForms10.EDIT.app.0.3ce0bb8_r6_ad17", "SS")
Local $find = "WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad123"
If Not ControlFocus($report, "", $find) Then Fail("Could not focus Find.")
If Not ControlClick($report, "", $find) Then Fail("Could not click Find.")

; Assumes Find switches to Result with the focus described for this report.
WaitForEnrolmentResults($report)
EndIf
If Not WinActive($report) Then Fail("Report lost focus. Export stopped.")
; Snapshot BEFORE export so an existing workbook can never be mistaken for it.
Local $existingBooks = "|"
Local $excel = ObjGet("", "Excel.Application")
If IsObj($excel) Then
    For $book In $excel.Workbooks
        $existingBooks &= $book.FullName & "|"
    Next
EndIf
For $exportAttempt = 1 To 2
ActivateWindow($report)
Switch $ExportMode
    Case "header"
        RightClickEnrolmentHeader($report)
        Sleep(300)
        Send("{DOWN}{ENTER}") ; First item: Send list to Excel.
    Case "keyboard"
        Send("{TAB}+{F10}")
        Sleep(400)
        Send("l{ENTER}")
    Case "coordinates"
        WinSetState($report, "", @SW_RESTORE)
        Local $pos = WinGetPos($report)
        If @error Then Fail("Could not read report position.")
        WinMove($report, "", $pos[0], $pos[1], 631, 791)
        Sleep(300)
        MouseClick("right", 200, 470)
        Sleep(400)
        Send("{DOWN}{ENTER}") ; First context-menu item: Send list to Excel.
    Case Else
        Fail("Unknown ExportMode: " & $ExportMode)
EndSwitch
If PrepareNewExcelWorkbook($existingBooks) Then ExitLoop
Local $exportError = WinGetHandle("Error sending to Excel")
If $exportError <> 0 Then
    ActivateWindow($exportError)
    Send("{ENTER}")
    Sleep(300)
EndIf
If $exportAttempt = 2 Then Fail("Strata's Excel export failed again after clearing Excel dialogs and retrying.")
ClearExcelDialogs()
Next
Exit

Func RunStrataLauncher()
    If Not FileExists($Launcher) Then Fail("Launcher not found: " & $Launcher)
    Local $pid = Run('"' & $Launcher & '"', @ScriptDir)
    If @error Or $pid = 0 Then Fail("Could not start the Strata launcher.")
    ; Let the existing launcher finish VPN/login/unlock before sending keys.
    Local $started = TimerInit()
    While ProcessExists($pid)
        If TimerDiff($started) > 240000 Then Fail("Timed out waiting for the Strata launcher to finish.")
        Sleep(250)
    WEnd
EndFunc

Func ClearExcelDialogs()
    ; Excel's workbook windows include separate windows in the same Excel process.
    ; Use window APIs because a modal dialog can reject Excel COM calls.
    Local $windows = WinList("[CLASS:XLMAIN]")
    HotKeySet("{ESC}") ; Do not trigger this script's emergency-stop handler.
    For $i = 1 To $windows[0][0]
        Local $hExcel = $windows[$i][1]
        If Not BitAND(WinGetState($hExcel), 2) Then ContinueLoop
        WinActivate($hExcel)
        Sleep(300)
        ; An owned dialog may be active instead of its workbook; verify Excel PID.
        If WinGetProcess("[ACTIVE]") = WinGetProcess($hExcel) Then
            Send("{ESC}")
            Sleep(200)
            Send("{ESC}")
        EndIf
    Next
    HotKeySet("{ESC}", "StopScript")
    Sleep(500)
EndFunc

Func WaitForEnrolmentResults($hWnd)
    Local $started = TimerInit()
    Local $classes = StringSplit(StringStripCR(WinGetClassList($hWnd)), @LF, 1)
    While TimerDiff($started) < 20000
        For $i = 1 To $classes[0]
            If $classes[$i] = "" Then ContinueLoop
            Local $instance = 1
            For $j = 1 To $i - 1
                If $classes[$j] = $classes[$i] Then $instance += 1
            Next
            Local $control = "[CLASS:" & $classes[$i] & "; INSTANCE:" & $instance & "]"
            If Not ControlCommand($hWnd, "", $control, "IsVisible", "") Then ContinueLoop
            If StringStripWS(ControlGetText($hWnd, "", $control), 3) = "Selected Class Enrolments" Then Return
        Next
        Sleep(100)
        $classes = StringSplit(StringStripCR(WinGetClassList($hWnd)), @LF, 1)
    WEnd
    Fail("Timed out waiting for the Selected Class Enrolments panel.")
EndFunc

Func PrepareNewExcelWorkbook($existingBooks)
    Local $start = TimerInit(), $app, $sheet, $newBook = 0
    While TimerDiff($start) < 180000
        If WinExists("Error sending to Excel") Then Return False
        $ExcelComError = False
        $app = ObjGet("", "Excel.Application")
        If IsObj($app) Then
            For $candidate In $app.Workbooks
                If StringInStr($existingBooks, "|" & $candidate.FullName & "|") Then ContinueLoop
                If $candidate.Worksheets.Count < 1 Then ContinueLoop
                $sheet = $candidate.Worksheets(1)
                Local $title = $sheet.Range("A1").Value2
                Local $header = $sheet.Range("P17").Value2
                If $ExcelComError Then ContinueLoop
                If StringLeft(StringStripWS(String($title), 3), StringLen("Student Class Enrolments")) <> "Student Class Enrolments" Then ContinueLoop
                If StringStripWS(String($header), 3) <> "Credit Points Enrolled" Then ContinueLoop
                $newBook = $candidate
                ExitLoop
            Next
        EndIf
        If IsObj($newBook) Then ExitLoop
        Sleep(500)
    WEnd
    If Not IsObj($newBook) Then Fail("Timed out waiting for a NEW Excel workbook with Student Class Enrolments in A1 and Credit Points Enrolled in P17. Existing workbooks were ignored.")

    $ExcelComError = False
    $app.Visible = True
    $newBook.Activate()
    $sheet.Activate()
    $sheet.Range("A17").Select()
    ; Equivalent to Ctrl+T with My table has headers checked (xlYes = 1).
    ; Restrict CurrentRegion to row 17 onward to exclude report titles.
    Local $region = $sheet.Range("A17").CurrentRegion
    Local $lastRow = $region.Row + $region.Rows.Count - 1
    Local $lastCol = $region.Column + $region.Columns.Count - 1
    If $ExcelComError Or $lastRow < 18 Or $lastCol < 16 Then Fail("The exported report has no complete data region below row 17.")
    Local $source = $sheet.Range($sheet.Cells(17, 1), $sheet.Cells($lastRow, $lastCol))
    Local $table = $sheet.ListObjects.Add(1, $source, Default, 1)
    If $ExcelComError Or Not IsObj($table) Then Fail("Excel could not create the table. Check whether a table already overlaps the exported data.")
    Local $body = $table.DataBodyRange
    If Not IsObj($body) Then Fail("The new table has no data rows to select.")
    $sheet.Range("A18").Select()
    $body.Select() ; Select body only, leaving the header row out.
    If $ExcelComError Then Fail("The table was created, but Excel could not select its data rows.")
    CopyWithWarningGuard($body) ; Equivalent to Ctrl+C; keep copy mode active.
    If $ExcelComError Then Fail("Excel could not copy the table data to the clipboard.")
    ; Use the known destination names only; never paste into an unrelated workbook.
    Local $targetBook = 0
    LogProgress("Looking for the destination workbook")
    Local $openBooks = _Excel_BookList()
    If Not IsArray($openBooks) Then Fail("Could not enumerate open Excel workbooks.")
    For $bookIndex = 0 To UBound($openBooks) - 1
        Local $destination = $openBooks[$bookIndex][0]
        Local $name = StringRegExpReplace($destination.Name, "(?i)\.(xlsx|xlsm|xlsb|xls)$", "")
        LogProgress("Found workbook: " & $name)
        If $name = "Enrolment Tracking and Data" Or $name = "Enrolment Data and Tracking" Or $name = "Enrolment Data" Then
            LogProgress("Activating destination: " & $name)
            $destination.Activate()
            $app = $destination.Application
            LogProgress("Destination activated")
            $targetBook = $destination
            ExitLoop
        EndIf
    Next
    If Not IsObj($targetBook) Then
        $targetBook = FindEnrolmentWorkbookByWindow()
        If IsObj($targetBook) Then
            $app = $targetBook.Application
            $targetBook.Activate()
            LogProgress("Attached to destination through its Excel window")
        EndIf
    EndIf
    Local $excelWindow = $app.ActiveWindow
    If IsObj($excelWindow) Then WinActivate(HWnd($excelWindow.Hwnd))
    If Not IsObj($targetBook) Then
        MsgBox(64, "Enrolment workbook not open", "The Enrolment workbook is not open. This script will now exit.")
        Exit
    EndIf
    If IsObj($targetBook) Then UpdateEnrolmentsAndDraftEmail($app, $targetBook)
    Return True
EndFunc

Func FindEnrolmentWorkbookByWindow()
    Local $windows = WinList("[CLASS:XLMAIN]")
    Local $iid = DllStructCreate("byte[16]")
    ; IID_IDispatch, used with Excel's native object model (OBJID_NATIVEOM).
    DllCall("ole32.dll", "long", "CLSIDFromString", "wstr", "{00020400-0000-0000-C000-000000000046}", "struct*", $iid)
    For $i = 1 To $windows[0][0]
        Local $title = $windows[$i][0]
        If Not StringRegExp($title, "(?i)^(Enrolment Data and Tracking|Enrolment Tracking and Data|Enrolment Data)\.(xlsx|xlsm|xlsb|xls)(?:\s|$)") Then ContinueLoop
        LogProgress("Attaching to Excel window: " & $title)
        ; This Excel instance can reject COM while editing or showing a dialog.
        WinActivate($windows[$i][1])
        Sleep(200)
        HotKeySet("{ESC}")
        If WinGetProcess("[ACTIVE]") = WinGetProcess($windows[$i][1]) Then
            Send("{ESC}")
            Sleep(100)
            Send("{ESC}")
        EndIf
        HotKeySet("{ESC}", "StopScript")
        Sleep(300)
        Local $grid = ControlGetHandle($windows[$i][1], "", "[CLASS:EXCEL7; INSTANCE:1]")
        If $grid = 0 Then ContinueLoop
        Local $result = DllCall("oleacc.dll", "long", "AccessibleObjectFromWindow", "hwnd", $grid, "dword", 0xFFFFFFF0, "struct*", $iid, "idispatch*", 0)
        If @error Then ContinueLoop
        If $result[0] <> 0 Then ContinueLoop
        Local $native = $result[4]
        If Not IsObj($native) Then ContinueLoop
        Local $nativeApp = 0
        For $retry = 1 To 10
            $ExcelComError = False
            $nativeApp = $native.Application
            If IsObj($nativeApp) And Not $ExcelComError Then ExitLoop
            Sleep(250)
        Next
        If Not IsObj($nativeApp) Then
            LogProgress("Destination Excel is still rejecting automation")
            ContinueLoop
        EndIf
        $ExcelComError = False
        For $candidate In $nativeApp.Workbooks
            Local $name = StringRegExpReplace($candidate.Name, "(?i)\.(xlsx|xlsm|xlsb|xls)$", "")
            If $name = "Enrolment Data and Tracking" Or $name = "Enrolment Tracking and Data" Or $name = "Enrolment Data" Then Return $candidate
        Next
    Next
    Return 0
EndFunc

Func UpdateEnrolmentsAndDraftEmail($app, $workbook)
    LogProgress("Preparing destination worksheets")
    $ExcelComError = False
    Local $enrolments = $workbook.Worksheets("StrataEnrolments")
    Local $stats = $workbook.Worksheets("Stats")
    If $ExcelComError Or Not IsObj($enrolments) Or Not IsObj($stats) Then Fail("The destination needs StrataEnrolments and Stats worksheets.")
    $enrolments.Activate()
    $enrolments.Range("A6").Select()
    LogProgress("Pasting enrolments into A6")
    $enrolments.Paste($enrolments.Range("A6"))
    If $ExcelComError Then Fail("Could not paste the exported enrolments into StrataEnrolments!A6.")

    LogProgress("Starting Refresh All")
    $workbook.RefreshAll()
    $app.CalculateUntilAsyncQueriesDone()
    If $ExcelComError Then Fail("Refresh All failed. No email was created.")
    ; RefreshAll can silently retain old Power Query results. Verify by refreshing
    ; OLEDB connections and worksheet query tables synchronously as well.
    Local $verified = 0
    For $connection In $workbook.Connections
        If $connection.Type <> 1 Then ContinueLoop ; xlConnectionTypeOLEDB
        $ExcelComError = False
        Local $oledb = $connection.OLEDBConnection
        Local $background = $oledb.BackgroundQuery
        If $background Then $oledb.BackgroundQuery = False
        $connection.Refresh()
        Local $failed = $ExcelComError
        If $background Then $oledb.BackgroundQuery = $background
        If $failed Or $ExcelComError Then Fail("Refresh failed for connection " & $connection.Name & ". No email was created.")
        $verified += 1
    Next
    For $ws In $workbook.Worksheets
        For $query In $ws.QueryTables
            $ExcelComError = False
            Local $success = $query.Refresh(False)
            If $ExcelComError Or Not $success Then Fail("Refresh failed or was cancelled for " & $ws.Name & ": " & $query.Name & ". No email was created.")
            $verified += 1
        Next
    Next
    If $verified = 0 Then Fail("No supported query connections were found to verify. No email was created.")
    $ExcelComError = False
    $app.CalculateUntilAsyncQueriesDone()
    $app.Calculate()
    If $ExcelComError Then Fail("Excel could not finish updating the stats. No email was created.")
    Local $started = TimerInit()
    While $app.CalculationState <> 0
        If TimerDiff($started) > 120000 Then Fail("Timed out waiting for stats calculation. No email was created.")
        Sleep(200)
    WEnd
    LogProgress("Scanning Student Forms for subject references")
    Local $scanner = IniRead($Config, "Strata_Settings", "Student_Forms_Scanner", "C:\_me\workspaces\site\tools\student-forms-enrolments.py")
    If Not FileExists($scanner) Then Fail("Student Forms scanner not found: " & $scanner)
    Local $scanReport = @TempDir & "\Strata-StudentForms-review.json"
    Local $scanExit = RunWait('python "' & $scanner & '" "' & $workbook.FullName & '" --apply --live --report "' & $scanReport & '"', @ScriptDir, @SW_HIDE)
    If @error Or $scanExit <> 0 Then Fail("Student Forms scan/update failed. No email was created. Review " & $scanReport)
    Local $statsRange = $stats.Range("B5:H55")
    For $cell In $statsRange.Cells
        If $app.WorksheetFunction.IsError($cell) Then Fail("Stats!B5:H55 contains an Excel error. No email was created.")
    Next
    ; Ignore trailing rows whose displayed values are all blank, including formulas returning "".
    Local $statsLastRow = 55, $rowHasData
    While $statsLastRow >= 5
        $rowHasData = False
        For $column = 2 To 8
            If StringStripWS(String($stats.Cells($statsLastRow, $column).Value2), 3) <> "" Then
                $rowHasData = True
                ExitLoop
            EndIf
        Next
        If $rowHasData Then ExitLoop
        $statsLastRow -= 1
    WEnd
    If $ExcelComError Then Fail("Could not inspect Stats!B5:H55. No email was created.")
    If $statsLastRow < 5 Then Fail("Stats!B5:H55 is empty. No email was created.")
    $statsRange = $stats.Range("B5:H" & $statsLastRow)
    $stats.Activate()
    $statsRange.Select()
    CopyWithWarningGuard($statsRange)
    If $ExcelComError Then Fail("Could not copy Stats!B5:H" & $statsLastRow & ". No email was created.")

    ; Classic Outlook COM: create and display a draft, never send it.
    Local $outlook = ObjGet("", "Outlook.Application")
    $ExcelComError = False
    If Not IsObj($outlook) Then $outlook = ObjCreate("Outlook.Application")
    If $ExcelComError Or Not IsObj($outlook) Then Fail("Could not open classic Outlook. Stats remain on the clipboard.")
    Local $mail = $outlook.CreateItem(0)
    $mail.To = "SaziaParvin@melbournepolytechnic.edu.au"
    Local $subject = "Enrolment Stats " & @MDAY & "/" & @MON & "/" & @YEAR & " " & @HOUR & ":" & @MIN
    $mail.Subject = $subject
    $mail.BodyFormat = 2 ; HTML; supports the Word editor and formatted table.
    $mail.Display()
    LogProgress("Waiting for Outlook draft editor")
    Local $editor = 0, $inspector = 0, $editorWait = TimerInit()
    Do
        $ExcelComError = False
        $inspector = $mail.GetInspector
        If IsObj($inspector) Then
            If $inspector.IsWordMail() Then $editor = $inspector.WordEditor
        EndIf
        If IsObj($editor) And Not $ExcelComError Then ExitLoop
        Sleep(200)
    Until TimerDiff($editorWait) >= 5000
    If $ExcelComError Or Not IsObj($editor) Then
        LogProgress("Outlook COM editor unavailable; using the open draft window")
        PasteStatsIntoOutlookWindow($subject)
        Return
    EndIf
    LogProgress("Outlook editor ready; inserting greeting and stats")
    $ExcelComError = False
    Local $insert = $editor.Range(0, 0)
    $insert.InsertBefore("Hi Sazia.  Enrolment stats..." & @CR)
    $insert.Collapse(0) ; End of inserted greeting, before any existing signature.
    $insert.Paste()
    If $ExcelComError Then Fail("Could not paste the stats into the Outlook draft.")
    ; Keep at most two blank paragraphs in a row within the pasted content.
    ; Paragraphs inside an Excel table are left alone.
    Local $blankParagraphs = 0
    For $paragraphIndex = $insert.Paragraphs.Count To 1 Step -1
        Local $paragraph = $insert.Paragraphs($paragraphIndex)
        If $paragraph.Range.Information(12) Then ; wdWithInTable
            $blankParagraphs = 0
            ContinueLoop
        EndIf
        If StringStripWS(StringReplace($paragraph.Range.Text, @CR, ""), 3) = "" Then
            $blankParagraphs += 1
            If $blankParagraphs > 2 Then $paragraph.Range.Delete()
        Else
            $blankParagraphs = 0
        EndIf
    Next
    $mail.Save()
    If $ExcelComError Then Fail("Could not finish the Outlook draft. Please review the open email.")
EndFunc

Func PasteStatsIntoOutlookWindow($subject)
    Local $windows = WinList("[CLASS:rctrl_renwnd32]")
    For $i = 1 To $windows[0][0]
        If Not StringInStr($windows[$i][0], $subject) Then ContinueLoop
        Local $draft = $windows[$i][1]
        ActivateWindow($draft)
        Local $body = ControlGetHandle($draft, "", "[CLASS:_WwG; INSTANCE:1]")
        If $body = 0 Or Not ControlFocus($draft, "", $body) Then ContinueLoop
        Send("^{HOME}")
        Send("Hi Sazia.  Enrolment stats...{ENTER}")
        Send("^v")
        Sleep(500)
        Send("^s") ; Save the draft; do not send it.
        LogProgress("Pasted stats into Outlook draft window")
        Return
    Next
    Fail("Could not focus the open Outlook draft body. Stats remain on the clipboard.")
EndFunc

Func ExcelError($error)
    $ExcelComError = True
EndFunc

Func CopyWithWarningGuard($range)
    LogProgress("Preparing clipboard copy")
    $range.Select()
    Local $copyWindow = HWnd($range.Application.ActiveWindow.Hwnd)
    ActivateWindow($copyWindow)
    Local $command = '"' & @ScriptFullPath & '" --clipboard-guard'
    If Not @Compiled Then $command = '"' & @AutoItExe & '" ' & $command
    Local $watcher = Run($command, @ScriptDir, @SW_HIDE)
    If @error Or $watcher = 0 Then Fail("Could not start the Excel clipboard-warning watcher.")
    ; Do not use a synchronous COM Copy call: Excel may hold it during dialogs.
    LogProgress("Sending Ctrl+C")
    Send("^c")
    ; Wait until warning handling has finished before switching workbooks.
    ProcessWaitClose($watcher, 15)
    If ProcessExists($watcher) Then Fail("Excel clipboard warning handling did not finish.")
    LogProgress("Clipboard watcher finished; continuing")
EndFunc

Func LogProgress($message)
    Local $line = @YEAR & "-" & @MON & "-" & @MDAY & " " & @HOUR & ":" & @MIN & ":" & @SEC & " [" & @AutoItPID & "] " & $message
    FileWriteLine(@ScriptDir & "\StrataClassEnrolments_SendToExcel.log", $line)
    ConsoleWrite($line & @CRLF)
EndFunc

Func DismissCopyWarnings()
    LogProgress("Clipboard watcher started")
    Opt("WinTitleMatchMode", 3)
    Local $selector = "[TITLE:Microsoft Excel; CLASS:NUIDialog]"
    For $i = 1 To 5
        Local $timeoutMs = 100
        If $i = 1 Then $timeoutMs = 2500
        Local $started = TimerInit(), $dialog = 0
        Do
            $dialog = WinGetHandle($selector)
            If $dialog <> 0 Then ExitLoop
            Sleep(10)
        Until TimerDiff($started) >= $timeoutMs
        If $dialog = 0 Then ExitLoop
        ; NUIDialog often exposes no text; reject other warnings when readable.
        Local $text = StringStripWS(WinGetText($dialog), 3)
        If $text <> "" And Not StringInStr($text, "The picture is too large and will be truncated") Then ExitLoop
        WinActivate($dialog)
        If Not WinWaitActive($dialog, "", 1) Then ExitLoop
        Send("{ENTER}") ; OK on the supplied clipboard-picture warning.
        LogProgress("Dismissed clipboard warning " & $i)
        Sleep(30)
    Next
    LogProgress("Clipboard watcher exiting")
EndFunc

Func RightClickEnrolmentHeader($hWnd)
    Local $classes = StringSplit(StringStripCR(WinGetClassList($hWnd)), @LF, 1)
    Local $controls[$classes[0] + 1]
    Local $group = 0
    For $i = 1 To $classes[0]
        If $classes[$i] = "" Then ContinueLoop
        Local $instance = 1
        For $j = 1 To $i - 1
            If $classes[$j] = $classes[$i] Then $instance += 1
        Next
        $controls[$i] = "[CLASS:" & $classes[$i] & "; INSTANCE:" & $instance & "]"
        If Not ControlCommand($hWnd, "", $controls[$i], "IsVisible", "") Then ContinueLoop
        If StringStripWS(ControlGetText($hWnd, "", $controls[$i]), 3) = "Selected Class Enrolments" Then
            $group = ControlGetPos($hWnd, "", $controls[$i])
        EndIf
    Next
    If Not IsArray($group) Then Fail("Could not locate the Selected Class Enrolments panel.")

    ; Find the large visible child grid inside that panel, independent of window size.
    Local $grid = "", $smallestArea = 1.0e20
    For $i = 1 To $classes[0]
        If $controls[$i] = "" Then ContinueLoop
        If Not ControlCommand($hWnd, "", $controls[$i], "IsVisible", "") Then ContinueLoop
        Local $p = ControlGetPos($hWnd, "", $controls[$i])
        If Not IsArray($p) Then ContinueLoop
        If $p[0] < $group[0] Or $p[1] <= $group[1] Then ContinueLoop
        If $p[0] + $p[2] > $group[0] + $group[2] Or $p[1] + $p[3] > $group[1] + $group[3] Then ContinueLoop
        If $p[2] < $group[2] * 0.75 Or $p[3] < $group[3] * 0.5 Then ContinueLoop
        If $p[2] * $p[3] < $smallestArea Then
            $smallestArea = $p[2] * $p[3]
            $grid = $controls[$i]
        EndIf
    Next
    If $grid = "" Then Fail("Could not identify the enrolment grid inside Selected Class Enrolments.")
    Local $gridPos = ControlGetPos($hWnd, "", $grid)
    If Not IsArray($gridPos) Then Fail("Could not read enrolment grid position.")
    ActivateWindow($hWnd)
    MouseClick("right", $gridPos[0] + 100, $gridPos[1] + 24)
EndFunc

Func FindStrataMainWindow()
    ; Same configured-title / Windows Forms fallback as the existing launcher.
    Local $hWnd = WinGetHandle($MainTitle)
    If Not @error And $hWnd <> 0 Then Return $hWnd
    Local $windows = WinList("[REGEXPTITLE:.*Strata MP Production Horizon.*]")
    For $i = 1 To $windows[0][0]
        If $windows[$i][0] = "" Then ContinueLoop
        If StringInStr(WinGetClassList($windows[$i][1]), "WindowsForms10.Window.8.app.0.3ce0bb8") Then Return $windows[$i][1]
    Next
    Return 0
EndFunc

Func IsStrataLocked($hWnd)
    If ControlCommand($hWnd, "", "[NAME:_loginButton]", "IsVisible", "") Then Return True
    If ControlCommand($hWnd, "", "[NAME:_unlockButton]", "IsVisible", "") Then Return True
    ; WinGetText includes hidden login labels in an unlocked Strata window.
    ; Only visible static labels can establish that the session is locked.
    Local $text = "", $label, $labelText
    For $i = 1 To 100
        $label = "[CLASS:WindowsForms10.STATIC.app.0.3ce0bb8_r6_ad1; INSTANCE:" & $i & "]"
        If Not ControlGetHandle($hWnd, "", $label) Then ExitLoop
        If Not ControlCommand($hWnd, "", $label, "IsVisible", "") Then ContinueLoop
        $labelText = ControlGetText($hWnd, "", $label)
        $text &= $labelText & @CRLF
    Next
    Return StringInStr($text, IniRead($Config, "Strata_Settings", "Strata_Lock_Text_1", "Session locked by")) Or _
        StringInStr($text, IniRead($Config, "Strata_Settings", "Strata_Lock_Text_2", "Login to access Strata"))
EndFunc

Func ActivateWindow($hWnd)
    WinActivate($hWnd)
    If Not WinWaitActive($hWnd, "", 10) Then Fail("Could not activate the required Strata window.")
EndFunc

Func SetField($hWnd, $control, $value)
    If Not ControlSetText($hWnd, "", $control, $value) Then Fail("Could not set field: " & $control)
EndFunc

Func Fail($message)
    MsgBox(16, "StrataClassEnrolments_SendToExcel", $message)
    Exit 1
EndFunc

Func StopScript()
    Exit
EndFunc
