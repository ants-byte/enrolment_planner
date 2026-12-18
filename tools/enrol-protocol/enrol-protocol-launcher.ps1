param(
  [Parameter(Mandatory = $true, Position = 0)]
  [string]$Uri
)

$ErrorActionPreference = 'Stop'
$CtClipboardDelayMilliseconds = 650

function Get-ParsedUri {
  param([string]$RawUri)
  if ([string]::IsNullOrWhiteSpace($RawUri)) { return $null }
  try {
    return [System.Uri]$RawUri
  } catch {
    return $null
  }
}

function Get-QueryValue {
  param(
    [string]$Query,
    [string]$Name
  )
  if ([string]::IsNullOrWhiteSpace($Query)) { return '' }
  $parts = $Query.TrimStart('?').Split('&')
  foreach ($pair in $parts) {
    if ([string]::IsNullOrWhiteSpace($pair)) { continue }
    $kv = $pair.Split('=', 2)
    if ($kv.Length -lt 2) { continue }
    if ($kv[0].Trim().ToLowerInvariant() -eq $Name.ToLowerInvariant()) {
      try {
        return [System.Uri]::UnescapeDataString($kv[1])
      } catch {
        return $kv[1]
      }
    }
  }
  return ''
}

function Normalize-WindowsTargetPath {
  param([string]$Value)
  $target = [string]$Value
  if ([string]::IsNullOrWhiteSpace($target)) { return '' }
  $target = $target.Trim()
  if ($target -match '^/[A-Za-z]:\\') {
    $target = $target.Substring(1)
  }
  if ($target -match '^[A-Za-z]:/') {
    $target = $target -replace '/', '\'
  }
  if ($target.StartsWith('//')) {
    $target = $target -replace '/', '\'
  }
  if ($target -match '^\\[^\\]') {
    $target = "\$target"
  }
  if ($target -notmatch '^[A-Za-z]:\\' -and -not $target.StartsWith('\\')) {
    return ''
  }
  return $target
}

function Resolve-QueryPath {
  param(
    [System.Uri]$ParsedUri,
    [string]$Name
  )
  if ($null -eq $ParsedUri) { return '' }
  $raw = Get-QueryValue -Query $ParsedUri.Query -Name $Name
  if (-not $raw) { return '' }
  return Normalize-WindowsTargetPath -Value $raw
}

function Resolve-TargetPath {
  param([System.Uri]$ParsedUri)
  if ($null -eq $ParsedUri) { return '' }

  $path = Resolve-QueryPath -ParsedUri $ParsedUri -Name 'path'
  if ($path) { return $path }

  try {
    $fallback = [System.Uri]::UnescapeDataString($ParsedUri.AbsolutePath.TrimStart('/'))
  } catch {
    $fallback = $ParsedUri.AbsolutePath.TrimStart('/')
  }
  if (-not $fallback) { return '' }

  return Normalize-WindowsTargetPath -Value $fallback
}

function Resolve-WildcardTargetPath {
  param([string]$PathValue)
  $path = [string]$PathValue
  if ([string]::IsNullOrWhiteSpace($path)) { return '' }
  if ($path -notmatch '[*?]') { return $path }

  $lastSlash = [Math]::Max($path.LastIndexOf('\'), $path.LastIndexOf('/'))
  if ($lastSlash -lt 0) { return $path }

  $parent = $path.Substring(0, $lastSlash)
  $leafPattern = $path.Substring($lastSlash + 1)
  if ([string]::IsNullOrWhiteSpace($parent) -or [string]::IsNullOrWhiteSpace($leafPattern)) {
    return $path
  }

  # Expected input: "<studentId>*"
  if (-not $leafPattern.EndsWith('*')) { return $path }
  $prefix = $leafPattern.TrimEnd('*')
  if ([string]::IsNullOrWhiteSpace($prefix)) { return $path }
  if (-not (Test-Path -LiteralPath $parent -PathType Container)) { return $path }

  $match = Get-ChildItem -LiteralPath $parent -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like "$prefix*" } |
    Sort-Object Name |
    Select-Object -First 1

  if ($null -ne $match -and $match.FullName) {
    return [string]$match.FullName
  }

  # No student subfolder match; open the teacher temp folder.
  return $parent
}

function Ensure-ParentDirectory {
  param([string]$PathValue)
  if ([string]::IsNullOrWhiteSpace($PathValue)) { return }
  $parent = Split-Path -Path $PathValue -Parent
  if ($parent -and -not (Test-Path -LiteralPath $parent -PathType Container)) {
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
  }
}

function Get-UniquePath {
  param([string]$PathValue)
  $raw = [string]$PathValue
  if ([string]::IsNullOrWhiteSpace($raw)) { return '' }
  if (-not (Test-Path -LiteralPath $raw)) { return $raw }

  $parent = Split-Path -Path $raw -Parent
  if (-not $parent) { return $raw }
  $leaf = Split-Path -Path $raw -Leaf
  $baseName = [System.IO.Path]::GetFileNameWithoutExtension($leaf)
  $extension = [System.IO.Path]::GetExtension($leaf)
  if ([string]::IsNullOrWhiteSpace($baseName)) {
    $baseName = $leaf
    $extension = ''
  }

  for ($i = 2; $i -le 9999; $i++) {
    $candidateLeaf = if ($extension) { "$baseName ($i)$extension" } else { "$baseName ($i)" }
    $candidate = Join-Path $parent $candidateLeaf
    if (-not (Test-Path -LiteralPath $candidate)) {
      return $candidate
    }
  }

  return $raw
}

function PathsEqual {
  param(
    [string]$A,
    [string]$B
  )
  $left = [string]$A
  $right = [string]$B
  if ([string]::IsNullOrWhiteSpace($left) -or [string]::IsNullOrWhiteSpace($right)) {
    return $false
  }
  $left = $left.Trim().TrimEnd('\')
  $right = $right.Trim().TrimEnd('\')
  return [string]::Equals($left, $right, [System.StringComparison]::OrdinalIgnoreCase)
}

function Set-WordTableCellText {
  param(
    [Parameter(Mandatory = $true)]$Table,
    [Parameter(Mandatory = $true)][int]$Row,
    [Parameter(Mandatory = $true)][int]$Column,
    [string]$Value
  )
  try {
    $cell = $Table.Cell($Row, $Column)
    if ($null -eq $cell) { return }
    $text = [string]$Value
    $text = $text -replace "(\r\n|\r|\n)", ' '
    $range = $cell.Range
    if ($null -eq $range) { return }
    if ($range.End -gt $range.Start) {
      $range.End = $range.End - 1
    }
    $range.Text = $text
  } catch {
    # Ignore missing/misaligned table cells.
  }
}

function Invoke-CreditFormWordAutofill {
  param(
    [string]$FilePath,
    [hashtable]$Values,
    [switch]$NewForm
  )
  if ([string]::IsNullOrWhiteSpace($FilePath)) { return $false }
  if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) { return $false }
  $ext = [System.IO.Path]::GetExtension($FilePath)
  if (-not [string]::Equals($ext, '.docx', [System.StringComparison]::OrdinalIgnoreCase)) { return $false }
  if ($null -eq $Values) { return $false }

  $candidateValues = @(
    [string]$Values.StudentId,
    [string]$Values.Dob,
    [string]$Values.International,
    [string]$Values.FamilyName,
    [string]$Values.GivenName,
    [string]$Values.Email,
    [string]$Values.Mobile
  )
  $hasAnyValue = $false
  foreach ($candidate in $candidateValues) {
    if (-not [string]::IsNullOrWhiteSpace($candidate)) {
      $hasAnyValue = $true
      break
    }
  }
  if (-not $hasAnyValue) { return $false }

  $word = $null
  $doc = $null
  $table = $null
  try {
    $word = New-Object -ComObject Word.Application
    if ($null -eq $word) { return $false }
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $doc = $word.Documents.Open($FilePath)
    if ($null -eq $doc) { return $false }
    if ($doc.Tables.Count -lt 1) { return $false }
    $table = $doc.Tables.Item(1)

    # Top page-1 table mapping in Credit (HE) Form template.
    Set-WordTableCellText -Table $table -Row 2 -Column 2 -Value $Values.StudentId
    Set-WordTableCellText -Table $table -Row 2 -Column 6 -Value $Values.Dob
    Set-WordTableCellText -Table $table -Row 2 -Column 8 -Value $Values.International
    Set-WordTableCellText -Table $table -Row 3 -Column 2 -Value $Values.FamilyName
    Set-WordTableCellText -Table $table -Row 3 -Column 4 -Value $Values.GivenName
    Set-WordTableCellText -Table $table -Row 5 -Column 4 -Value $Values.Email
    Set-WordTableCellText -Table $table -Row 5 -Column 2 -Value $Values.Mobile

    if ($NewForm) { Set-CtNewFormSections -Document $doc -Values $Values -DatesOnly }
    $doc.Save()
    return $true
  } catch {
    return $false
  } finally {
    if ($null -ne $doc) {
      try { $doc.Close() } catch {}
    }
    if ($null -ne $word) {
      try { $word.Quit() } catch {}
    }
    foreach ($comObject in @($table, $doc, $word)) {
      if ($null -eq $comObject) { continue }
      try {
        if ([System.Runtime.InteropServices.Marshal]::IsComObject($comObject)) {
          [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($comObject)
        }
      } catch {
        # Ignore COM release errors.
      }
    }
    [System.GC]::Collect()
    [System.GC]::WaitForPendingFinalizers()
  }
}

function Show-CtDialog {
  param(
    [string]$Title,
    [string]$Message,
    [string[]]$Buttons
  )
  Add-Type -AssemblyName System.Windows.Forms | Out-Null
  Add-Type -AssemblyName System.Drawing | Out-Null
  $form = New-Object System.Windows.Forms.Form
  $form.Text = $Title
  $form.StartPosition = 'CenterScreen'
  $form.Width = 620
  $form.Height = 320
  $form.TopMost = $true
  $label = New-Object System.Windows.Forms.Label
  $label.AutoSize = $false
  $label.Left = 16
  $label.Top = 16
  $label.Width = 570
  $label.Height = 210
  $label.Text = $Message
  $label.Font = New-Object System.Drawing.Font('Segoe UI', 10)
  $form.Controls.Add($label)
  $buttonTop = 235
  $buttonLeft = [Math]::Max(16, 590 - (($Buttons.Count) * 110))
  foreach ($buttonText in $Buttons) {
    $btn = New-Object System.Windows.Forms.Button
    $btn.Text = $buttonText
    $btn.Width = 100
    $btn.Height = 32
    $btn.Left = $buttonLeft
    $btn.Top = $buttonTop
    $btn.Tag = $buttonText
    $btn.Add_Click({
      $form.Tag = $this.Tag
      $form.Close()
    })
    $form.Controls.Add($btn)
    $buttonLeft += 110
  }
  [void]$form.ShowDialog()
  return [string]$form.Tag
}

function Show-CtInfo {
  param([string]$Message, [string]$Title = 'Credit Transfer')
  Add-Type -AssemblyName System.Windows.Forms | Out-Null
  [System.Windows.Forms.MessageBox]::Show($Message, $Title, 'OK', 'Information') | Out-Null
}

function Open-CtPath {
  param([string]$PathValue)
  if ([string]::IsNullOrWhiteSpace($PathValue)) { return }
  if (Test-Path -LiteralPath $PathValue -PathType Container) {
    Start-Process -FilePath 'explorer.exe' -ArgumentList "`"$PathValue`"" | Out-Null
  } elseif (Test-Path -LiteralPath $PathValue -PathType Leaf) {
    Start-Process -FilePath $PathValue | Out-Null
  }
}

function Get-CtWordRows {
  param($Table)
  $rows = @{}
  # Range.Cells works even when Word disables Rows.Item for vertical merges.
  foreach ($cell in $Table.Range.Cells) {
    $index = [int]$cell.RowIndex
    if (-not $rows.ContainsKey($index)) { $rows[$index] = [Collections.Generic.List[object]]::new() }
    $rows[$index].Add($cell)
  }
  foreach ($index in ($rows.Keys | Sort-Object)) {
    $cells = $rows[$index].ToArray()
    [pscustomobject]@{Number=$index;Cells=$cells;Text=(($cells | ForEach-Object { $_.Range.Text }) -join ' ' -replace '[\r\a]',' ' -replace '\s+',' ').Trim()}
  }
}

function Set-CtWordCellValue {
  param($Cell, [string]$Value)
  $range = $Cell.Range.Duplicate
  if ($range.End -gt $range.Start) { $range.End-- }
  $range.Text = $Value -replace '(\r\n|\r|\n)',' '
}

function Get-CtSectionDGroups {
  param($Document)
  $groups = [Collections.Generic.List[object]]::new()
  foreach ($table in $Document.Tables) {
    $inside = $false
    $group = $null
    foreach ($row in @(Get-CtWordRows -Table $table)) {
      $text = $row.Text
      if ($text -match '^Section\s+D\b') { $inside=$true; continue }
      if ($inside -and $text -match '^Section\s+[E-J]\b') { break }
      if (-not $inside) { continue }
      $cells = $row.Cells
      $first = ($cells[0].Range.Text -replace '[\r\a]',' ').Trim()
      if ($first -match '^Institution\s*:') {
        $group = [pscustomobject]@{Table=$table;Header=$cells;Slots=[Collections.Generic.List[object]]::new();Subjects=[Collections.Generic.List[object]]::new()}
        $groups.Add($group)
        continue
      }
      if (-not $group -or $cells.Count -lt 5 -or $first -match '^(Subject\s*Name|SCHOOL\s*USE|SL\s*/|Assessor)') { continue }
      $group.Slots.Add($row)
      $values = @(for ($column=1; $column -le 5; $column++) { ($cells[$column-1].Range.Text -replace '[\r\a]',' ').Trim() })
      if ($values[3] -match '\b(?:BIT|USE)\s*\d{3}\b') { $group.Subjects.Add($values) }
    }
  }
  return $groups.ToArray()
}

function Copy-CtStrategySectionD {
  param($WordApplication, $Target, [string]$StrategyPath)
  $source = $null
  $opened = $false
  try {
    foreach ($candidate in $WordApplication.Documents) { if (PathsEqual $candidate.FullName $StrategyPath) { $source=$candidate; break } }
    if (-not $source) { $source=$WordApplication.Documents.Open($StrategyPath,$false,$true,$false); $opened=$true }
    $from = @(Get-CtSectionDGroups -Document $source)
    $to = @(Get-CtSectionDGroups -Document $Target)
    if (-not $from.Count -or -not $to.Count) { throw 'Could not identify Section D in the Enrolment Strategy and Credit form.' }
    for ($index=0; $index -lt $from.Count; $index++) {
      if ($from[$index].Subjects.Count -and ($index -ge $to.Count -or $from[$index].Subjects.Count -gt $to[$index].Slots.Count)) { throw 'Section D has more subjects than the Credit form can hold. Review the documents before continuing.' }
    }
    for ($index=0; $index -lt [Math]::Min($from.Count,$to.Count); $index++) {
      foreach ($column in @(2,4)) {
        $value = ($from[$index].Header[$column-1].Range.Text -replace '[\r\a]',' ').Trim()
        Set-CtWordCellValue -Cell $to[$index].Header[$column-1] -Value $value
      }
      for ($subject=0; $subject -lt $from[$index].Subjects.Count; $subject++) {
        for ($column=1; $column -le 5; $column++) {
          Set-CtWordCellValue -Cell $to[$index].Slots[$subject].Cells[$column-1] -Value $from[$index].Subjects[$subject][$column-1]
        }
      }
    }
  } finally { if ($opened -and $source) { $source.Close(0) } }
}

function Set-CtNewFormSections {
  param($Document, [hashtable]$Values, [switch]$DatesOnly, [switch]$OnlyMissingDates)
  $today = [string]$Values.Today
  if (-not $today) { $today = [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTime]::UtcNow,'AUS Eastern Standard Time').ToString('dd/MM/yyyy') }
  foreach ($table in $Document.Tables) {
    $section = ''
    foreach ($row in @(Get-CtWordRows -Table $table)) {
      $text = $row.Text
      if ($text -match '^Section\s+([A-J])\b') { $section=$Matches[1]; continue }
      if (-not $DatesOnly -and $section -eq 'G' -and $text -match 'End\s*Date') {
        $graduation = if ($Values.International -eq 'N') { 'Not applicable - domestic student' } elseif ($Values.Graduation) { [string]$Values.Graduation } else { 'Graduation estimate requires review.' }
        Set-CtWordCellValue -Cell $row.Cells[1] -Value $graduation
      }
      if ($section -eq 'I' -and $text -match '^(RECEIVED BY SCHOOL|RECOMMENDED\.)') {
        $existingDate = ($row.Cells[-1].Range.Text -replace '[\r\a]','').Trim()
        if ($OnlyMissingDates -and $existingDate -match '^\d{1,2}/\d{1,2}/\d{2,4}$') { continue }
        Set-CtWordCellValue -Cell $row.Cells[-1] -Value $today
      }
    }
  }
}

function Open-CtCreditDocument {
  param([string]$FilePath, $WordApplication = $null, [hashtable]$Values = $null, [string]$StrategyPath = '', [switch]$NewForm)
  if ([IO.Path]::GetExtension($FilePath) -notmatch '^\.docx?$') {
    Open-CtPath -PathValue $FilePath
    return
  }
  if (-not $WordApplication) {
    try { $WordApplication = [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application') }
    catch { $WordApplication = New-Object -ComObject Word.Application }
  }
  $WordApplication.Visible = $true
  $document = $null
  foreach ($openDocument in $WordApplication.Documents) {
    if (PathsEqual $openDocument.FullName $FilePath) { $document = $openDocument; break }
  }
  if (-not $document) { $document = $WordApplication.Documents.Open($FilePath,$false,$false,$false) }
  if (-not $document) { throw "Could not open the credit form in Word: $FilePath" }
  if ($Values) {
    if ($document.Tables.Count -lt 1) {
      # A previously opened document can still be loading; reopen the actual file explicitly.
      $document = $WordApplication.Documents.Open($FilePath,$false,$false,$false)
    }
    if ($document.Tables.Count -lt 1) { throw "Cannot find the personal-details table in $FilePath. No form fields were changed." }
    $table = $document.Tables.Item(1)
    $fields = @(
      @{Key='StudentId';Row=2;Column=2}, @{Key='Gender';Row=2;Column=4},
      @{Key='Dob';Row=2;Column=6}, @{Key='International';Row=2;Column=8},
      @{Key='FamilyName';Row=3;Column=2}, @{Key='GivenName';Row=3;Column=4},
      @{Key='Address';Row=4;Column=2}, @{Key='Mobile';Row=5;Column=2}, @{Key='Email';Row=5;Column=4}
    )
    $personalRows = @{}
    foreach ($personalRow in @(Get-CtWordRows -Table $table)) { $personalRows[$personalRow.Number]=$personalRow }
    foreach ($field in $fields) {
      $value = [string]$Values[$field.Key]
      if ([string]::IsNullOrWhiteSpace($value)) { continue }
      $cell = $personalRows[$field.Row].Cells[$field.Column-1]
      if (-not [string]::IsNullOrWhiteSpace(($cell.Range.Text -replace '[\r\a]',''))) { continue }
      Set-CtWordCellValue -Cell $cell -Value $value
    }
    if ($StrategyPath) { Copy-CtStrategySectionD -WordApplication $WordApplication -Target $document -StrategyPath $StrategyPath }
    Set-CtNewFormSections -Document $document -Values $Values -DatesOnly:(-not $NewForm) -OnlyMissingDates:(-not $NewForm)
    $document.Save()
  }
  $document.Activate()
  $WordApplication.Activate()
}

function Get-CtFolderClipboardValues {
  param(
    [string]$FolderPath,
    [string]$FallbackStudentId
  )
  $folderName = if ($FolderPath) { Split-Path -Path $FolderPath -Leaf } else { '' }
  if ([string]::IsNullOrWhiteSpace($folderName)) { return @() }

  $studentId = ''
  $nameRemainder = ''
  if ($folderName -match '^\s*([sS]?\d{6,7})(?:[\s_-]+)?(.*)$') {
    $studentId = ([string]$Matches[1]).Trim()
    $nameRemainder = ([string]$Matches[2]).Trim()
  } else {
    $studentId = ([string]$FallbackStudentId).Trim()
    $nameRemainder = $folderName.Trim()
  }
  $nameRemainder = ($nameRemainder -replace '(?i)\s*[-–]?\s*\bC(?:R)?T\s*$', '').Trim(' ', '-', '_')

  $givenOrRemainder = ''
  $family = ''
  if ($nameRemainder -match ',') {
    $parts = $nameRemainder.Split(',', 2)
    $family = ([string]$parts[0]).Trim().ToUpperInvariant()
    $givenOrRemainder = ([string]$parts[1]).Trim()
  } elseif ($nameRemainder -match '^([A-Z][A-Z''-]*(?:\s+[A-Z][A-Z''-]*)*)(?:\s+(.+))?$') {
    $family = ([string]$Matches[1]).Trim().ToUpperInvariant()
    $givenOrRemainder = ([string]$Matches[2]).Trim()
  } else {
    $givenOrRemainder = $nameRemainder
  }

  $namePart = (@($family, $givenOrRemainder) | Where-Object { $_ }) -join ', '
  $fullLabel = (@($studentId, $namePart) | Where-Object { $_ }) -join ' '
  return @($givenOrRemainder, $family, $studentId, $fullLabel) |
    Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) }
}

function Copy-CtFolderClipboardDetails {
  param(
    [string]$FolderPath,
    [string]$FallbackStudentId
  )
  $values = @(Get-CtFolderClipboardValues -FolderPath $FolderPath -FallbackStudentId $FallbackStudentId)
  if ($script:CtStudentClipboardLabel) { $values += $script:CtStudentClipboardLabel }
  foreach ($value in $values) {
    try {
      Set-Clipboard -Value ([string]$value)
      Start-Sleep -Milliseconds $CtClipboardDelayMilliseconds
    } catch {
      return
    }
  }
}

function Get-CtRelativeRootName {
  param(
    [string]$FullPath,
    [string]$RootPath
  )
  $full = ([string]$FullPath).TrimEnd('\')
  $root = ([string]$RootPath).TrimEnd('\')
  if (-not $full.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)) { return '' }
  $relative = $full.Substring($root.Length).TrimStart('\')
  if (-not $relative) { return '' }
  return ($relative.Split('\') | Select-Object -First 1)
}

function Get-CtMatches {
  param(
    [string]$RootPath,
    [string]$StudentId,
    [string]$Area,
    [string]$TempRootPath,
    [string]$TeacherTempPath
  )
  $folders = @()
  if ($StudentId -notmatch '^\d{6,7}$') { return $folders }
  if ([string]::IsNullOrWhiteSpace($RootPath) -or -not (Test-Path -LiteralPath $RootPath -PathType Container)) {
    return $folders
  }
  $queue = New-Object System.Collections.Generic.Queue[object]
  $queue.Enqueue([pscustomobject]@{ Path = $RootPath; Depth = 0 })
  while ($queue.Count -gt 0) {
    $item = $queue.Dequeue()
    if ($item.Depth -ge 2) { continue }
    $children = Get-ChildItem -LiteralPath $item.Path -Directory -ErrorAction Stop
    foreach ($child in $children) {
      $depth = [int]$item.Depth + 1
      $name = [string]$child.Name
      $idMatch = [regex]::Match($name,'(?i)(?<!\d)s?(\d{6,7})(?!\d)')
      $isMatch = $idMatch.Success -and $idMatch.Groups[1].Value.PadLeft(7,'0') -eq $StudentId.PadLeft(7,'0') -and ($idMatch.Index -eq 0 -or $depth -gt 1)
      if ($isMatch) {
        $teacher = ''
        $inCurrentTeacher = $false
        if ($Area -eq 'temp') {
          $teacher = Get-CtRelativeRootName -FullPath $child.FullName -RootPath $TempRootPath
          $inCurrentTeacher = PathsEqual (Split-Path -Path $child.FullName -Parent) $TeacherTempPath
        }
        $folders += [pscustomobject]@{
          Path = [string]$child.FullName
          Name = $name
          Area = $Area
          Teacher = $teacher
          InCurrentTeacher = $inCurrentTeacher
          Parent = [string](Split-Path -Path $child.FullName -Parent)
        }
      }
      $queue.Enqueue([pscustomobject]@{ Path = [string]$child.FullName; Depth = $depth })
    }
  }
  return $folders
}

function Get-CtLocationLabel {
  param(
    [object]$Match,
    [string]$CreditRoot
  )
  if ($null -eq $Match) { return '' }
  if ($Match.Area -eq 'temp') {
    $teacher = if ($Match.Teacher) { [string]$Match.Teacher } else { 'another teacher' }
    return "Credit folder appears to be in '$teacher's Our temp and working files' folder"
  }
  $creditRootClean = ([string]$CreditRoot).TrimEnd('\')
  $parent = [string]$Match.Parent
  if ($parent -and -not (PathsEqual $parent $creditRootClean)) {
    $subFolder = Split-Path -Path $parent -Leaf
    return "Credit folder is in '$subFolder' within Credit Transfers on SharePoint"
  }
  return "Credit folder is in 'general Credit Transfer folder'"
}

function Get-CtAllMatches {
  param(
    [string]$StudentId,
    [string]$CreditRoot,
    [string]$TempRoot,
    [string]$TeacherTemp
  )
  $creditMatches = @(Get-CtMatches -RootPath $CreditRoot -StudentId $StudentId -Area 'credit' -TempRootPath $TempRoot -TeacherTempPath $TeacherTemp)
  $tempMatches = @(Get-CtMatches -RootPath $TempRoot -StudentId $StudentId -Area 'temp' -TempRootPath $TempRoot -TeacherTempPath $TeacherTemp)
  return @($creditMatches + $tempMatches)
}

function Write-CtStatus {
  param(
    [string]$StatusPath,
    [string]$StudentId,
    [string]$CreditRoot,
    [object[]]$Matches,
    [string]$ErrorMessage = ''
  )
  if ([string]::IsNullOrWhiteSpace($StatusPath)) { return }
  try {
    Ensure-ParentDirectory -PathValue $StatusPath
    $locations = @($Matches | ForEach-Object {
      [pscustomobject]@{
        path = [string]$_.Path
        label = Get-CtLocationLabel -Match $_ -CreditRoot $CreditRoot
        area = [string]$_.Area
        teacher = [string]$_.Teacher
        inCurrentTeacher = [bool]$_.InCurrentTeacher
        files = @(Get-ChildItem -LiteralPath $_.Path -File -ErrorAction Stop | Sort-Object Name | ForEach-Object { $_.Name })
        creditDocument = Get-CtCreditDoc -FolderPath $_.Path -StudentId $StudentId
        strategyDocument = Get-CtStrategyDoc -FolderPath $_.Path
        uncertainty = (Get-CtVerifiedDocuments -FolderPath $_.Path).uncertainty
      }
    })
    $payload = [pscustomobject]@{
      studentId = $StudentId
      count = $locations.Count
      updatedAt = (Get-Date).ToString('o')
      locations = $locations
      error = $ErrorMessage
    }
    $payload | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $StatusPath -Encoding UTF8
  } catch {
    return
  }
}

function Write-CtStatusForStudent {
  param(
    [string]$StatusPath,
    [string]$StudentId,
    [string]$CreditRoot,
    [string]$TempRoot,
    [string]$TeacherTemp
  )
  $matches = @(Get-CtAllMatches -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp)
  Write-CtStatus -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -Matches $matches
}

function Get-CtVerifiedDocuments {
  param([string]$FolderPath)
  if ([string]::IsNullOrWhiteSpace($FolderPath) -or -not (Test-Path -LiteralPath $FolderPath -PathType Container)) { return $null }
  if (-not $script:CtDocumentChecks) { $script:CtDocumentChecks = @{} }
  $stamp = (Get-ChildItem -LiteralPath $FolderPath -File | Sort-Object Name | ForEach-Object { $_.Name + ':' + $_.Length + ':' + $_.LastWriteTimeUtc.Ticks }) -join '|'
  $key = $FolderPath + '|' + $stamp
  if ($script:CtDocumentChecks.ContainsKey($key)) { return $script:CtDocumentChecks[$key] }
  $scanner = Join-Path (Split-Path -Parent $PSScriptRoot) 'update-credit-review.py'
  $python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
  if (-not (Test-Path -LiteralPath $python)) { $python = (Get-Command python.exe -ErrorAction Stop).Source }
  $output = & $python $scanner --classify-folder $FolderPath
  if ($LASTEXITCODE -ne 0) { throw 'Credit documents could not be checked. Refresh the workbook and review the credit-document warnings.' }
  $checked = ($output -join "`n") | ConvertFrom-Json
  $script:CtDocumentChecks[$key] = $checked
  return $checked
}

function Get-CtCreditDoc {
  param([string]$FolderPath, [string]$StudentId)
  return [string](Get-CtVerifiedDocuments -FolderPath $FolderPath).creditDocument
}

function Get-CtStrategyDoc {
  param([string]$FolderPath)
  return [string](Get-CtVerifiedDocuments -FolderPath $FolderPath).strategyDocument
}

function Ensure-CtCreditDoc {
  param(
    [string]$FolderPath,
    [string]$StudentId,
    [string]$CreditFileName,
    [string]$TemplatePrimary,
    [string]$TemplateFallback
  )
  $existing = Get-CtCreditDoc -FolderPath $FolderPath -StudentId $StudentId
  if ($existing) { return $existing }
  $template = ''
  if ($TemplatePrimary -and (Test-Path -LiteralPath $TemplatePrimary -PathType Leaf)) {
    $template = $TemplatePrimary
  } elseif ($TemplateFallback -and (Test-Path -LiteralPath $TemplateFallback -PathType Leaf)) {
    $template = $TemplateFallback
  }
  if (-not $template) {
    Show-CtInfo -Message "No Credit (HE) template was found.`n`nFind Credit (HE) Form.docx and copy it into:`n$FolderPath"
    return ''
  }
  if (-not (Test-Path -LiteralPath $FolderPath -PathType Container)) {
    New-Item -ItemType Directory -Path $FolderPath -Force | Out-Null
  }
  $safeFileName = [IO.Path]::GetFileName($CreditFileName) -replace '[<>:"/\\|?*\x00-\x1F]', ''
  $stem = [IO.Path]::GetFileNameWithoutExtension($safeFileName)
  if (-not $stem.StartsWith($StudentId)) { $stem = "$StudentId - Credit (HE)" }
  if ($stem.Length -gt 45) { $stem = $stem.Substring(0,45).TrimEnd(' ','.') }
  $target = Join-Path $FolderPath ($stem + '.docx')
  if (Test-Path -LiteralPath $target) {
    $target = Get-UniquePath -PathValue $target
  }
  Copy-Item -LiteralPath $template -Destination $target -Force
  return $target
}

function Assert-CtMovePaths {
  param([string]$Source, [string]$CreditRoot, [string]$TempRoot, [string]$TeacherTemp, [string]$Destination = '')
  $resolved = [IO.Path]::GetFullPath($Source).TrimEnd('\')
  $allowed = @($CreditRoot, $TempRoot) | Where-Object {
    $resolved.StartsWith([IO.Path]::GetFullPath($_).TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)
  }
  $tempResolved = [IO.Path]::GetFullPath($TeacherTemp).TrimEnd('\')
  if (-not $allowed -or -not $tempResolved.StartsWith([IO.Path]::GetFullPath($TempRoot).TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The credit-transfer move is outside the configured credit and teacher-temp folders.'
  }
  if ($Destination -and -not [IO.Path]::GetFullPath($Destination).StartsWith($tempResolved + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'The destination is outside the configured teacher Temp folder.' }
}

function Get-CtSafeFolderName {
  param([string]$Name, [string]$StudentId, [string]$TeacherTemp, [string]$CreditRoot, [string]$Source = '')
  $baseName = ($Name -replace '(?i)\s*[-–]?\s*\bC(?:R)?T\s*$', '').Trim()
  $baseName = ($baseName -replace '[<>:"/\\|?*\x00-\x1F]', ' ').Trim(' ', '.')
  if (-not $baseName) { $baseName = $StudentId }
  $suffix = ' – CRT'
  $relativeLength = 0
  if ($Source -and (Test-Path -LiteralPath $Source -PathType Container)) {
    Get-ChildItem -LiteralPath $Source -Recurse -File -ErrorAction Stop | ForEach-Object {
      $relativeLength = [Math]::Max($relativeLength, $_.FullName.Length - $Source.TrimEnd('\').Length)
    }
  }
  # Allow the later move into a dated Student Forms folder as well as the current teacher Temp.
  $semesterRoot = Split-Path -Path (Split-Path -Path $TeacherTemp -Parent) -Parent
  $futureParent = Join-Path $semesterRoot 'Student Forms\99 12 31 Wednesday'
  $parentLength = [Math]::Max($TeacherTemp.TrimEnd('\').Length, $futureParent.Length)
  $limit = [Math]::Min(50, 259 - $parentLength - 1 - [Math]::Max(70, $relativeLength))
  if ($limit -lt ($StudentId.Length + $suffix.Length)) { throw 'A file inside this folder has too long a relative path. Shorten that file path before moving the folder.' }
  while ($baseName.Length + $suffix.Length -gt $limit -and $baseName -match ',\s*\S') {
    $baseName = ($baseName -replace '\s+[^\s,]+$', '').TrimEnd(' ', ',')
  }
  if ($baseName.Length + $suffix.Length -gt $limit) { $baseName = $StudentId }
  return $baseName + $suffix
}

function Invoke-CtFolderAction {
  param([string]$Action, [string]$Source, [string]$StudentId, [string]$CreditRoot, [string]$TempRoot,
    [string]$TeacherTemp, [string]$StatusPath, [string]$StudentFolderName, [string]$CreditFileName,
    [string]$TemplatePrimary, [string]$TemplateFallback, [string]$ClipboardJson, [hashtable]$Values = $null)
  $found = @()
  try {
    if ($StudentId -notmatch '^\d{6,7}$') { throw 'Enter a valid student ID first.' }
    if (-not $Values) { $Values = @{} }
    $Values.StudentId = $StudentId
    if ($Action -notin @('create','move','open-folder','open-file')) { throw 'Unknown credit-folder action.' }
    $found = @(Get-CtAllMatches -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp)
    if ($Action -eq 'create') {
      if ($found.Count) { throw 'A folder already exists for this student. Use Open/Move instead.' }
      $safeName = Get-CtSafeFolderName -Name $StudentFolderName -StudentId $StudentId -TeacherTemp $TeacherTemp -CreditRoot $CreditRoot
      $folder = Join-Path $TeacherTemp $safeName
      Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp -Destination $folder
    } else {
      $match = $found | Where-Object { PathsEqual $_.Path $Source } | Select-Object -First 1
      if (-not $match) { throw 'This folder was moved or is no longer in the search results. Close this dialog and search again.' }
      $folder = [string]$match.Path
      if ($StudentFolderName -match ('^' + [regex]::Escape($StudentId) + '\s*[-–]?\s*CRT$')) { $StudentFolderName = [string]$match.Name }
      if ($CreditFileName -eq "$StudentId - Credit (HE).docx") {
        $label = @(Get-CtFolderClipboardValues -FolderPath $folder -FallbackStudentId $StudentId) | Select-Object -Last 1
        if ($label) { $CreditFileName = "$label - Credit (HE).docx" }
      }
    }
    $doc = if ($Action -eq 'create') { '' } else { Get-CtCreditDoc -FolderPath $folder -StudentId $StudentId }
    if ($Action -eq 'open-folder') { Open-CtPath -PathValue $folder }
    elseif ($Action -eq 'open-file') {
      if ($doc) { Open-CtCreditDocument -FilePath $doc -Values $Values }
      else {
        $doc = Get-CtStrategyDoc -FolderPath $folder
        if (-not $doc) { throw 'No credit document or Enrolment Strategy is available to open.' }
        Open-CtCreditDocument -FilePath $doc
      }
    } else {
      # Validate the template before creating or moving anything.
      if (-not $doc -and -not (($TemplatePrimary -and (Test-Path -LiteralPath $TemplatePrimary -PathType Leaf)) -or ($TemplateFallback -and (Test-Path -LiteralPath $TemplateFallback -PathType Leaf)))) {
        throw 'The Credit (HE) template is missing from the teacher temp and Supporting Documents folders.'
      }
      if ($Action -eq 'create') {
        if (Test-Path -LiteralPath $folder) { throw 'The destination already exists. Search again before creating a folder.' }
        $null = New-Item -ItemType Directory -Path $folder -Force
      } elseif (-not (PathsEqual ([IO.Path]::GetDirectoryName($folder)) $TeacherTemp)) {
        Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
        $safeName = Get-CtSafeFolderName -Name $StudentFolderName -StudentId $StudentId -TeacherTemp $TeacherTemp -CreditRoot $CreditRoot -Source $folder
        $destination = Join-Path $TeacherTemp $safeName
        Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp -Destination $destination
        if (Test-Path -LiteralPath $destination) { throw 'A folder with this name already exists in your temp folder. No folders were merged or overwritten.' }
        $null = New-Item -ItemType Directory -Path $TeacherTemp -Force
        Move-Item -LiteralPath $folder -Destination $destination -ErrorAction Stop
        $folder = $destination
      }
      $newForm = -not (Get-CtCreditDoc -FolderPath $folder -StudentId $StudentId)
      $doc = Ensure-CtCreditDoc -FolderPath $folder -StudentId $StudentId -CreditFileName $CreditFileName -TemplatePrimary $TemplatePrimary -TemplateFallback $TemplateFallback
      if (-not $doc) { throw 'Could not prepare the credit document.' }
      Open-CtPath -PathValue $folder
      $details = if ($ClipboardJson) { @(ConvertFrom-Json $ClipboardJson) } else { @($StudentId) }
      foreach ($value in $details) {
        if ([string]::IsNullOrWhiteSpace([string]$value)) { continue }
        Set-Clipboard -Value ([string]$value)
        Start-Sleep -Milliseconds $CtClipboardDelayMilliseconds
      }
      if ($newForm) {
        $strategy = if ($Action -eq 'move' -and $match.Area -eq 'credit') { Get-CtStrategyDoc -FolderPath $folder } else { '' }
        $formValues = if ($Values) { $Values.Clone() } else { @{} }
        Open-CtCreditDocument -FilePath $doc -Values $formValues -StrategyPath $strategy -NewForm
      }
      else { Open-CtCreditDocument -FilePath $doc -Values $Values }
    }
    Write-CtStatusForStudent -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
  } catch {
    $message = $_.Exception.Message
    $found = @(Get-CtAllMatches -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp)
    Write-CtStatus -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -Matches $found -ErrorMessage $message
  }
}

function Invoke-CtTempWorkflow {
  param(
    [string]$StudentId,
    [string]$CreditRoot,
    [string]$TempRoot,
    [string]$TeacherTemp,
    [string]$TeacherName,
    [string]$StudentFolderName,
    [string]$CreditFileName,
    [string]$TemplatePrimary,
    [string]$TemplateFallback,
    [string]$StatusPath
  )
  if (-not $StudentId -or -not $CreditRoot -or -not $TempRoot -or -not $TeacherTemp) {
    Show-CtInfo -Message 'Cannot run ct -> temp because required folder paths were not supplied.'
    return
  }
  if (-not (Test-Path -LiteralPath $TeacherTemp -PathType Container)) {
    New-Item -ItemType Directory -Path $TeacherTemp -Force | Out-Null
  }

  $StudentFolderName = Get-CtSafeFolderName -Name $StudentFolderName -StudentId $StudentId -TeacherTemp $TeacherTemp -CreditRoot $CreditRoot
  $matches = @(Get-CtAllMatches -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp)
  Write-CtStatus -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -Matches $matches

  if ($matches.Count -ge 2) {
    $list = ($matches | ForEach-Object { "    $($_.Path)" }) -join "`n`n"
    $choice = Show-CtDialog -Title 'Multiple credit-transfer folders found' -Buttons @('Go', 'Cancel') -Message (
      "There should only be one source of truth for this student.`n`nCombine these folders into one, and do not name subfolders using the student ID because future searches should return only one folder.`n`nClick Go to open all matching folders, then fix this manually.`n`n$list"
    )
    if ($choice -eq 'Go') {
      $matches | ForEach-Object { Open-CtPath -PathValue $_.Path }
    }
    return
  }

  if ($matches.Count -eq 0) {
    $targetFolder = Join-Path $TeacherTemp $StudentFolderName
    $choice = Show-CtDialog -Title 'Create credit-transfer folder' -Buttons @('Create', 'Cancel') -Message (
      "No existing credit-transfer folder was found.`n`nA new student folder will be created in your temp folder, and a Credit (HE) form will be copied from the template.`n`nFolder:`n$targetFolder"
    )
    if ($choice -ne 'Create') { return }
    New-Item -ItemType Directory -Path $targetFolder -Force | Out-Null
    $doc = Ensure-CtCreditDoc -FolderPath $targetFolder -StudentId $StudentId -CreditFileName $CreditFileName -TemplatePrimary $TemplatePrimary -TemplateFallback $TemplateFallback
    Copy-CtFolderClipboardDetails -FolderPath $targetFolder -FallbackStudentId $StudentId
    Write-CtStatusForStudent -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
    Open-CtPath -PathValue $targetFolder
    if ($doc) { Open-CtPath -PathValue $doc }
    return
  }

  $match = $matches[0]
  $folder = [string]$match.Path
  $creditDoc = Get-CtCreditDoc -FolderPath $folder -StudentId $StudentId
  $docStatus = if ($creditDoc) { "A matching Credit (HE) document was found." } else { "No matching Credit (HE) document was found; one will be created from the template if you proceed." }

  if ($match.Area -eq 'temp' -and $match.InCurrentTeacher) {
    $choice = Show-CtDialog -Title 'Credit-transfer folder in your temp' -Buttons @('Open', 'Cancel') -Message (
      "The student folder is already in your temp folder.`n`n$docStatus`n`nFolder:`n$folder"
    )
    if ($choice -ne 'Open') { return }
    $doc = Ensure-CtCreditDoc -FolderPath $folder -StudentId $StudentId -CreditFileName $CreditFileName -TemplatePrimary $TemplatePrimary -TemplateFallback $TemplateFallback
    Copy-CtFolderClipboardDetails -FolderPath $folder -FallbackStudentId $StudentId
    Write-CtStatusForStudent -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
    Open-CtPath -PathValue $folder
    if ($doc) { Open-CtPath -PathValue $doc }
    return
  }

  if ($match.Area -eq 'temp') {
    $owner = if ($match.Teacher) { $match.Teacher } else { 'another teacher' }
    $choice = Show-CtDialog -Title 'Credit-transfer folder in another temp' -Buttons @('Open', 'Take Control', 'Cancel') -Message (
      "The student folder is currently in $owner's temp folder.`n`n$docStatus`n`nIf you want to edit it, shift it to your own temp folder by clicking Take Control.`n`nFolder:`n$folder"
    )
    if ($choice -eq 'Cancel' -or -not $choice) { return }
    if ($choice -eq 'Take Control') {
      Show-CtInfo -Message 'Update Triage by putting your own name in the Handled by column.'
      Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
      $safeName = Get-CtSafeFolderName -Name $StudentFolderName -StudentId $StudentId -TeacherTemp $TeacherTemp -CreditRoot $CreditRoot -Source $folder
      $destination = Join-Path $TeacherTemp $safeName
      if (Test-Path -LiteralPath $destination) { $destination = Get-UniquePath -PathValue $destination }
      Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp -Destination $destination
      Move-Item -LiteralPath $folder -Destination $destination
      $folder = $destination
    }
    $doc = Ensure-CtCreditDoc -FolderPath $folder -StudentId $StudentId -CreditFileName $CreditFileName -TemplatePrimary $TemplatePrimary -TemplateFallback $TemplateFallback
    Copy-CtFolderClipboardDetails -FolderPath $folder -FallbackStudentId $StudentId
    Write-CtStatusForStudent -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
    Open-CtPath -PathValue $folder
    if ($doc) { Open-CtPath -PathValue $doc }
    return
  }

  $subFolderText = ''
  $creditRootClean = $CreditRoot.TrimEnd('\')
  $parent = [string]$match.Parent
  if ($parent -and -not (PathsEqual $parent $creditRootClean)) {
    $subFolderText = " It is inside sub-folder: $(Split-Path -Path $parent -Leaf)."
  }
  $choice = Show-CtDialog -Title 'Credit-transfer folder found' -Buttons @('Move', 'Just Open', 'Cancel') -Message (
    "The student's folder is in the credit transfers folder.$subFolderText`n`nIf you want to work on it, shift it into your own temp folder.`n`n$docStatus`n`nFolder:`n$folder"
  )
  if ($choice -eq 'Cancel' -or -not $choice) { return }
  if ($choice -eq 'Move') {
    Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
    $safeName = Get-CtSafeFolderName -Name $StudentFolderName -StudentId $StudentId -TeacherTemp $TeacherTemp -CreditRoot $CreditRoot -Source $folder
    $destination = Join-Path $TeacherTemp $safeName
    if (Test-Path -LiteralPath $destination) { $destination = Get-UniquePath -PathValue $destination }
    Assert-CtMovePaths -Source $folder -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp -Destination $destination
    Move-Item -LiteralPath $folder -Destination $destination
    $folder = $destination
  }
  $doc = if ($choice -eq 'Just Open') { Get-CtCreditDoc -FolderPath $folder -StudentId $StudentId } else { Ensure-CtCreditDoc -FolderPath $folder -StudentId $StudentId -CreditFileName $CreditFileName -TemplatePrimary $TemplatePrimary -TemplateFallback $TemplateFallback }
  Copy-CtFolderClipboardDetails -FolderPath $folder -FallbackStudentId $StudentId
  Write-CtStatusForStudent -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp
  Open-CtPath -PathValue $folder
  if ($doc) { Open-CtPath -PathValue $doc }
}

function Invoke-CtOpenWorkflow {
  param(
    [string]$StudentId,
    [string]$CreditRoot,
    [string]$TempRoot,
    [string]$TeacherTemp,
    [string]$StatusPath
  )
  if (-not $StudentId -or -not $CreditRoot -or -not $TempRoot -or -not $TeacherTemp) {
    Show-CtInfo -Message 'Cannot open credit-transfer folder because required folder paths were not supplied.'
    return
  }

  $matches = @(Get-CtAllMatches -StudentId $StudentId -CreditRoot $CreditRoot -TempRoot $TempRoot -TeacherTemp $TeacherTemp)
  Write-CtStatus -StatusPath $StatusPath -StudentId $StudentId -CreditRoot $CreditRoot -Matches $matches

  if ($matches.Count -eq 0) {
    Show-CtInfo -Message "No credit-transfer folder was found for $StudentId."
    return
  }

  if ($matches.Count -eq 1) {
    Copy-CtFolderClipboardDetails -FolderPath ([string]$matches[0].Path) -FallbackStudentId $StudentId
  }
  $matches | ForEach-Object { Open-CtPath -PathValue $_.Path }
}

function ConvertTo-HtmlText {
  param([string]$Value)
  $text = [string]$Value
  if ([string]::IsNullOrWhiteSpace($text)) { return '' }
  return [System.Net.WebUtility]::HtmlEncode($text) -replace "(\r\n|\r|\n)", '<br>'
}

function ConvertFrom-CtClipboardHtmlBytes {
  param([byte[]]$Bytes)
  $raw = [System.Text.Encoding]::UTF8.GetString($Bytes).TrimEnd([char]0)
  if ($raw -match '(?s)<!--StartFragment-->(.*)<!--EndFragment-->') {
    return [string]$Matches[1]
  }
  if ($raw -match '(?s)StartHTML:(\d+).*?EndHTML:(\d+)') {
    $start = [int]$Matches[1]
    $end = [int]$Matches[2]
    if ($start -ge 0 -and $end -gt $start -and $end -le $Bytes.Length) {
      return [System.Text.Encoding]::UTF8.GetString($Bytes, $start, $end - $start)
    }
  }
  return $raw
}

function Get-CtClipboardHtmlBytes {
  if (-not ('CtClipboardHtml' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class CtClipboardHtml {
  [DllImport("user32.dll")] static extern bool OpenClipboard(IntPtr owner);
  [DllImport("user32.dll")] static extern bool CloseClipboard();
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern uint RegisterClipboardFormat(string name);
  [DllImport("user32.dll")] static extern IntPtr GetClipboardData(uint format);
  [DllImport("kernel32.dll")] static extern IntPtr GlobalLock(IntPtr handle);
  [DllImport("kernel32.dll")] static extern bool GlobalUnlock(IntPtr handle);
  [DllImport("kernel32.dll")] static extern UIntPtr GlobalSize(IntPtr handle);
  public static byte[] Read() {
    if (!OpenClipboard(IntPtr.Zero)) return null;
    try {
      IntPtr handle = GetClipboardData(RegisterClipboardFormat("HTML Format"));
      if (handle == IntPtr.Zero) return null;
      IntPtr pointer = GlobalLock(handle);
      if (pointer == IntPtr.Zero) return null;
      try {
        byte[] bytes = new byte[checked((int)GlobalSize(handle).ToUInt64())];
        Marshal.Copy(pointer, bytes, 0, bytes.Length);
        return bytes;
      } finally { GlobalUnlock(handle); }
    } finally { CloseClipboard(); }
  }
}
'@
  }
  return [CtClipboardHtml]::Read()
}

function Get-ClipboardHtmlFragment {
  try {
    # CF_HTML is UTF-8. WinForms' string conversion can decode it as ANSI.
    $bytes = Get-CtClipboardHtmlBytes
    if ($bytes -and $bytes.Length) { return ConvertFrom-CtClipboardHtmlBytes $bytes }
    Add-Type -AssemblyName System.Windows.Forms -ErrorAction Stop
    if ([System.Windows.Forms.Clipboard]::ContainsText()) {
      return ConvertTo-HtmlText ([System.Windows.Forms.Clipboard]::GetText())
    }
  } catch {
    try {
      $plain = Get-Clipboard -Raw -ErrorAction Stop
      return ConvertTo-HtmlText $plain
    } catch {
      return ''
    }
  }
  return ''
}

function Add-CtInlineEmailImages {
  param($Mail, [string]$Html, [string]$SourcePath)
  $temporaryFiles = [System.Collections.Generic.List[string]]::new()
  try {
    return [regex]::Replace($Html, '(?is)(<img\b[^>]*?\bsrc\s*=\s*)(["''])(.*?)\2', {
      param($match)
      $src = [System.Net.WebUtility]::HtmlDecode($match.Groups[3].Value)
      if ($src -match '^cid:') { return $match.Value }
      $mime = ''
      if ($src -match '^data:(image/[\w.+-]+);base64,(.+)$') {
        $mime = $Matches[1]
        $bytes = [Convert]::FromBase64String($Matches[2])
        $path = Join-Path ([IO.Path]::GetTempPath()) (([guid]::NewGuid().ToString()) + '.' + ($mime.Split('/')[1] -replace '[^a-zA-Z0-9]',''))
        $temporaryFiles.Add($path)
        [IO.File]::WriteAllBytes($path,$bytes)
      } else {
        $path = $src
        if ($src -match '^file:') {
          $path = ([uri]$src).LocalPath
        } elseif ($src -notmatch '^https?://' -and -not [IO.Path]::IsPathRooted($src)) {
          if (-not $SourcePath) { throw 'The Email Scripts source path is needed to embed its images.' }
          if ($SourcePath -match '^https?://') {
            $path = ([uri]::new([uri]$SourcePath,$src)).AbsoluteUri
          } else {
            $directory = if (Test-Path -LiteralPath $SourcePath -PathType Container) { $SourcePath } else { [IO.Path]::GetDirectoryName($SourcePath) }
            $path = Join-Path $directory ([uri]::UnescapeDataString(($src -split '[?#]',2)[0]))
          }
        }
        if ($path -match '^https?://') {
          $url = $path
          $path = Join-Path ([IO.Path]::GetTempPath()) (([guid]::NewGuid().ToString()) + [IO.Path]::GetExtension(([uri]$url).AbsolutePath))
          $temporaryFiles.Add($path)
          Invoke-WebRequest -Uri $url -OutFile $path -UseBasicParsing -TimeoutSec 20 -ErrorAction Stop
        }
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Cannot find Email Scripts image: $src" }
      }
      $cid = [guid]::NewGuid().ToString() + '@email-scripts'
      $attachment = $Mail.Attachments.Add($path,1,0)
      $attachment.PropertyAccessor.SetProperty('http://schemas.microsoft.com/mapi/proptag/0x3712001F',$cid)
      $attachment.PropertyAccessor.SetProperty('http://schemas.microsoft.com/mapi/proptag/0x7FFE000B',$true)
      if ($mime) { $attachment.PropertyAccessor.SetProperty('http://schemas.microsoft.com/mapi/proptag/0x370E001F',$mime) }
      return $match.Groups[1].Value + '"cid:' + $cid + '"'
    })
  } finally {
    foreach ($temporaryFile in $temporaryFiles) { Remove-Item -LiteralPath $temporaryFile -Force -ErrorAction SilentlyContinue }
  }
}

function Resolve-CtEmailAttachmentPath {
  param([string]$AttachmentPath, [string]$SourcePath, [string]$BasePath = '')
  if (-not $AttachmentPath -or [IO.Path]::IsPathRooted($AttachmentPath)) { return $AttachmentPath }
  if ($BasePath) {
    if ($BasePath -match '^file:') { $BasePath = ([uri]$BasePath).LocalPath }
    $candidate = [IO.Path]::GetFullPath((Join-Path $BasePath $AttachmentPath))
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    throw "Cannot find the required email attachment in the current semester folder: $candidate"
  }
  if ($SourcePath -match '^file:') { $SourcePath = ([uri]$SourcePath).LocalPath }
  if (-not $SourcePath -or $SourcePath -match '^https?://') {
    throw 'A local Email Scripts path is needed to resolve the relative attachment.'
  }
  $directory = if (Test-Path -LiteralPath $SourcePath -PathType Container) { $SourcePath } else { [IO.Path]::GetDirectoryName($SourcePath) }
  # Find the nearest enrolment folder containing Supporting Documents.
  while ($directory) {
    $candidate = [IO.Path]::GetFullPath((Join-Path $directory $AttachmentPath))
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    $directory = [IO.Path]::GetDirectoryName($directory)
  }
  throw "Cannot find the required email attachment relative to Email Scripts: $AttachmentPath"
}

function Invoke-OutlookEmailDraft {
  param(
    [string]$To,
    [string]$Subject,
    [string]$Salutation,
    [string]$Signoff,
    [string]$Cc = '',
    [string]$Bcc = '',
    [string]$AttachmentPathsJson = '',
    [switch]$CompleteBody,
    [string]$SourcePath = '',
    [string]$AttachmentPath = '',
    [string]$AttachmentBasePath = ''
  )
  if ([string]::IsNullOrWhiteSpace($To) -and [string]::IsNullOrWhiteSpace($Bcc)) {
    Show-CtInfo -Message 'Cannot create Outlook draft because no recipient was supplied.'
    return
  }
  $bodyHtml = Get-ClipboardHtmlFragment
  if ([string]::IsNullOrWhiteSpace($bodyHtml)) {
    Show-CtInfo -Message 'Cannot create Outlook draft because no HTML/text was found on the clipboard.'
    return
  }
  $salutationHtml = ConvertTo-HtmlText $Salutation
  $signoffHtml = ConvertTo-HtmlText $Signoff
  $html = @"
<html><body style="font-family:Calibri, Arial, sans-serif;font-size:11pt;line-height:1.15;">
<p style="margin:0 0 12pt 0;">$salutationHtml</p>
$bodyHtml
<p style="margin:12pt 0 0 0;">$signoffHtml</p>
</body></html>
"@
  try {
    if ($CompleteBody) { $html = "<html><body>$bodyHtml</body></html>" }
    $requestedAttachments = @()
    if ($AttachmentPath) { $requestedAttachments += $AttachmentPath }
    if ($AttachmentPathsJson) {
      foreach ($item in (ConvertFrom-Json -InputObject $AttachmentPathsJson)) { $requestedAttachments += [string]$item }
    }
    $resolvedAttachments = foreach ($requested in $requestedAttachments) {
      $resolved = Resolve-CtEmailAttachmentPath -AttachmentPath ([string]$requested) -SourcePath $SourcePath -BasePath $AttachmentBasePath
      if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) { throw "Cannot find the required email attachment: $resolved" }
      $resolved
    }
    $outlook = New-Object -ComObject Outlook.Application
    $mail = $outlook.CreateItem(0)
    $mail.To = $To
    $mail.CC = $Cc
    $mail.BCC = $Bcc
    $mail.Subject = $Subject
    $mail.HTMLBody = Add-CtInlineEmailImages -Mail $mail -Html $html -SourcePath $SourcePath
    foreach ($attachment in $resolvedAttachments) { $null = $mail.Attachments.Add($attachment,1) }
    $mail.Display()
  } catch {
    Show-CtInfo -Message "Could not create Outlook draft.`n`n$($_.Exception.Message)"
  }
}

function Invoke-SemesterUpdate {
  param([uri]$ParsedUri, [string]$Mode)
  $requestId = Get-QueryValue -Query $ParsedUri.Query -Name 'semesterRequestId'
  if ($requestId -notmatch '^[a-f0-9-]{36}$' -or $Mode -notin @('inspect','preview','apply')) { throw 'Invalid semester-update request.' }
  $sitePath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
  $directory = Join-Path $sitePath 'semester-update__'
  [void][IO.Directory]::CreateDirectory($directory)
  $statusFile = Join-Path $directory "$requestId.json"
  function Write-SemesterStatus($Value) {
    $json = ConvertTo-Json -InputObject $Value -Depth 64
    [IO.File]::WriteAllText("$statusFile.tmp",$json,[Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath "$statusFile.tmp" -Destination $statusFile -Force
  }
  Write-SemesterStatus @{requestId=$requestId;state='running'}
  try {
    $system = Resolve-QueryPath -ParsedUri $ParsedUri -Name 'semesterSystem'
    if (-not $system) { $system = [IO.Path]::GetDirectoryName($sitePath) }
    if (-not [IO.Path]::IsPathRooted($system)) { throw 'The Enrolment System folder path is invalid.' }
    $request = Get-QueryValue -Query $ParsedUri.Query -Name 'semesterPayload'
    $null = ConvertFrom-Json -InputObject $request
    $inputFile = Join-Path $directory "$requestId-input.json"
    [IO.File]::WriteAllText($inputFile,$request,[Text.UTF8Encoding]::new($false))
    $arguments = @((Join-Path $sitePath 'tools\update-semester-dates.py'),'--site',$sitePath,'--enrolment-system',$system,'--request-json',$inputFile,'--output',(Join-Path $directory $requestId))
    if ($Mode -eq 'inspect') { $arguments += '--inspect' }
    if ($Mode -eq 'apply') {
      $previewId = Get-QueryValue -Query $ParsedUri.Query -Name 'semesterPreviewId'
      if ($previewId -notmatch '^[a-f0-9-]{36}$') { throw 'Preview the proposed update first.' }
      $arguments += @('--apply','--expected-report',(Join-Path $directory "$previewId\report.json"))
    }
    $python = (Get-Command python.exe -ErrorAction Stop).Source
    $oldPreference = $ErrorActionPreference
    try { $ErrorActionPreference = 'Continue'; $output = (& $python @arguments 2>&1 | Out-String); $exitCode = $LASTEXITCODE }
    finally { $ErrorActionPreference = $oldPreference }
    if ($exitCode -ne 0) { throw $output.Trim() }
    $report = Get-Content -LiteralPath (Join-Path $directory "$requestId\report.json") -Raw -Encoding UTF8 | ConvertFrom-Json
    Write-SemesterStatus @{requestId=$requestId;state='complete';applied=($Mode -eq 'apply');report=$report;output=$output.Trim()}
  } catch {
    Write-SemesterStatus @{requestId=$requestId;state='error';error=$_.Exception.Message}
  }
}

$parsedUri = Get-ParsedUri -RawUri $Uri
if ($null -eq $parsedUri) { exit 1 }
$semesterUpdateMode = Get-QueryValue -Query $parsedUri.Query -Name 'semesterUpdate'
if ($semesterUpdateMode) { Invoke-SemesterUpdate -ParsedUri $parsedUri -Mode $semesterUpdateMode; exit 0 }

$targetPath = Resolve-TargetPath -ParsedUri $parsedUri
$selectPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'select'
$selectFallbackPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'selectFallback'
$mkdirPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'mkdir'
$mkdirFallbackPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'mkdirFallback'
$copyFromPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'copyFrom'
$copyFromFallbackPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'copyFromFallback'
$copyToPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'copyTo'
$copyToFallbackPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'copyToFallback'
$renameFromPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'renameFrom'
$renameToPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'renameTo'
$overwriteRaw = Get-QueryValue -Query $parsedUri.Query -Name 'overwrite'
$overwrite = [bool]($overwriteRaw -match '^(1|true|yes|y)$')
$openFileRaw = Get-QueryValue -Query $parsedUri.Query -Name 'openFile'
$openFile = [bool]($openFileRaw -match '^(1|true|yes|y)$')
$openDirectory = [bool]((Get-QueryValue -Query $parsedUri.Query -Name 'openDirectory') -match '^(1|true|yes|y)$')
$studentIdText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'sid')).Trim()
$dobText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'dob')).Trim()
$internationalText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'intl')).Trim()
$familyNameText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'family')).Trim()
$givenNameText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'given')).Trim()
$emailText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'email')).Trim()
$mobileText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'mobile')).Trim()
$ctTempRaw = Get-QueryValue -Query $parsedUri.Query -Name 'ctTemp'
$ctTemp = [bool]($ctTempRaw -match '^(1|true|yes|y)$')
$ctOpenRaw = Get-QueryValue -Query $parsedUri.Query -Name 'ctOpen'
$ctOpen = [bool]($ctOpenRaw -match '^(1|true|yes|y)$')
$ctStatusRaw = Get-QueryValue -Query $parsedUri.Query -Name 'ctStatus'
$ctStatus = [bool]($ctStatusRaw -match '^(1|true|yes|y)$')
$emailDraftRaw = Get-QueryValue -Query $parsedUri.Query -Name 'emailDraft'
$emailDraft = [bool]($emailDraftRaw -match '^(1|true|yes|y)$')
$statusPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'statusPath'
$creditRootPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'creditRoot'
$tempRootPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'tempRoot'
$teacherTempPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'teacherTemp'
$templatePrimaryPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'template1'
$templateFallbackPath = Resolve-QueryPath -ParsedUri $parsedUri -Name 'template2'
$teacherNameText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'teacher')).Trim()
$studentFolderNameText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'folderName')).Trim()
$script:CtStudentClipboardLabel = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'studentClipboardLabel')).Trim()
$creditFileNameText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'creditFileName')).Trim()
$emailToText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'to')).Trim()
$emailCcText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'cc')).Trim()
$emailSubjectText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'subject')).Trim()
$emailSalutationText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'salutation')).Trim()
$emailSignoffText = ([string](Get-QueryValue -Query $parsedUri.Query -Name 'signoff')).Trim()
$creditFormWordFields = @{
  StudentId = $studentIdText
  Dob = $dobText
  International = $internationalText
  FamilyName = $familyNameText
  GivenName = $givenNameText
  Email = $emailText
  Mobile = $mobileText
  Gender = Get-QueryValue -Query $parsedUri.Query -Name 'gender'
  Address = Get-QueryValue -Query $parsedUri.Query -Name 'address'
  Today = Get-QueryValue -Query $parsedUri.Query -Name 'formDate'
  Graduation = Get-QueryValue -Query $parsedUri.Query -Name 'graduation'
}

if ((Get-QueryValue -Query $parsedUri.Query -Name 'workbookRefresh') -eq '1') {
  & (Join-Path $PSScriptRoot 'refresh-enrolment-workbook.ps1') -WorkbookPath $targetPath -RequestId (Get-QueryValue -Query $parsedUri.Query -Name 'requestId') -ExpectedHash (Get-QueryValue -Query $parsedUri.Query -Name 'workbookHash') -CreditRoot $creditRootPath -TempRoot $tempRootPath
  exit 0
}

if ($emailDraft) {
  Invoke-OutlookEmailDraft -To $emailToText -Cc $emailCcText -Bcc (Get-QueryValue -Query $parsedUri.Query -Name 'bcc') -AttachmentPathsJson (Get-QueryValue -Query $parsedUri.Query -Name 'emailAttachments') -CompleteBody:((Get-QueryValue -Query $parsedUri.Query -Name 'emailCompleteBody') -eq '1') -Subject $emailSubjectText -Salutation $emailSalutationText -Signoff $emailSignoffText -SourcePath (Get-QueryValue -Query $parsedUri.Query -Name 'emailSource') -AttachmentPath (Get-QueryValue -Query $parsedUri.Query -Name 'emailAttachment') -AttachmentBasePath (Get-QueryValue -Query $parsedUri.Query -Name 'emailAttachmentBase')
  exit 0
}

$ctAction = Get-QueryValue -Query $parsedUri.Query -Name 'ctAction'
if ($ctAction) {
  if (-not $statusPath) {
    $sitePath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
    $statusPath = Join-Path $sitePath ("ct-status\$studentIdText.json")
  }
  Invoke-CtFolderAction -Action $ctAction -Source (Resolve-QueryPath -ParsedUri $parsedUri -Name 'ctSource') -StudentId $studentIdText -CreditRoot $creditRootPath -TempRoot $tempRootPath -TeacherTemp $teacherTempPath -StatusPath $statusPath -StudentFolderName $studentFolderNameText -CreditFileName $creditFileNameText -TemplatePrimary $templatePrimaryPath -TemplateFallback $templateFallbackPath -ClipboardJson (Get-QueryValue -Query $parsedUri.Query -Name 'ctClipboard') -Values $creditFormWordFields
  exit 0
}

if ($ctTemp) {
  Invoke-CtTempWorkflow `
    -StudentId $studentIdText `
    -CreditRoot $creditRootPath `
    -TempRoot $tempRootPath `
    -TeacherTemp $teacherTempPath `
    -TeacherName $teacherNameText `
    -StudentFolderName $studentFolderNameText `
    -CreditFileName $creditFileNameText `
    -TemplatePrimary $templatePrimaryPath `
    -TemplateFallback $templateFallbackPath `
    -StatusPath $statusPath
  exit 0
}

if ($ctOpen) {
  Invoke-CtOpenWorkflow `
    -StudentId $studentIdText `
    -CreditRoot $creditRootPath `
    -TempRoot $tempRootPath `
    -TeacherTemp $teacherTempPath `
    -StatusPath $statusPath
  exit 0
}

if ($ctStatus) {
  Write-CtStatusForStudent `
    -StatusPath $statusPath `
    -StudentId $studentIdText `
    -CreditRoot $creditRootPath `
    -TempRoot $tempRootPath `
    -TeacherTemp $teacherTempPath
  exit 0
}

$effectiveMkdirPath = ''
$effectiveCopyToPath = ''
$effectiveRenameToPath = ''
$copySourcePath = ''

if ($mkdirPath -or $mkdirFallbackPath) {
  $mkdirTarget = ''
  if ($mkdirPath -and $mkdirFallbackPath) {
    $mkdirParent = Split-Path -Path $mkdirPath -Parent
    if ($mkdirParent -and (Test-Path -LiteralPath $mkdirParent -PathType Container)) {
      $mkdirTarget = $mkdirPath
    } else {
      $mkdirTarget = $mkdirFallbackPath
    }
  } elseif ($mkdirPath) {
    $mkdirTarget = $mkdirPath
  } else {
    $mkdirTarget = $mkdirFallbackPath
  }

  if ($mkdirTarget) {
    New-Item -ItemType Directory -Path $mkdirTarget -Force | Out-Null
    $effectiveMkdirPath = $mkdirTarget
    if (-not $targetPath) {
      $targetPath = $mkdirTarget
    }
  }
}

if (($copyFromPath -or $copyFromFallbackPath) -and ($copyToPath -or $copyToFallbackPath)) {
  if ($copyFromPath -and (Test-Path -LiteralPath $copyFromPath -PathType Leaf)) {
    $copySourcePath = $copyFromPath
  } elseif ($copyFromFallbackPath -and (Test-Path -LiteralPath $copyFromFallbackPath -PathType Leaf)) {
    $copySourcePath = $copyFromFallbackPath
  }
}

if ($copySourcePath -and ($copyToPath -or $copyToFallbackPath)) {
  $copyTargetPath = if ($copyToPath) { $copyToPath } else { $copyToFallbackPath }
  if ($copyToPath -and $copyToFallbackPath) {
    $primaryParent = Split-Path -Path $copyToPath -Parent
    $fallbackParent = Split-Path -Path $copyToFallbackPath -Parent
    if ($effectiveMkdirPath) {
      if (PathsEqual $effectiveMkdirPath $primaryParent) {
        $copyTargetPath = $copyToPath
      } elseif (PathsEqual $effectiveMkdirPath $fallbackParent) {
        $copyTargetPath = $copyToFallbackPath
      }
    } else {
      $teacherParent = if ($primaryParent) { Split-Path -Path $primaryParent -Parent } else { '' }
      if ($teacherParent -and (Test-Path -LiteralPath $teacherParent -PathType Container)) {
        $copyTargetPath = $copyToPath
      } else {
        $copyTargetPath = $copyToFallbackPath
      }
    }
  }

  Ensure-ParentDirectory -PathValue $copyTargetPath
  if (-not ((Test-Path -LiteralPath $copyTargetPath -PathType Leaf) -and -not $overwrite)) {
    Copy-Item -LiteralPath $copySourcePath -Destination $copyTargetPath -Force
  }
  $effectiveCopyToPath = $copyTargetPath
  if (-not $targetPath) {
    $targetPath = Split-Path -Path $copyTargetPath -Parent
  }
}

if ($renameFromPath -and $renameToPath -and (Test-Path -LiteralPath $renameFromPath)) {
  $renameTargetPath = $renameToPath
  Ensure-ParentDirectory -PathValue $renameTargetPath
  if ((Test-Path -LiteralPath $renameTargetPath) -and -not $overwrite) {
    $renameTargetPath = Get-UniquePath -PathValue $renameTargetPath
  }
  Move-Item -LiteralPath $renameFromPath -Destination $renameTargetPath -Force
  $effectiveRenameToPath = $renameTargetPath
  if (-not $targetPath) {
    $targetPath = Split-Path -Path $renameTargetPath -Parent
  }
}

if ($effectiveRenameToPath) {
  $selectPath = $effectiveRenameToPath
} elseif ($effectiveCopyToPath) {
  $selectPath = $effectiveCopyToPath
} elseif ($selectPath -and -not (Test-Path -LiteralPath $selectPath) -and $selectFallbackPath -and (Test-Path -LiteralPath $selectFallbackPath)) {
  $selectPath = $selectFallbackPath
}

if (-not $selectPath -and $selectFallbackPath -and (Test-Path -LiteralPath $selectFallbackPath)) {
  $selectPath = $selectFallbackPath
}

if ($selectPath -and -not (Test-Path -LiteralPath $selectPath)) {
  $selectPath = ''
}
if ($openDirectory -and $selectPath -and (Test-Path -LiteralPath $selectPath -PathType Container)) {
  $targetPath = $selectPath
  $selectPath = ''
}

if ($selectPath -and (Test-Path -LiteralPath $selectPath -PathType Leaf)) {
  $isNewCreditForm = $effectiveCopyToPath -and (PathsEqual $selectPath $effectiveCopyToPath) -and ([IO.Path]::GetFileName($selectPath) -match '(?i)credit')
  $null = Invoke-CreditFormWordAutofill -FilePath $selectPath -Values $creditFormWordFields -NewForm:$isNewCreditForm
}

if (-not $targetPath -and $selectPath) {
  $targetPath = Split-Path -Path $selectPath -Parent
}

if (-not $targetPath -and -not $selectPath) { exit 1 }

$launchPath = Resolve-WildcardTargetPath -PathValue $targetPath
if ([string]::IsNullOrWhiteSpace($launchPath)) { exit 1 }

if (-not (Test-Path -LiteralPath $launchPath)) {
  $parent = Split-Path -Path $launchPath -Parent
  if ($parent -and (Test-Path -LiteralPath $parent -PathType Container)) {
    $launchPath = $parent
  }
}

if (-not (Test-Path -LiteralPath $launchPath -PathType Container)) {
  $parent = Split-Path -Path $launchPath -Parent
  if ($parent -and (Test-Path -LiteralPath $parent -PathType Container)) {
    $launchPath = $parent
  }
}

if ($selectPath) {
  $selectArg = "/select,`"$selectPath`""
  Start-Process -FilePath 'explorer.exe' -ArgumentList $selectArg | Out-Null
  if ($openFile -and (Test-Path -LiteralPath $selectPath -PathType Leaf)) {
    Start-Process -FilePath $selectPath | Out-Null
  }
  exit 0
}

Start-Process -FilePath 'explorer.exe' -ArgumentList "`"$launchPath`"" | Out-Null
exit 0
