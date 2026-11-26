#include <Excel.au3>
Global $ExcelComError = False
Global $testApp = ObjCreate("Excel.Application")
$testApp.Visible = False
$testApp.DisplayAlerts = False
Global $targetBook = $testApp.Workbooks.Add(), $sourceBook = $testApp.Workbooks.Add()
Global $targetSheet = $targetBook.Worksheets(1), $sourceSheet = $sourceBook.Worksheets(1)
$targetSheet.Name = "StrataEnrolments"
Global $headers[25] = ["Student ID", "Family Name", "Given Name", "Status (E599)", "Allow Enrol?", "CN", "Module/UoC ID", "Status", "Final Mark", "Result Code", "Cmp", "Institute Email Address", "Primary Email", "Secondary Email", "FSrc", "Suspension Flag", "Suspension Names", "Credit Points Enrolled", "Credit Points Earned", "Phone Number", "USI", "Visa Type", "Birth Date", "Academic Year", "Course ID"]
Global $targetHeaders[1][25]
For $i = 0 To 24
 $targetHeaders[0][$i] = $headers[$i]
Next
_Excel_RangeWrite($targetBook,$targetSheet,$targetHeaders,"A5",True,True)
Global $target = $targetSheet.ListObjects.Add(1,$targetSheet.Range("A5:Y10"),Default,1)
$target.Name = "SharePoint_Paste"
Global $oldHeaders[16] = ["Student ID", "Family Name", "Given Name", "Module/UoC ID", "CN", "Status", "Academic Year", "Final Mark", "Result Code", "Campus", "Institute Email Address", "Email Address", "FSrc", "Course ID", "Suspension Flag", "Credit Points Enrolled"]
RunCase($oldHeaders)
Global $reversed[25]
For $i = 0 To 24
 $reversed[$i] = $headers[24-$i]
Next
RunCase($reversed)
$sourceSheet.Range("A17:BL17").ClearContents()
If HasStrataExportHeaders($sourceSheet) Then Fail("Missing-header guard")
$targetBook.Close(False)
$sourceBook.Close(False)
$testApp.Quit()
ConsoleWrite("PASS: old 16-field and reordered 25-field imports, aliases, row orientation, blank new fields, stale-row clearing, missing-header guard" & @CRLF)
Exit
Func RunCase($head)
 If $sourceSheet.ListObjects.Count Then $sourceSheet.ListObjects(1).Delete()
 $sourceSheet.Cells.Clear()
 Local $n = UBound($head), $matrix[3][$n]
 For $c = 0 To $n-1
  $matrix[0][$c] = $head[$c]
  $matrix[1][$c] = ExampleValue($head[$c], 1)
  $matrix[2][$c] = ExampleValue($head[$c], 2)
 Next
 _Excel_RangeWrite($sourceBook,$sourceSheet,$matrix,"A17",True,True)
 Local $t = $sourceSheet.ListObjects.Add(1,$sourceSheet.Range($sourceSheet.Cells(17,1),$sourceSheet.Cells(19,$n)),Default,1)
 If Not HasStrataExportHeaders($sourceSheet) Then Fail("Export header recognition")
 $target.DataBodyRange.Value2 = "stale"
 ImportStrataEnrolmentRows($targetBook,$targetSheet,$t)
 For $c = 1 To 25
  Local $found = False
  For $h In $head
   If CanonicalStrataHeader($h) = CanonicalStrataHeader($headers[$c-1]) Then $found = True
  Next
  For $row = 1 To 2
   Local $want = ""
   If $found Then $want = ExampleValue($headers[$c-1],$row)
   If String($target.DataBodyRange.Cells($row,$c).Value2) <> String($want) Then Fail("Mapping " & $headers[$c-1] & ": " & $target.DataBodyRange.Cells($row,$c).Value2 & " expected " & $want)
  Next
  If $target.DataBodyRange.Cells(3,$c).Value2 <> "" Then Fail("Stale trailing rows")
 Next
EndFunc
Func ExampleValue($header,$row)
 Switch CanonicalStrataHeader($header)
  Case "student id"
   Return 1500000+$row
  Case "cn"
   Return "SS"
  Case "module/uoc id"
   Return "BIT" & (107+$row)
  Case "academic year"
   Return 2026
  Case "credit points enrolled"
   Return 12*$row
  Case "cmp"
   Return "PRESTON"
  Case "primary email"
   Return "student" & $row & "@example.invalid"
  Case Else
   Return CanonicalStrataHeader($header) & "-" & $row
 EndSwitch
EndFunc
Func Fail($message)
 ConsoleWrite("FAIL: " & $message & @CRLF)
 If IsObj($testApp) Then $testApp.Quit()
 Exit 1
EndFunc

Func CanonicalStrataHeader($text)
    Local $name = StringLower(StringStripWS(StringRegExpReplace(String($text), "\s+", " "), 3))
    If $name = "campus" Then Return "cmp"
    If $name = "email address" Then Return "primary email"
    Return $name
EndFunc
Func HasStrataExportHeaders($sheet)
    Local $found = ObjCreate("Scripting.Dictionary")
    For $column = 1 To 64
        Local $name = CanonicalStrataHeader($sheet.Cells(17, $column).Value2)
        If $name <> "" Then $found.Item($name) = True
    Next
    Return $found.Exists("student id") And $found.Exists("module/uoc id") And $found.Exists("cn") And $found.Exists("academic year") And $found.Exists("credit points enrolled")
EndFunc
Func ImportStrataEnrolmentRows($workbook, $enrolments, $exportTable)
    Local $target = $enrolments.ListObjects("SharePoint_Paste")
    If $ExcelComError Or Not IsObj($target) Then Fail("The StrataEnrolments paste table SharePoint_Paste was not found.")
    Local $sourceSheet = $exportTable.Parent
    Local $sourceBook = $sourceSheet.Parent
    Local $data = _Excel_RangeRead($sourceBook, $sourceSheet, $exportTable.DataBodyRange, 4, True)
    If @error Or Not IsArray($data) Then Fail("Could not read the exported enrolment rows.")
    Local $rows = UBound($data, 1), $columns = $target.ListColumns.Count
    If $rows < 1 Or $rows > $target.DataBodyRange.Rows.Count Then Fail("The export does not fit the StrataEnrolments paste table. No existing data was cleared.")
    Local $lookup = ObjCreate("Scripting.Dictionary")
    For $column = 1 To $exportTable.ListColumns.Count
        $lookup.Item(CanonicalStrataHeader($exportTable.ListColumns($column).Name)) = $column - 1
    Next
    Local $required[5] = ["student id", "module/uoc id", "cn", "academic year", "credit points enrolled"]
    For $name In $required
        If Not $lookup.Exists($name) Then Fail("Required export field is missing: " & $name & ". No existing data was cleared.")
    Next
    ; Map both old 16-field and new 25-field exports by name, never by position.
    Local $mapped[$rows][$columns]
    For $column = 0 To $columns - 1
        Local $name = CanonicalStrataHeader($target.ListColumns($column + 1).Name)
        For $row = 0 To $rows - 1
            $mapped[$row][$column] = ""
            If $lookup.Exists($name) Then $mapped[$row][$column] = $data[$row][$lookup.Item($name)]
        Next
    Next
    Local $oldCalculation = $workbook.Application.Calculation
    $workbook.Application.Calculation = -4135 ; Calculate once after the complete import.
    $target.DataBodyRange.ClearContents() ; Clear stale rows left by a shorter daily export.
    If $ExcelComError Then
        $workbook.Application.Calculation = $oldCalculation
        Fail("Could not clear the previous enrolment paste.")
    EndIf
    _Excel_RangeWrite($workbook, $enrolments, $mapped, "A6", True, True)
    Local $writeError = @error
    $workbook.Application.Calculation = $oldCalculation
    If $writeError Or $ExcelComError Then Fail("Could not write the mapped enrolment export into StrataEnrolments!A6.")
EndFunc