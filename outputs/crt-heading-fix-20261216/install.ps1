$ErrorActionPreference = 'Stop'
$crtFixDirectory = 'C:/_me/workspaces/site/outputs/crt-heading-fix-20261216'
$crtFixTarget = 'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx'
$crtFixPrepared = Join-Path $crtFixDirectory 'Enrolment Data and Tracking.xlsx'
$crtFixReport = Get-Content -LiteralPath (Join-Path $crtFixDirectory 'verification.json') -Raw | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $crtFixTarget -Algorithm SHA256).Hash -ne $crtFixReport.sourceSha256) { throw 'The workbook changed during preparation. Rebase the correction before replacing it.' }
if ((Get-FileHash -LiteralPath $crtFixPrepared -Algorithm SHA256).Hash -ne $crtFixReport.outputSha256) { throw 'The prepared workbook changed after verification.' }
$crtFixLock = [System.IO.File]::Open($crtFixTarget,[System.IO.FileMode]::Open,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::None)
$crtFixLock.Dispose()
$crtFixStage = Join-Path ([System.IO.Path]::GetDirectoryName($crtFixTarget)) ('.crt-heading-fix-' + [guid]::NewGuid().ToString('N') + '.xlsx')
Copy-Item -LiteralPath $crtFixPrepared -Destination $crtFixStage
if ((Get-FileHash -LiteralPath $crtFixTarget -Algorithm SHA256).Hash -ne $crtFixReport.sourceSha256) { throw 'The workbook changed before replacement. The correction remains available separately.' }
Move-Item -LiteralPath $crtFixStage -Destination $crtFixTarget -Force
if ((Get-FileHash -LiteralPath $crtFixTarget -Algorithm SHA256).Hash -ne $crtFixReport.outputSha256) { throw 'Saved workbook failed verification.' }
'Corrected the five directly read CRT review headings to bright green.'
