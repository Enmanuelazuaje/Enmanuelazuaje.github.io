import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;
import java.util.regex.Pattern;

/**
 * Rule-based data quality validator for CSV files.
 *
 * Each rule checks one column. The validator runs every rule on every row and
 * produces a report: violations per rule, rows affected and an overall pass rate.
 */
public final class DataQualityValidator {

    public record Rule(String name, String column, Predicate<String> check) {}

    public record Violation(int row, String rule, String column, String value) {}

    public record Report(int rows, List<Violation> violations, Map<String, Integer> byRule) {
        public int rowsWithIssues() {
            Set<Integer> rowsSeen = new HashSet<>();
            for (Violation v : violations) rowsSeen.add(v.row());
            return rowsSeen.size();
        }

        public double passRate() {
            return rows == 0 ? 1.0 : (rows - rowsWithIssues()) / (double) rows;
        }
    }

    private final List<Rule> rules = new ArrayList<>();

    public DataQualityValidator add(Rule rule) {
        rules.add(rule);
        return this;
    }

    // ---------- rule factories ----------

    public static Rule required(String column) {
        return new Rule("required", column, v -> v != null && !v.isBlank());
    }

    /** Stateful: remembers values already seen, so build a new one per run. */
    public static Rule unique(String column) {
        Set<String> seen = new HashSet<>();
        return new Rule("unique", column, v -> v == null || v.isBlank() || seen.add(v.trim()));
    }

    public static Rule numberBetween(String column, double min, double max) {
        return new Rule("range[" + min + "," + max + "]", column, v -> {
            if (v == null || v.isBlank()) return true; // emptiness is the job of required()
            try {
                double d = Double.parseDouble(v.trim());
                return d >= min && d <= max;
            } catch (NumberFormatException e) {
                return false;
            }
        });
    }

    public static Rule matches(String name, String column, String regex) {
        Pattern p = Pattern.compile(regex);
        return new Rule(name, column, v -> v == null || v.isBlank() || p.matcher(v.trim()).matches());
    }

    public static Rule isoDate(String column) {
        return new Rule("iso-date", column, v -> {
            if (v == null || v.isBlank()) return true;
            try {
                LocalDate.parse(v.trim());
                return true;
            } catch (DateTimeParseException e) {
                return false;
            }
        });
    }

    // ---------- validation ----------

    public Report validate(List<String> lines) {
        if (lines.isEmpty()) return new Report(0, List.of(), Map.of());
        List<String> header = parseCsvLine(lines.get(0));
        Map<String, Integer> index = new LinkedHashMap<>();
        for (int i = 0; i < header.size(); i++) index.put(header.get(i).trim(), i);

        for (Rule r : rules) {
            if (!index.containsKey(r.column())) {
                throw new IllegalArgumentException("Unknown column in rule: " + r.column());
            }
        }

        List<Violation> violations = new ArrayList<>();
        Map<String, Integer> byRule = new LinkedHashMap<>();
        int rows = 0;

        for (int lineNo = 1; lineNo < lines.size(); lineNo++) {
            String line = lines.get(lineNo);
            if (line.isBlank()) continue;
            rows++;
            List<String> fields = parseCsvLine(line);
            for (Rule r : rules) {
                int col = index.get(r.column());
                String value = col < fields.size() ? fields.get(col) : null;
                if (!r.check().test(value)) {
                    violations.add(new Violation(lineNo + 1, r.name(), r.column(), value));
                    byRule.merge(r.column() + " · " + r.name(), 1, Integer::sum);
                }
            }
        }
        return new Report(rows, violations, byRule);
    }

    /** Minimal RFC 4180 parser: handles quoted fields, commas and escaped quotes. */
    static List<String> parseCsvLine(String line) {
        List<String> out = new ArrayList<>();
        StringBuilder cur = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (quoted) {
                if (c == '"' && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    cur.append('"');
                    i++;
                } else if (c == '"') {
                    quoted = false;
                } else {
                    cur.append(c);
                }
            } else if (c == '"') {
                quoted = true;
            } else if (c == ',') {
                out.add(cur.toString());
                cur.setLength(0);
            } else {
                cur.append(c);
            }
        }
        out.add(cur.toString());
        return out;
    }

    public static DataQualityValidator customerRules() {
        return new DataQualityValidator()
                .add(required("customer_id"))
                .add(unique("customer_id"))
                .add(required("email"))
                .add(matches("email-format", "email", "^[^@\\s]+@[^@\\s]+\\.[A-Za-z]{2,}$"))
                .add(numberBetween("age", 18, 110))
                .add(isoDate("signup_date"))
                .add(numberBetween("lifetime_value", 0, 1_000_000));
    }

    public static void main(String[] args) throws IOException {
        Path file = Path.of(args.length > 0 ? args[0] : "data/customers.csv");
        Report report = customerRules().validate(Files.readAllLines(file));

        System.out.println("Data Quality Report — " + file.getFileName());
        System.out.println("=".repeat(52));
        System.out.printf("Rows checked     : %d%n", report.rows());
        System.out.printf("Rows with issues : %d%n", report.rowsWithIssues());
        System.out.printf("Pass rate        : %.1f%%%n%n", report.passRate() * 100);
        System.out.println("Violations by rule:");
        report.byRule().forEach((k, v) -> System.out.printf("  %-32s %d%n", k, v));
        System.out.println();
        System.out.println("Detail:");
        for (Violation v : report.violations()) {
            System.out.printf("  line %-3d %-14s %-22s value=\"%s\"%n",
                    v.row(), v.column(), v.rule(), v.value() == null ? "" : v.value());
        }
    }
}
