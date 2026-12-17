$ErrorActionPreference = 'Stop'
$repairDirectory = 'C:/_me/workspaces/site/outputs/workbook-repair-20261216'
$repairTargetPath = 'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx'
$repairPreparedPath = Join-Path $repairDirectory 'Enrolment Data and Tracking.xlsx'
$repairReport = Get-Content -LiteralPath (Join-Path $repairDirectory 'verification.json') -Raw | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $repairTargetPath -Algorithm SHA256).Hash -ne $repairReport.sourceSha256) { throw 'The named workbook changed after the repair snapshot. Rebase the repair before replacing it.' }
if ((Get-FileHash -LiteralPath $repairPreparedPath -Algorithm SHA256).Hash -ne $repairReport.outputSha256) { throw 'The repaired workbook changed after verification.' }
$repairLock = [System.IO.File]::Open($repairTargetPath,[System.IO.FileMode]::Open,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::None)
$repairLock.Dispose()
$repairStagePath = Join-Path ([System.IO.Path]::GetDirectoryName($repairTargetPath)) ('.compatibility-repair-' + [guid]::NewGuid().ToString('N') + '.xlsx')
Copy-Item -LiteralPath $repairPreparedPath -Destination $repairStagePath
if ((Get-FileHash -LiteralPath $repairTargetPath -Algorithm SHA256).Hash -ne $repairReport.sourceSha256) { throw 'The workbook changed before replacement. The repaired copy is still available separately.' }
Move-Item -LiteralPath $repairStagePath -Destination $repairTargetPath -Force
if ((Get-FileHash -LiteralPath $repairTargetPath -Algorithm SHA256).Hash -ne $repairReport.outputSha256) { throw 'Saved repair failed hash verification.' }
'Installed the repaired workbook; original pre-repair file retained in the repair output folder.'
