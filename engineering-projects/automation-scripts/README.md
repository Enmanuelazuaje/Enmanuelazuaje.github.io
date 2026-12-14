# Automation Scripts (Bash · PowerShell)

| Script | What it does |
|---|---|
| `run_all_tests.sh` | Runs the test suite of every project in `engineering-projects/` and prints a summary. Skips (does not fail) projects whose toolchain is missing. Checked with ShellCheck in CI. |
| `Get-DataProfile.ps1` | Profiles any CSV: rows, and per column the nulls, null %, distinct values, inferred type (numeric / text / mixed) and min / max / mean. `-AsJson` for machine-readable output. Works in Windows PowerShell 5.1 and PowerShell 7 on Windows, macOS and Linux. |

```powershell
./Get-DataProfile.ps1 -Path ../java-data-quality-validator/data/customers.csv
./tests/Test-DataProfile.ps1
```
