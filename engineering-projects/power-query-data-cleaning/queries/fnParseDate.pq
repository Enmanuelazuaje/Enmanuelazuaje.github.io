// fnParseDate
// Parses the date formats that show up in exports from different systems:
//   2026-03-01 · 01/03/2026 (day first, es-CO) · 03/01/2026 (when the culture is en-US) · 20260301 · Excel serial 46082
// Returns null instead of an error, so one bad cell never breaks the refresh.
(value as any, optional culture as nullable text) as nullable date =>
let
    Culture = if culture = null then "es-CO" else culture,
    AsText  = if value = null then null else Text.Trim(Text.From(value)),
    Result  =
        if AsText = null or AsText = "" then null
        else if Value.Is(value, type date) then value
        else if Value.Is(value, type number) then Date.From(value)                       // Excel serial
        else if Text.Length(AsText) = 8 and Value.Is(Value.FromText(AsText), type number) then
            try #date(
                Number.From(Text.Start(AsText, 4)),
                Number.From(Text.Middle(AsText, 4, 2)),
                Number.From(Text.End(AsText, 2))) otherwise null                        // yyyymmdd
        else try Date.FromText(AsText, [Culture = Culture]) otherwise null
in
    Result
