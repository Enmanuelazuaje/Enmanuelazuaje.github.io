<#
.SYNOPSIS
    Profiles a CSV file: row count, and per column the nulls, distinct values,
    inferred type and numeric min / max / mean.

.EXAMPLE
    ./Get-DataProfile.ps1 -Path ../java-data-quality-validator/data/customers.csv

.EXAMPLE
    ./Get-DataProfile.ps1 -Path sales.csv -AsJson | Out-File profile.json

.NOTES
    Works in Windows PowerShell 5.1 and PowerShell 7+ (Windows, macOS, Linux).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateScript({ Test-Path $_ -PathType Leaf })]
    [string]$Path,

    [switch]$AsJson
)

function Get-ColumnProfile {
    param([string]$Name, [object[]]$Values)

    $nonEmpty = @($Values | Where-Object { $null -ne $_ -and "$_".Trim() -ne '' })
    $numbers = New-Object System.Collections.Generic.List[double]
    $culture = [System.Globalization.CultureInfo]::InvariantCulture
    foreach ($v in $nonEmpty) {
        $parsed = 0.0
        if ([double]::TryParse("$v".Trim(), [System.Globalization.NumberStyles]::Float, $culture, [ref]$parsed)) {
            $numbers.Add($parsed)
        }
    }

    $isNumeric = $nonEmpty.Count -gt 0 -and $numbers.Count -eq $nonEmpty.Count
    $type = if ($nonEmpty.Count -eq 0) { 'empty' }
            elseif ($isNumeric) { 'numeric' }
            elseif ($numbers.Count -gt 0) { 'mixed' }
            else { 'text' }

    $stats = [ordered]@{
        Column   = $Name
        Type     = $type
        Nulls    = $Values.Count - $nonEmpty.Count
        NullPct  = if ($Values.Count) { [math]::Round(100 * ($Values.Count - $nonEmpty.Count) / $Values.Count, 1) } else { 0 }
        Distinct = @($nonEmpty | Sort-Object -Unique).Count
        Min      = $null
        Max      = $null
        Mean     = $null
    }
    if ($numbers.Count -gt 0) {
        $m = $numbers | Measure-Object -Minimum -Maximum -Average
        $stats.Min = $m.Minimum
        $stats.Max = $m.Maximum
        $stats.Mean = [math]::Round($m.Average, 2)
    }
    [pscustomobject]$stats
}

$rows = @(Import-Csv -Path $Path)
if ($rows.Count -eq 0) {
    Write-Warning "No data rows in $Path"
    return
}
$columns = $rows[0].PSObject.Properties.Name

$result = foreach ($c in $columns) {
    Get-ColumnProfile -Name $c -Values @($rows | ForEach-Object { $_.$c })
}

if ($AsJson) {
    [ordered]@{ File = (Resolve-Path $Path).Path; Rows = $rows.Count; Columns = $result } |
        ConvertTo-Json -Depth 4
}
else {
    Write-Host "Data profile - $(Split-Path $Path -Leaf)  ($($rows.Count) rows, $($columns.Count) columns)"
    $result | Format-Table -AutoSize
}
