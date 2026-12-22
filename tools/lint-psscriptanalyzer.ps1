# Run with -NoProfile -NonInteractive and an already reviewed PSModulePath.
# Trailing file arguments also work with Windows PowerShell 5.1 -File.
[CmdletBinding(PositionalBinding = $false)]
param(
    [string] $ReportPath,
    [string] $Settings,
    [string] $RequiredVersion,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Path
)

$ErrorActionPreference = 'Stop'
function Get-SourceHash([string] $Name) {
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $digest = $sha256.ComputeHash([IO.File]::ReadAllBytes($Name))
        return [BitConverter]::ToString($digest).Replace('-', '').ToLowerInvariant()
    }
    finally { $sha256.Dispose() }
}

try {
    if (-not $ReportPath -or -not $Path) {
        throw 'Specify a fresh -ReportPath and one or more explicit source files.'
    }
    $destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportPath)
    $import = @{ Name = 'PSScriptAnalyzer'; PassThru = $true }
    if ($PSBoundParameters.ContainsKey('RequiredVersion')) {
        $import.RequiredVersion = $RequiredVersion
    }
    $module = Import-Module @import
    $options = @{ ErrorAction = 'Stop'; WarningAction = 'Stop' }
    if ($PSBoundParameters.ContainsKey('Settings')) {
        $config = Get-Item -LiteralPath $Settings
        if ($config -isnot [IO.FileInfo]) { throw 'Expected an existing settings file.' }
        $options.Settings = $config.FullName
    }

    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    $seen = @{}
    $status = 0
    $files = @(foreach ($inputPath in $Path) {
        $source = Get-Item -LiteralPath $inputPath
        if ($source -isnot [IO.FileInfo] -or $source.Extension -notin '.ps1', '.psm1', '.psd1' -or
            [System.Management.Automation.WildcardPattern]::ContainsWildcardCharacters($source.FullName) -or
            $seen.ContainsKey($source.FullName)) {
            throw "Expected a unique, explicit PowerShell file: $inputPath"
        }
        $name = $source.FullName
        $seen[$name] = $true
        $hash = Get-SourceHash $name

        # Settings may filter ParseError. Also reject host-dependent decoding
        # (notably UTF-8 without a BOM read as ANSI by Windows PowerShell).
        $tokens = $parseErrors = $null
        $ast = [System.Management.Automation.Language.Parser]::ParseFile($name, [ref]$tokens, [ref]$parseErrors)
        if ($parseErrors -or -not $ast.Extent.StartScriptPosition.GetFullScript().Equals([IO.File]::ReadAllText($name, $utf8))) {
            throw "Invalid or inconsistently decoded PowerShell source: $name"
        }

        $records = PSScriptAnalyzer\Invoke-ScriptAnalyzer -Path $name @options
        $diagnostics = @(foreach ($record in $records) {
            $extent = $record.Extent
            if ($record.Severity.ToString() -cnotin 'Information', 'Info', 'Warning', 'Error' -or
                $record.ScriptPath -ne $name -or $extent.File -ne $name -or
                $record.Line -ne $extent.StartLineNumber -or $record.Column -ne $extent.StartColumnNumber) {
                throw "Unsupported or inconsistent PSScriptAnalyzer diagnostic: $name"
            }
            $status = 1
            @{
                ScriptPath = $record.ScriptPath
                RuleName = $record.RuleName
                Severity = $record.Severity.ToString()
                Message = $record.Message
                Extent = @{
                    File = $extent.File
                    StartLineNumber = $extent.StartLineNumber
                    StartColumnNumber = $extent.StartColumnNumber
                    EndLineNumber = $extent.EndLineNumber
                    EndColumnNumber = $extent.EndColumnNumber
                }
            }
        })
        if ((Get-SourceHash $name) -ne $hash) {
            throw "PowerShell source changed during analysis: $name"
        }
        @{ path = $name; sha256 = $hash; diagnostics = $diagnostics }
    })
    $report = @{
        powershell_host = @{ edition = $PSVersionTable.PSEdition; version = $PSVersionTable.PSVersion.ToString() }
        version = $module.Version.ToString()
        complete = $true
        files = $files
    }
    $bytes = $utf8.GetBytes((ConvertTo-Json -InputObject $report -Depth 8 -Compress))
    $stream = [IO.File]::Open($destination, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
    try { $stream.Write($bytes, 0, $bytes.Length) }
    finally { $stream.Dispose() }
    exit $status
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
