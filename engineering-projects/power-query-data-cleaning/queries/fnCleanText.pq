// fnCleanText
// Trims, collapses repeated spaces, removes non-printable characters and applies Proper Case.
// Returns null for blank values so they count as missing, not as "".
(input as nullable text) as nullable text =>
let
    Source   = if input = null then "" else input,
    NoCtrl   = Text.Clean(Source),
    Trimmed  = Text.Trim(NoCtrl),
    Words    = List.Select(Text.Split(Trimmed, " "), each _ <> ""),
    Joined   = Text.Combine(Words, " "),
    Result   = if Joined = "" then null else Text.Proper(Joined)
in
    Result
