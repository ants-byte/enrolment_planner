param(
  [Parameter(Mandatory=$true)][string]$WorkbookPath,
  [Parameter(Mandatory=$true)][ValidatePattern('^[a-f0-9-]{36}$')][string]$RequestId,
  [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ExpectedHash,
  [string]$CreditRoot = '',
  [string]$TempRoot = '',
  [switch]$Child
)
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath($WorkbookPath)
if ([IO.Path]::GetFileName($source) -ne 'Enrolment Data and Tracking.xlsx' -or -not (Test-Path -LiteralPath $source -PathType Leaf)) { throw 'Choose Enrolment Data and Tracking.xlsx.' }
$directory = [IO.Path]::GetDirectoryName($source)
$statusPath = Join-Path $directory '.planner-refresh-status.json'
$copyPath = Join-Path $directory ('.planner-refresh-' + $RequestId + '-queries.xlsx')
$stagingPath = Join-Path $directory ('.planner-refresh-' + $RequestId + '.xlsx')
function Write-RefreshStatus([string]$State, [string]$Message, [int]$ExcelProcessId = 0) {
  $value = @{ requestId=$RequestId; state=$State; message=$Message; operation=$script:refreshStage; excelProcessId=$ExcelProcessId; updatedAt=[DateTime]::UtcNow.ToString('o') }
  $value | ConvertTo-Json -Compress | Set-Content -LiteralPath $statusPath -Encoding UTF8
}
function Test-ExcelBusyError([Exception]$Exception) {
  for ($errorCause = $Exception; $null -ne $errorCause; $errorCause = $errorCause.InnerException) {
    if ($errorCause.HResult -in @(-2147418111, -2147417846)) { return $true }
  }
  return $false
}
function Invoke-ExcelCall {
  param([string]$Operation, [scriptblock]$Action, [int]$MaxAttempts = 120, [int]$DelayMilliseconds = 500, [switch]$Quiet)
  if (-not $Quiet) {
    $script:refreshStage = $Operation
    Write-RefreshStatus 'running' ($Operation + '...') $script:excelProcessId
  }
  for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
    try { return (& $Action) } catch {
      if (-not (Test-ExcelBusyError $_.Exception)) { throw }
      if ($attempt -eq $MaxAttempts) {
        throw [TimeoutException]::new("Excel stayed busy while $($Operation.ToLower()). Close any Excel dialogs and try again. The original workbook was not replaced.", $_.Exception)
      }
      if (-not $Quiet -and ($attempt -eq 1 -or $attempt % 10 -eq 0)) {
        Write-RefreshStatus 'running' ("Excel is busy while $($Operation.ToLower()); waiting and retrying...") $script:excelProcessId
      }
      Start-Sleep -Milliseconds $DelayMilliseconds
    }
  }
}
if (-not $Child) {
  Write-RefreshStatus 'running' 'Starting workbook refresh...'
  $started = Get-Date
  $arguments = @('-NoProfile','-STA','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',('"'+$PSCommandPath+'"'),'-Child','-WorkbookPath',('"'+$source+'"'),'-RequestId',$RequestId,'-ExpectedHash',$ExpectedHash)
  if ($CreditRoot) { $arguments += @('-CreditRoot',('"'+$CreditRoot+'"')) }
  if ($TempRoot) { $arguments += @('-TempRoot',('"'+$TempRoot+'"')) }
  $process = Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList $arguments -WindowStyle Hidden -PassThru
  if (-not $process.WaitForExit(300000)) {
    $status = Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json
    # Stop only the disposable Excel instance created by this refresh request.
    if ($status.requestId -eq $RequestId -and $status.excelProcessId) {
      $excelProcess = Get-Process -Id $status.excelProcessId -ErrorAction SilentlyContinue
      if ($excelProcess -and $excelProcess.ProcessName -eq 'EXCEL' -and $excelProcess.StartTime -ge $started) { Stop-Process -Id $excelProcess.Id -Force }
    }
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$($process.Id)" | Where-Object { $_.Name -match '^python' -and $_.CommandLine -like ('*'+$RequestId+'*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
    Write-RefreshStatus 'error' 'Refresh exceeded five minutes. The original workbook was not replaced.'
  }
  exit
}
$excel = $null; $book = $null; $excelProcessId = 0
try {
  if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $ExpectedHash) { throw 'The workbook changed since the website loaded it. Reload and try again.' }
  if (Test-Path -LiteralPath (Join-Path $directory ('~$'+[IO.Path]::GetFileName($source)))) { throw 'Save and close the workbook in Excel before refreshing.' }
  $pythonCandidates = @(
    (Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
  )
  $python = $pythonCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
  if (-not $python) { $python = (Get-Command python.exe -ErrorAction SilentlyContinue).Source }
  if (-not $python) { throw 'Credit scanning needs Python with lxml, pypdf and pdfplumber installed.' }
  & $python -c 'import lxml.etree, pypdf, pdfplumber' 2>$null
  if ($LASTEXITCODE -ne 0) { throw 'Install lxml, pypdf and pdfplumber in Python before refreshing credit documents.' }
  if (-not $CreditRoot -or -not (Test-Path -LiteralPath $CreditRoot -PathType Container)) { throw 'The synced credit transfers folder is unavailable. Load the Operations folder first.' }
  Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class PlannerRefreshWindow { [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId); }'
  $excelLaunchStartedAt = [DateTime]::UtcNow
  $excel = Invoke-ExcelCall 'Starting Excel' { New-Object -ComObject Excel.Application }
  $excelHandle = Invoke-ExcelCall 'Identifying the refresh Excel instance' { $excel.Hwnd }
  [uint32]$ownedExcelId = 0
  [void][PlannerRefreshWindow]::GetWindowThreadProcessId([IntPtr]$excelHandle,[ref]$ownedExcelId)
  $excelProcessId = [int]$ownedExcelId
  Invoke-ExcelCall 'Configuring the refresh Excel instance' { $excel.Visible = $false; $excel.DisplayAlerts = $false; $excel.AskToUpdateLinks = $false; $excel.AutomationSecurity = 3 }
  $book = Invoke-ExcelCall 'Opening the workbook' { $excel.Workbooks.Open($source,0,$false) }
  if (Invoke-ExcelCall 'Checking workbook access' { $book.ReadOnly }) { throw 'Excel opened the workbook read-only. Close its other editing session first.' }
  try { Invoke-ExcelCall 'Disabling workbook AutoSave' { $book.AutoSaveOn = $false } } catch { if (Test-ExcelBusyError $_.Exception) { throw } }
  Invoke-ExcelCall 'Refreshing workbook queries' { $book.RefreshAll() }
  Invoke-ExcelCall 'Waiting for workbook queries' { $excel.CalculateUntilAsyncQueriesDone() }
  Invoke-ExcelCall 'Calculating the workbook' { $excel.Calculate() }
  # SaveCopyAs preserves the original workbook identity and never saves over it.
  Invoke-ExcelCall 'Saving the refreshed working copy' { $book.SaveCopyAs($copyPath) }
  Invoke-ExcelCall 'Closing the refresh workbook' { $book.Close($false) }; [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($book); $book = $null
  Invoke-ExcelCall 'Closing the refresh Excel instance' { $excel.Quit() }; [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($excel); $excel = $null
  $script:refreshStage = 'Scanning credit documents'
  Write-RefreshStatus 'running' 'Reading signed credit forms and amendments...'
  $scanner = Join-Path (Split-Path -Parent $PSScriptRoot) 'update-credit-review.py'
  $scanArguments = @($scanner,$copyPath,'--root',$CreditRoot,'--output',$stagingPath,'--apply','--credits-only')
  if ($TempRoot -and (Test-Path -LiteralPath $TempRoot -PathType Container)) { $scanArguments += @('--root',$TempRoot) }
  # Native stderr includes PDF diagnostics; only a nonzero scanner exit is fatal.
  $previousErrorAction = $ErrorActionPreference
  try {
    $ErrorActionPreference = 'Continue'
    $scanOutput = & $python @scanArguments 2>&1
    $scanExitCode = $LASTEXITCODE
  } finally { $ErrorActionPreference = $previousErrorAction }
  if ($scanExitCode -ne 0) { throw ('Credit scanning failed: '+($scanOutput -join ' ')) }
  $scanSummary = ($scanOutput | Select-Object -Last 1) | ConvertFrom-Json
  if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $ExpectedHash) { throw 'The workbook changed during refresh. The original was not replaced.' }
  if (Test-Path -LiteralPath (Join-Path $directory ('~$'+[IO.Path]::GetFileName($source)))) { throw 'The workbook was opened during refresh. Close it and try again.' }
  $backupDirectory = Join-Path $directory '.planner-backups'
  New-Item -ItemType Directory -Path $backupDirectory -Force | Out-Null
  $backup = Join-Path $backupDirectory ('before-refresh-'+$RequestId+'.xlsx')
  [IO.File]::Replace($stagingPath,$source,$backup)
  $message = 'Workbook queries, calculations and credit documents refreshed. A backup was saved.'
  if ($scanSummary.warnings) {
    Copy-Item -LiteralPath ([IO.Path]::ChangeExtension($stagingPath,'.review.json')) -Destination (Join-Path $backupDirectory ('credit-review-'+$RequestId+'.json'))
    $message += " $($scanSummary.warnings) documents need manual review; details are in the credit review report beside the backup."
  }
  Write-RefreshStatus 'complete' $message
} catch {
  $message = $_.Exception.Message
  if ($script:refreshStage) { $message = $script:refreshStage + ': ' + $message }
  Write-RefreshStatus 'error' $message $excelProcessId
} finally {
  if ($book) { try { Invoke-ExcelCall 'Closing the refresh workbook' { $book.Close($false) } -MaxAttempts 10 -Quiet } catch {}; [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($book) }
  if ($excel) {
    try { Invoke-ExcelCall 'Closing the refresh Excel instance' { $excel.Quit() } -MaxAttempts 10 -Quiet } catch {
      $ownedExcel = Get-Process -Id $excelProcessId -ErrorAction SilentlyContinue
      if ($ownedExcel -and $ownedExcel.ProcessName -eq 'EXCEL' -and $ownedExcel.StartTime.ToUniversalTime() -ge $excelLaunchStartedAt) { Stop-Process -InputObject $ownedExcel -Force -ErrorAction SilentlyContinue }
    }
    [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($excel)
  }
  foreach ($generatedPath in @($copyPath,$stagingPath,[IO.Path]::ChangeExtension($stagingPath,'.review.json'))) {
    $resolved = [IO.Path]::GetFullPath($generatedPath)
    if ([IO.Path]::GetDirectoryName($resolved) -eq $directory -and [IO.Path]::GetFileName($resolved).StartsWith('.planner-refresh-'+$RequestId)) { Remove-Item -LiteralPath $resolved -Force -ErrorAction SilentlyContinue }
  }
}
