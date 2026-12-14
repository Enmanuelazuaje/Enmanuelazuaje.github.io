# Dependency-free tests for Get-DataProfile.ps1. Run from automation-scripts/:
#   pwsh -NoProfile -File tests/Test-DataProfile.ps1
$ErrorActionPreference = 'Stop'
$script = Join-Path (Split-Path $PSScriptRoot -Parent) 'Get-DataProfile.ps1'
$passed = 0

function Assert-True([string]$Name, [bool]$Condition) {
    if (-not $Condition) { throw "FAILED: $Name" }
    $script:passed++
    Write-Host "  ok  $Name"
}

$csv = Join-Path ([System.IO.Path]::GetTempPath()) "profile_test_$PID.csv"
@'
id,amount,city,notes
1,10.5,Bogota,
2,20,Lima,vip
3,,Bogota,
4,abc,Quito,
'@ | Set-Content -Path $csv -Encoding UTF8

try {
    $json = & $script -Path $csv -AsJson | ConvertFrom-Json
    $col = @{}
    foreach ($c in $json.Columns) { $col[$c.Column] = $c }

    Assert-True 'counts 4 rows'              ($json.Rows -eq 4)
    Assert-True 'id is numeric'              ($col['id'].Type -eq 'numeric')
    Assert-True 'id min/max'                 ($col['id'].Min -eq 1 -and $col['id'].Max -eq 4)
    Assert-True 'id mean is 2.5'             ($col['id'].Mean -eq 2.5)
    Assert-True 'amount is mixed (has abc)'  ($col['amount'].Type -eq 'mixed')
    Assert-True 'amount has 1 null'          ($col['amount'].Nulls -eq 1)
    Assert-True 'city is text, 3 distinct'   ($col['city'].Type -eq 'text' -and $col['city'].Distinct -eq 3)
    Assert-True 'notes is 75% null'          ($col['notes'].NullPct -eq 75)

    $missingFails = $false
    try { & $script -Path 'does-not-exist.csv' -AsJson | Out-Null } catch { $missingFails = $true }
    Assert-True 'missing file is rejected'   $missingFails
}
finally {
    Remove-Item $csv -ErrorAction SilentlyContinue
}

Write-Host "`nAll $passed tests passed."
