$ErrorActionPreference = 'Stop'
$headingWorkDirectory = 'C:/_me/workspaces/site/outputs/workbook-column-audit-20261216'
$headingTargetPath = 'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx'
$headingReport = Get-Content -LiteralPath (Join-Path $headingWorkDirectory 'format-verification.json') -Raw | ConvertFrom-Json
$headingPreparedPath = Join-Path $headingWorkDirectory 'Enrolment Data and Tracking.xlsx'
$headingBackupPath = Join-Path $headingWorkDirectory 'tracking-before.xlsx'
if ((Get-FileHash -LiteralPath $headingTargetPath -Algorithm SHA256).Hash -ne $headingReport.sourceSha256) { throw 'The original workbook changed during the audit. Rebase the heading styles before replacing it.' }
if ((Get-FileHash -LiteralPath $headingBackupPath -Algorithm SHA256).Hash -ne $headingReport.sourceSha256) { throw 'The original workbook backup does not match.' }
if ((Get-FileHash -LiteralPath $headingPreparedPath -Algorithm SHA256).Hash -ne $headingReport.outputSha256) { throw 'The prepared workbook changed after verification.' }
$headingLock = [System.IO.File]::Open($headingTargetPath,[System.IO.FileMode]::Open,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::None)
$headingLock.Dispose()
$headingDirectory = [System.IO.Path]::GetDirectoryName($headingTargetPath)
$headingStagePath = Join-Path $headingDirectory ('.heading-audit-' + [guid]::NewGuid().ToString('N') + '.xlsx')
Copy-Item -LiteralPath $headingPreparedPath -Destination $headingStagePath
if ((Get-FileHash -LiteralPath $headingTargetPath -Algorithm SHA256).Hash -ne $headingReport.sourceSha256) { throw 'The workbook changed before replacement. The update remains staged separately.' }
Move-Item -LiteralPath $headingStagePath -Destination $headingTargetPath -Force
if ((Get-FileHash -LiteralPath $headingTargetPath -Algorithm SHA256).Hash -ne $headingReport.outputSha256) { throw 'The saved workbook did not match the verified update.' }
'Updated 169 table headings on 15 blue tabs. Original workbook backup retained.'
