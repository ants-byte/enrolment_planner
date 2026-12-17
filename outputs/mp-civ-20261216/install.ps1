$ErrorActionPreference = 'Stop'
$civTargetPath = 'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx'
$civWorkingDirectory = 'C:/_me/workspaces/site/outputs/mp-civ-20261216'
$civReport = Get-Content -LiteralPath "$civWorkingDirectory/cohort-verification.json" -Raw | ConvertFrom-Json
$civExpectedHash = $civReport.sourceSha256
if ((Get-FileHash -LiteralPath $civTargetPath -Algorithm SHA256).Hash -ne $civExpectedHash) {
    throw 'The workbook changed while the CIV update was prepared. Rebase the update before replacing it.'
}
if ((Get-FileHash -LiteralPath "$civWorkingDirectory/cohort-before.xlsx" -Algorithm SHA256).Hash -ne $civExpectedHash) {
    throw 'The original workbook backup failed verification.'
}
$civWorkbookLock = [System.IO.File]::Open($civTargetPath, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
$civWorkbookLock.Dispose()
$civTargetDirectory = [System.IO.Path]::GetDirectoryName($civTargetPath)
$civStagePath = Join-Path $civTargetDirectory ('.CIV-update-' + [guid]::NewGuid().ToString('N') + '.xlsx')
Copy-Item -LiteralPath "$civWorkingDirectory/Enrolment Data and Tracking.xlsx" -Destination $civStagePath
if ((Get-FileHash -LiteralPath $civTargetPath -Algorithm SHA256).Hash -ne $civExpectedHash) {
    throw 'The workbook changed before replacement. The prepared update remains staged separately.'
}
Move-Item -LiteralPath $civStagePath -Destination $civTargetPath -Force
$civSavedHash = (Get-FileHash -LiteralPath $civTargetPath -Algorithm SHA256).Hash
$civUpdatedHash = (Get-FileHash -LiteralPath "$civWorkingDirectory/Enrolment Data and Tracking.xlsx" -Algorithm SHA256).Hash
if ($civSavedHash -ne $civUpdatedHash) { throw 'Saved workbook verification failed.' }
"Updated the named workbook. Saved SHA256: $civSavedHash"
"Original backup: $civWorkingDirectory/cohort-before.xlsx"
