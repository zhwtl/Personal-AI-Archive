param(
    [Parameter(Mandatory = $true)][string]$SchemaPath
)

$ErrorActionPreference = 'Stop'

function Get-SchemaIssues {
    param([Parameter(Mandatory = $true)]$Result)

    $found = @()
    if ($Result.HasErrors) {
        foreach ($entry in $Result.Errors.GetEnumerator()) {
            $found += [pscustomobject]@{
                code = "schema_violation"
                location = $Result.InstanceLocation.ToString()
                schema_location = $Result.SchemaLocation.ToString()
                message = "$($entry.Key): $($entry.Value)"
            }
        }
    }
    foreach ($detail in $Result.Details) {
        $found += Get-SchemaIssues -Result $detail
    }
    return $found
}

try {
    Add-Type -Path (Join-Path $PSHOME 'JsonSchema.Net.dll')
    $schemaText = [IO.File]::ReadAllText($SchemaPath)
    $recordText = [Console]::In.ReadToEnd()
    if ([string]::IsNullOrWhiteSpace($recordText)) {
        throw 'record JSON must be provided on standard input'
    }
    $schema = [Json.Schema.JsonSchema]::FromText($schemaText)
    $node = [System.Text.Json.Nodes.JsonNode]::Parse($recordText)
    $options = [Json.Schema.EvaluationOptions]::new()
    $options.EvaluateAs = [Json.Schema.SpecVersion]::Draft202012
    $options.OutputFormat = [Json.Schema.OutputFormat]::List
    $options.RequireFormatValidation = $true
    $options.OnlyKnownFormats = $true
    $result = $schema.Evaluate($node, $options)
    $issues = @(Get-SchemaIssues -Result $result)
    [pscustomobject]@{
        schema_valid = [bool]$result.IsValid
        issues = $issues
    } | ConvertTo-Json -Depth 8 -Compress
}
catch {
    [pscustomobject]@{
        schema_valid = $false
        issues = @([pscustomobject]@{
            code = "schema_validation_infrastructure_error"
            location = ""
            schema_location = ""
            message = $_.Exception.Message
        })
    } | ConvertTo-Json -Depth 8 -Compress
}
