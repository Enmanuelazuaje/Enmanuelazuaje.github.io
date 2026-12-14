# Secret Scanner (Rust)

A fast command-line scanner that finds credentials committed by mistake, before they reach a public repo.
No external crates: hand-written matchers plus Shannon entropy.

| Rule | Detects |
|---|---|
| `aws-access-key` | `AKIA…` / `ASIA…` 20-character AWS key IDs |
| `github-token` | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_` tokens |
| `slack-token` | `xoxb-`, `xoxp-` … tokens |
| `jwt` | three-part `eyJ…` JSON Web Tokens |
| `private-key` | PEM private key blocks |
| `high-entropy-secret` | `password=`, `api_key:`, `token=` … followed by a random-looking value (entropy ≥ 3.5 bits/char, ≥ 16 chars), ignoring placeholders like `your-key-here` or `${VAR}` |

Findings are **redacted** (only the first 4 characters are printed) so the scanner's own output never leaks the secret.
It skips `.git`, `node_modules`, `target`, binary and very large files. Add `secret-scan:ignore` to a line to accept a documented false positive.

## Use

```bash
cargo run --release -- path/to/repo
# src/config.py:12  [aws-access-key]  AKIA****************
# 1 potential secret(s) found. Rotate them, then remove them from history.
```

Exit code `1` when anything is found, so it works as a pre-commit hook or CI gate.
This repository's own CI runs the scanner over the whole repo on every push.

## Tests

```bash
cargo test      # 11 tests; fake secrets are assembled at runtime so none are committed
```
