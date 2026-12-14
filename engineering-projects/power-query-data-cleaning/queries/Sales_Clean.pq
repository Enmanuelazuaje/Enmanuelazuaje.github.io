// Sales_Clean
// Combines every monthly CSV in a folder into one clean, typed fact table for the Power BI model.
// Parameters (create them in Power Query → Manage Parameters):
//   SourceFolder  text   e.g. C:\Data\sales_exports\
let
    // 1. Every CSV in the folder, hidden/temporary files excluded
    Files      = Folder.Files(SourceFolder),
    CsvOnly    = Table.SelectRows(Files, each
                    Text.Lower([Extension]) = ".csv"
                    and not Text.StartsWith([Name], "~")
                    and [Attributes]?[Hidden]? <> true),

    // 2. Parse each file and keep the file name for lineage
    Parsed     = Table.AddColumn(CsvOnly, "Data", each
                    Table.PromoteHeaders(
                        Csv.Document([Content], [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
                        [PromoteAllScalars = true])),
    Combined   = Table.ExpandTableColumn(
                    Table.SelectColumns(Parsed, {"Name", "Data"}),
                    "Data",
                    {"order_id", "order_date", "customer", "city", "product", "qty", "unit_price", "discount"}),
    Renamed    = Table.RenameColumns(Combined, {{"Name", "source_file"}}),

    // 3. Clean text and dates with the reusable functions
    CleanText  = Table.TransformColumns(Renamed, {
                    {"customer", fnCleanText, type nullable text},
                    {"city",     fnCleanText, type nullable text},
                    {"product",  each if _ = null then null else Text.Upper(Text.Trim(_)), type nullable text}}),
    CleanDates = Table.TransformColumns(CleanText, {{"order_date", each fnParseDate(_), type nullable date}}),

    // 4. Numbers: accept "1.234,50" and "1,234.50" and "15%"
    ToNumber   = (t as nullable text) as nullable number =>
                    let s = if t = null then null else Text.Remove(Text.Trim(t), {"$", " ", "%"}),
                        n = if s = null or s = "" then null
                            else try Number.FromText(s, "es-CO") otherwise try Number.FromText(s, "en-US") otherwise null
                    in n,
    Numbers    = Table.TransformColumns(CleanDates, {
                    {"qty",        each ToNumber(_), Int64.Type},
                    {"unit_price", each ToNumber(_), Currency.Type},
                    {"discount",   each let d = ToNumber(_) in if d = null then 0 else if d > 1 then d / 100 else d, Percentage.Type}}),

    // 5. Business rules: flag instead of silently dropping, so the report can show data quality
    Flagged    = Table.AddColumn(Numbers, "dq_issue", each
                    if [order_id] = null or Text.Trim([order_id]) = "" then "missing order_id"
                    else if [order_date] = null then "invalid date"
                    else if [qty] = null or [qty] <= 0 then "invalid quantity"
                    else if [unit_price] = null or [unit_price] < 0 then "invalid price"
                    else null, type nullable text),

    // 6. Remove exact duplicates of the same order line (re-exported files)
    Deduped    = Table.Distinct(Flagged, {"order_id", "product"}),

    // 7. Derived measures-ready columns
    Revenue    = Table.AddColumn(Deduped, "net_revenue",
                    each if [dq_issue] = null then [qty] * [unit_price] * (1 - [discount]) else null, Currency.Type),
    YearMonth  = Table.AddColumn(Revenue, "year_month",
                    each if [order_date] = null then null else Date.ToText([order_date], "yyyy-MM"), type nullable text),

    Final      = Table.TransformColumnTypes(YearMonth, {{"order_id", type text}, {"source_file", type text}})
in
    Final
