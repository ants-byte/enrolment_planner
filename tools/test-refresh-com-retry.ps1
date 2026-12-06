$ErrorActionPreference = 'Stop'
$tokens = $null; $parseErrors = $null
$helper = Join-Path $PSScriptRoot 'enrol-protocol\refresh-enrolment-workbook.ps1'
$ast = [System.Management.Automation.Language.Parser]::ParseFile($helper, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors) { throw ($parseErrors | Out-String) }
$ast.FindAll({ param($node)
  $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -in @('Test-ExcelBusyError', 'Invoke-ExcelCall')
}, $true) | ForEach-Object { Invoke-Expression $_.Extent.Text }

$script:statuses = [Collections.Generic.List[string]]::new()
$script:excelProcessId = 123
function Write-RefreshStatus($State, $Message, $ExcelProcessId) { $script:statuses.Add($State + ': ' + $Message) }

foreach ($hresult in @(-2147418111, -2147417846)) {
  $script:calls = 0
  $result = Invoke-ExcelCall 'Opening the workbook' {
    $script:calls++
    if ($script:calls -lt 3) {
      $busy = [Runtime.InteropServices.COMException]::new('Excel busy', $hresult)
      throw [Exception]::new('Wrapped COM exception', $busy)
    }
    return 42
  } -MaxAttempts 3 -DelayMilliseconds 0
  if ($result -ne 42 -or $script:calls -ne 3) { throw 'A transient or wrapped busy error was not retried correctly.' }
}

$script:calls = 0
try {
  Invoke-ExcelCall 'Opening the workbook' { $script:calls++; throw 'Unrelated failure' } -MaxAttempts 3 -DelayMilliseconds 0
  throw 'Expected the non-busy error to escape.'
} catch {
  if ($_.Exception.Message -notmatch 'Unrelated failure' -or $script:calls -ne 1) { throw }
}

$script:calls = 0
$script:statuses.Clear()
$script:refreshStage = 'Original failure stage'
try {
  Invoke-ExcelCall 'Closing Excel' {
    $script:calls++
    throw [Runtime.InteropServices.COMException]::new('Still busy', -2147418111)
  } -MaxAttempts 3 -DelayMilliseconds 0 -Quiet
  throw 'Expected a bounded busy timeout.'
} catch {
  if ($_.Exception -isnot [TimeoutException] -or $_.Exception.Message -notmatch 'closing excel' -or $script:calls -ne 3) { throw }
}
if ($script:statuses.Count -ne 0 -or $script:refreshStage -ne 'Original failure stage') { throw 'Cleanup overwrote the failure status.' }
'Excel busy retries, nested HRESULTs, non-busy failures, bounded timeouts and quiet cleanup passed.'
