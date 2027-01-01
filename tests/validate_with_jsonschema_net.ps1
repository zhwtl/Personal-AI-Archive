param(
    [Parameter(Mandatory = $true)][string]$CasesFile,
    [Parameter(Mandatory = $true)][string]$SchemaDirectory
)

$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSHOME 'JsonSchema.Net.dll')

$meta = [Json.Schema.MetaSchemas]::Draft202012
$options = [Json.Schema.EvaluationOptions]::new()
$options.EvaluateAs = [Json.Schema.SpecVersion]::Draft202012
$options.OutputFormat = [Json.Schema.OutputFormat]::Flag
$options.RequireFormatValidation = $true
$options.OnlyKnownFormats = $true

$failures = [System.Collections.Generic.List[string]]::new()
$schemaResults = @()
$compiled = @{}

foreach ($file in (Get-ChildItem -LiteralPath $SchemaDirectory -Filter '*.json' | Sort-Object Name)) {
    $raw = [IO.File]::ReadAllText($file.FullName)
    $node = [System.Text.Json.Nodes.JsonNode]::Parse($raw)
    $result = $meta.Evaluate($node, $options)
    $schemaResults += [pscustomobject]@{ name = $file.Name; passed = $result.IsValid }
    if (-not $result.IsValid) {
        $failures.Add("META $($file.Name): $($result.Errors.GetEnumerator() | Out-String)")
    }
    $compiled[$file.Name] = [Json.Schema.JsonSchema]::FromText($raw)
}

$sampleResults = @()
foreach ($case in (ConvertFrom-Json ([IO.File]::ReadAllText($CasesFile)) -Depth 100)) {
    $docJson = $case.document | ConvertTo-Json -Depth 100 -Compress
    $actual = $compiled[$case.schema].Evaluate([System.Text.Json.Nodes.JsonNode]::Parse($docJson), $options).IsValid
    $passed = ($actual -eq [bool]$case.expect_valid)
    $sampleResults += [pscustomobject]@{ schema = $case.schema; name = $case.name; expected = [bool]$case.expect_valid; actual = [bool]$actual; passed = $passed }
    if (-not $passed) {
        $failures.Add("SAMPLE $($case.schema) $($case.name): expected=$($case.expect_valid) actual=$actual")
    }
}

[pscustomobject]@{
    metaschema_total = $schemaResults.Count
    metaschema_passed = @($schemaResults | Where-Object passed).Count
    sample_total = $sampleResults.Count
    sample_passed = @($sampleResults | Where-Object passed).Count
    failures = @($failures)
} | ConvertTo-Json -Depth 6 -Compress
