//! Finds credentials that were committed by mistake: cloud keys, API tokens,
//! private keys, JWTs and high-entropy values assigned to secret-looking names.
//! Standard library only.

use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, PartialEq)]
pub struct Finding {
    pub path: PathBuf,
    pub line: usize,
    pub rule: &'static str,
    pub redacted: String,
}

/// Lines containing this marker are skipped (for documented false positives).
pub const IGNORE_MARKER: &str = "secret-scan:ignore";

const SKIP_DIRS: &[&str] = &[".git", "node_modules", "target", "dist", "build", ".venv", "__pycache__"];
const MAX_FILE_BYTES: u64 = 1_000_000;
const SECRET_NAMES: &[&str] = &["password", "passwd", "secret", "api_key", "apikey", "token", "access_key"];
const PLACEHOLDERS: &[&str] = &["your", "example", "changeme", "xxxx", "${", "<", "placeholder", "dummy"];

/// Shannon entropy in bits per character. Random keys score high; words score low.
pub fn shannon_entropy(s: &str) -> f64 {
    if s.is_empty() {
        return 0.0;
    }
    let mut counts = [0usize; 256];
    for b in s.bytes() {
        counts[b as usize] += 1;
    }
    let len = s.len() as f64;
    counts
        .iter()
        .filter(|&&c| c > 0)
        .map(|&c| {
            let p = c as f64 / len;
            -p * p.log2()
        })
        .sum()
}

/// Keeps the first 4 characters so a human can find the value, hides the rest.
pub fn redact(s: &str) -> String {
    let n = s.chars().count();
    if n <= 8 {
        return "*".repeat(n);
    }
    let head: String = s.chars().take(4).collect();
    format!("{}{}", head, "*".repeat(n - 4))
}

fn is_token_char(c: char) -> bool {
    c.is_ascii_alphanumeric() || matches!(c, '_' | '-' | '/' | '+' | '=' | '.')
}

fn tokens(line: &str) -> impl Iterator<Item = &str> {
    line.split(|c: char| !is_token_char(c)).filter(|t| !t.is_empty())
}

fn is_aws_access_key(t: &str) -> bool {
    t.len() == 20
        && (t.starts_with("AKIA") || t.starts_with("ASIA"))
        && t.chars().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
}

fn is_github_token(t: &str) -> bool {
    ["ghp_", "gho_", "ghu_", "ghs_", "ghr_"].iter().any(|p| t.starts_with(p))
        && t.len() >= 40
        && t[4..].chars().all(|c| c.is_ascii_alphanumeric())
}

fn is_slack_token(t: &str) -> bool {
    t.len() > 20 && ["xoxb-", "xoxp-", "xoxa-", "xoxr-", "xoxs-"].iter().any(|p| t.starts_with(p))
}

fn is_jwt(t: &str) -> bool {
    let parts: Vec<&str> = t.split('.').collect();
    parts.len() == 3
        && parts[0].starts_with("eyJ")
        && parts[1].starts_with("eyJ")
        && parts.iter().all(|p| p.len() >= 10)
}

fn is_private_key_header(line: &str) -> bool {
    line.contains("-----BEGIN") && line.contains("PRIVATE KEY-----") // secret-scan:ignore
}

/// `name = "value"` where name looks secret and value looks random.
fn generic_secret_value(line: &str) -> Option<String> {
    let lower = line.to_ascii_lowercase();
    let name_pos = SECRET_NAMES.iter().filter_map(|n| lower.find(n)).min()?;
    let rest = &line[name_pos..];
    let sep = rest.find(['=', ':'])?;
    let value = rest[sep + 1..]
        .trim()
        .trim_start_matches(['"', '\''])
        .split(['"', '\'', ' ', ',', ';', ')'])
        .next()
        .unwrap_or("");
    let value_lower = value.to_ascii_lowercase();
    if value.len() >= 16
        && shannon_entropy(value) >= 3.5
        && !PLACEHOLDERS.iter().any(|p| value_lower.contains(p))
    {
        Some(value.to_string())
    } else {
        None
    }
}

/// Scans text content. `path` is only used to label findings.
pub fn scan_text(path: &Path, content: &str) -> Vec<Finding> {
    let mut out = Vec::new();
    for (i, line) in content.lines().enumerate() {
        if line.contains(IGNORE_MARKER) {
            continue;
        }
        let mut push = |rule: &'static str, value: &str| {
            out.push(Finding { path: path.to_path_buf(), line: i + 1, rule, redacted: redact(value) });
        };

        if is_private_key_header(line) {
            push("private-key", "PRIVATE KEY block");
        }
        type Check = (&'static str, fn(&str) -> bool);
        let checks: [Check; 4] = [
            ("aws-access-key", is_aws_access_key),
            ("github-token", is_github_token),
            ("slack-token", is_slack_token),
            ("jwt", is_jwt),
        ];
        for (rule, check) in checks {
            if let Some(t) = tokens(line).find(|t| check(t)) {
                push(rule, t);
            }
        }
        if let Some(v) = generic_secret_value(line) {
            push("high-entropy-secret", &v);
        }
    }
    out
}

/// Recursively scans files under `root`, skipping vendored/build folders,
/// large files and anything that is not valid UTF-8 text.
pub fn scan_path(root: &Path) -> Vec<Finding> {
    let mut findings = Vec::new();
    let mut stack = vec![root.to_path_buf()];
    while let Some(p) = stack.pop() {
        if p.is_dir() {
            let skip = p
                .file_name()
                .and_then(|n| n.to_str())
                .is_some_and(|n| SKIP_DIRS.contains(&n));
            if skip && p != root {
                continue;
            }
            if let Ok(entries) = fs::read_dir(&p) {
                let mut children: Vec<PathBuf> = entries.flatten().map(|e| e.path()).collect();
                children.sort();
                stack.extend(children.into_iter().rev());
            }
        } else if let Ok(meta) = fs::metadata(&p) {
            if meta.len() > MAX_FILE_BYTES {
                continue;
            }
            if let Ok(text) = fs::read_to_string(&p) {
                findings.extend(scan_text(&p, &text));
            }
        }
    }
    findings
}

#[cfg(test)]
mod tests {
    use super::*;

    // Fake secrets are assembled at runtime so no credential-shaped literal is committed.
    fn fake_aws() -> String {
        format!("{}{}", "AKIA", "Q3EXAMPLE7FAKE00")
    }
    fn fake_github() -> String {
        format!("{}{}", "ghp_", "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8")
    }

    fn rules(text: &str) -> Vec<&'static str> {
        scan_text(Path::new("t.txt"), text).into_iter().map(|f| f.rule).collect()
    }

    #[test]
    fn entropy_separates_words_from_keys() {
        assert!(shannon_entropy("aaaaaaaaaaaaaaaa") < 0.1);
        assert!(shannon_entropy("password") < 3.0);
        assert!(shannon_entropy("q8Zt3xL9pW2vN7kR4mB6") > 4.0);
    }

    #[test]
    fn redaction_keeps_only_a_prefix() {
        assert_eq!(redact("abcdefghij"), "abcd******");
        assert_eq!(redact("short"), "*****");
    }

    #[test]
    fn finds_aws_key() {
        assert_eq!(rules(&format!("aws_id = {}", fake_aws())), vec!["aws-access-key"]);
    }

    #[test]
    fn finds_github_token() {
        assert!(rules(&format!("export GH={}", fake_github())).contains(&"github-token"));
    }

    #[test]
    fn finds_private_key_header() {
        let line = format!("-----BEGIN RSA {}-----", "PRIVATE KEY");
        assert_eq!(rules(&line), vec!["private-key"]);
    }

    #[test]
    fn finds_jwt() {
        let jwt = format!("{}.{}.{}", "eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiIxMjM0NTY3ODkwIn0", "abcdefghijKLMNOP");
        assert_eq!(rules(&format!("Authorization: Bearer {jwt}")), vec!["jwt"]);
    }

    #[test]
    fn finds_high_entropy_assignment() {
        let line = format!("API_KEY = \"{}\"", "q8Zt3xL9pW2vN7kR4mB6yT1s");
        assert_eq!(rules(&line), vec!["high-entropy-secret"]);
    }

    #[test]
    fn ignores_weak_or_placeholder_values() {
        assert!(rules("password = \"hunter2\"").is_empty());
        assert!(rules("api_key = \"your-api-key-goes-here\"").is_empty());
        assert!(rules("token: ${GITHUB_TOKEN}").is_empty());
    }

    #[test]
    fn ignore_marker_suppresses_a_line() {
        let line = format!("{} # {}", fake_aws(), IGNORE_MARKER);
        assert!(rules(&line).is_empty());
    }

    #[test]
    fn reports_correct_line_numbers() {
        let text = format!("fine\nalso fine\nkey={}\n", fake_aws());
        let f = scan_text(Path::new("x"), &text);
        assert_eq!(f.len(), 1);
        assert_eq!(f[0].line, 3);
        assert!(f[0].redacted.starts_with("AKIA") && f[0].redacted.ends_with('*'));
    }

    #[test]
    fn scans_directories_and_skips_vendored_folders() {
        let root = std::env::temp_dir().join(format!("secret_scan_test_{}", std::process::id()));
        let _ = fs::remove_dir_all(&root);
        fs::create_dir_all(root.join("src")).unwrap();
        fs::create_dir_all(root.join("node_modules/pkg")).unwrap();
        fs::write(root.join("src/config.py"), format!("AWS = '{}'\n", fake_aws())).unwrap();
        fs::write(root.join("node_modules/pkg/index.js"), format!("k='{}'\n", fake_aws())).unwrap();
        fs::write(root.join("clean.txt"), "nothing to see\n").unwrap();

        let findings = scan_path(&root);
        fs::remove_dir_all(&root).unwrap();

        assert_eq!(findings.len(), 1);
        assert!(findings[0].path.ends_with("src/config.py"));
    }
}
