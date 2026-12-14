import java.util.List;

/** Dependency-free test runner: run with `java -cp out DataQualityValidatorTest`. */
public final class DataQualityValidatorTest {

    private static int passed = 0;

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError("FAILED: " + name);
        passed++;
        System.out.println("  ok  " + name);
    }

    public static void main(String[] args) {
        List<String> csv = List.of(
                "customer_id,email,age,signup_date,lifetime_value",
                "C1,ana@mail.com,34,2024-01-10,1200",
                "C2,bad-email,17,2024-13-01,50",
                "C1,\"luis, jr@mail.com\",40,2024-02-01,-5",
                ",maria@mail.com,29,2024-03-03,300");

        DataQualityValidator.Report r = DataQualityValidator.customerRules().validate(csv);

        check("counts 4 data rows", r.rows() == 4);
        check("clean row passes, 3 rows have issues", r.rowsWithIssues() == 3);
        check("pass rate is 25%", Math.abs(r.passRate() - 0.25) < 1e-9);
        check("duplicate id detected", r.byRule().getOrDefault("customer_id · unique", 0) == 1);
        check("missing id detected", r.byRule().getOrDefault("customer_id · required", 0) == 1);
        check("invalid emails detected", r.byRule().getOrDefault("email · email-format", 0) == 2);
        check("under-age detected", r.byRule().getOrDefault("age · range[18.0,110.0]", 0) == 1);
        check("impossible date detected", r.byRule().getOrDefault("signup_date · iso-date", 0) == 1);
        check("negative value detected",
                r.byRule().getOrDefault("lifetime_value · range[0.0,1000000.0]", 0) == 1);

        check("csv parser keeps quoted comma",
                DataQualityValidator.parseCsvLine("a,\"b,c\",d").equals(List.of("a", "b,c", "d")));
        check("csv parser unescapes quotes",
                DataQualityValidator.parseCsvLine("\"say \"\"hi\"\"\"").equals(List.of("say \"hi\"")));

        boolean threw = false;
        try {
            new DataQualityValidator().add(DataQualityValidator.required("nope")).validate(csv);
        } catch (IllegalArgumentException e) {
            threw = true;
        }
        check("unknown column is rejected", threw);

        System.out.println("\nAll " + passed + " tests passed.");
    }
}
