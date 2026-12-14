# Data Quality Validator (Java 17)

Checks a CSV file against business rules **before** it feeds a report, and explains every failure.

Rules included: `required`, `unique`, numeric `range`, regex `matches` (e.g. email format) and `iso-date`
(rejects impossible dates like `2024-02-30`). Rules are plain lambdas, so adding a new one is one line.

```bash
javac -d out src/*.java
java -cp out DataQualityValidatorTest          # 12 tests
java -cp out DataQualityValidator data/customers.csv
```

Sample output:

```
Rows checked     : 12
Rows with issues : 9
Pass rate        : 25.0%
  line 6   signup_date    iso-date     value="2024-02-30"
  line 7   customer_id    unique       value="C002"
```

**Concepts:** records, functional interfaces, stateful predicates, an RFC 4180 CSV parser with quoted fields.
