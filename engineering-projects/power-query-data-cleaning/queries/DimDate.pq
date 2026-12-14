// DimDate
// Calendar dimension that always covers the full range of Sales_Clean, with fiscal year support.
// Parameter: FiscalYearStartMonth  number  (1 = calendar year, 7 = July)
let
    Dates      = List.RemoveNulls(Sales_Clean[order_date]),
    StartDate  = Date.StartOfYear(List.Min(Dates)),
    EndDate    = Date.EndOfYear(List.Max(Dates)),
    DayCount   = Duration.Days(EndDate - StartDate) + 1,
    DateList   = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    AsTable    = Table.FromList(DateList, Splitter.SplitByNothing(), {"date"}, null, ExtraValues.Error),
    Typed      = Table.TransformColumnTypes(AsTable, {{"date", type date}}),
    WithCols   = Table.AddColumn(Typed, "attrs", each [
                    year         = Date.Year([date]),
                    month        = Date.Month([date]),
                    month_name   = Date.ToText([date], "MMMM", "es-CO"),
                    quarter      = "Q" & Text.From(Date.QuarterOfYear([date])),
                    iso_week     = Number.RoundDown((Date.DayOfYear(Date.AddDays([date], -Date.DayOfWeek([date], Day.Monday) + 3)) - 1) / 7) + 1,
                    weekday      = Date.DayOfWeekName([date], "es-CO"),
                    is_weekend   = Date.DayOfWeek([date], Day.Monday) >= 5,
                    fiscal_year  = if Date.Month([date]) >= FiscalYearStartMonth and FiscalYearStartMonth > 1
                                   then Date.Year([date]) + 1 else Date.Year([date]),
                    year_month   = Date.ToText([date], "yyyy-MM")
                 ]),
    Expanded   = Table.ExpandRecordColumn(WithCols, "attrs",
                    {"year", "month", "month_name", "quarter", "iso_week", "weekday", "is_weekend", "fiscal_year", "year_month"}),
    Final      = Table.TransformColumnTypes(Expanded, {
                    {"year", Int64.Type}, {"month", Int64.Type}, {"iso_week", Int64.Type},
                    {"fiscal_year", Int64.Type}, {"is_weekend", type logical}})
in
    Final
