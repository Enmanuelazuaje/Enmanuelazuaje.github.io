use std::path::PathBuf;
use std::process::ExitCode;

use secret_scanner::scan_path;

fn main() -> ExitCode {
    let roots: Vec<PathBuf> = {
        let args: Vec<PathBuf> = std::env::args().skip(1).map(PathBuf::from).collect();
        if args.is_empty() { vec![PathBuf::from(".")] } else { args }
    };

    let mut total = 0;
    for root in &roots {
        if !root.exists() {
            eprintln!("error: {} does not exist", root.display());
            return ExitCode::from(2);
        }
        for f in scan_path(root) {
            println!("{}:{}  [{}]  {}", f.path.display(), f.line, f.rule, f.redacted);
            total += 1;
        }
    }

    if total == 0 {
        println!("No secrets found.");
        ExitCode::SUCCESS
    } else {
        eprintln!("\n{total} potential secret(s) found. Rotate them, then remove them from history.");
        ExitCode::from(1)
    }
}
