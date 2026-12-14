# Local launcher regression checks. No network or changes to the project's index/refs.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$run = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ') + '-git-upload-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$reportDir = Join-Path $root "reports/F3.1/runs/$run"
$fixtureRoot = Join-Path $root ".cache/git-upload/$run"
$utf8 = New-Object Text.UTF8Encoding($false)
$results = New-Object 'System.Collections.Generic.List[object]'
$evidencePaths = @(
    'reports/F3/runs/20261208T044910Z-bccd72de/document-performance-rounds.jsonl',
    'reports/F3/runs/20261208T051532Z-b7eb5fdc/document-performance-rounds.jsonl',
    'reports/F3/runs/20261208T051808Z-5bf9e141/document-performance-rounds.jsonl'
)

function Write-Text {
    param([string]$Path, [string]$Content)
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $Path))
    [IO.File]::WriteAllText($Path, $Content, $utf8)
}

function Invoke-FixtureGit {
    param([string]$Directory, [string[]]$GitArgs)
    $output = @(& git -C $Directory @GitArgs 2>&1)
    if ($LASTEXITCODE -ne 0) { throw 'Fixture Git command failed.' }
    return $output
}

function New-Fixture {
    param([string]$Name)
    $directory = Join-Path $fixtureRoot $Name
    [void][IO.Directory]::CreateDirectory($directory)
    Invoke-FixtureGit $directory @('init', '--quiet', '--initial-branch=main') | Out-Null
    Invoke-FixtureGit $directory @('config', 'user.name', 'Synthetic launcher test') | Out-Null
    Invoke-FixtureGit $directory @('config', 'user.email', 'launcher@example.test') | Out-Null
    Invoke-FixtureGit $directory @('config', 'commit.gpgsign', 'false') | Out-Null
    Invoke-FixtureGit $directory @('config', 'core.autocrlf', 'false') | Out-Null
    Invoke-FixtureGit $directory @('config', 'core.hooksPath', (Join-Path $directory 'empty-hooks')) | Out-Null
    Copy-Item -LiteralPath (Join-Path $root 'subir_repo.bat') -Destination $directory
    Write-Text (Join-Path $directory '.env.example') "SYNTHETIC_TEMPLATE=`n"
    return $directory
}

function Invoke-Launcher {
    param([string]$Directory, [string]$Mode = 'check')
    $output = @(& (Join-Path $Directory 'subir_repo.bat') $Mode 2>&1)
    return @{ code = $LASTEXITCODE; text = ($output -join "`n") }
}

function Assert-Result {
    param($Result, [int]$Code, [string]$Pattern)
    if ($Result.code -ne $Code -or $Result.text -notmatch $Pattern) {
        # Do not copy launcher output or file contents into the report.
        throw "Unexpected launcher result (exit $($Result.code), expected $Code)."
    }
}

function Test-Case {
    param([string]$Id, [string]$Command, [scriptblock]$Body)
    try {
        & $Body
        $results.Add(@{ id = $Id; status = 'PASS'; command = $Command })
        Write-Host "$Id PASS"
    } catch {
        $results.Add(@{ id = $Id; status = 'FAIL'; command = $Command; error_type = $_.Exception.GetType().Name })
        Write-Host "$Id FAIL" -ForegroundColor Red
    }
}

foreach ($name in @('GIT_INDEX_FILE', 'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES')) {
    if ([Environment]::GetEnvironmentVariable($name)) { throw "Run without $name overrides." }
}
[void][IO.Directory]::CreateDirectory($reportDir)
[void][IO.Directory]::CreateDirectory($fixtureRoot)
$headBefore = (Invoke-FixtureGit $root @('rev-parse', 'HEAD')) -join ''
$indexBefore = (Get-FileHash -LiteralPath (Join-Path $root '.git/index')).Hash
$evidenceBefore = @($evidencePaths | ForEach-Object { (Get-FileHash -LiteralPath (Join-Path $root $_)).Hash })

Test-Case 'BAT-F3-001' 'PowerShell parser; subir_repo.bat help' {
    $source = [IO.File]::ReadAllText((Join-Path $root 'subir_repo.bat'))
    $tokens = $null
    $errors = $null
    [void][Management.Automation.Language.Parser]::ParseInput(($source -split '(?m)^# POWERSHELL\r?$', 2)[1], [ref]$tokens, [ref]$errors)
    if ($errors.Count) { throw 'Invalid PowerShell syntax.' }
    Assert-Result (Invoke-Launcher $root 'help') 0 'Solo tres JSONL'
}

Test-Case 'BAT-F3-002' 'Validate reviewed JSONL schema without printing contents' {
    $operations = @('list', 'metadata_search', 'text_search', 'detail', 'history', 'pending', 'metrics', 'export', 'text_extraction', 'reconciliation')
    $numericFields = @('seconds', 'queries', 'initial_rss_bytes', 'final_rss_bytes', 'sampled_peak_rss_bytes', 'bytes')
    foreach ($path in $evidencePaths) {
        $rows = @(Get-Content -LiteralPath (Join-Path $root $path) | ForEach-Object { ConvertFrom-Json $_ })
        if ($rows.Count -ne 30) { throw 'Unexpected metric count.' }
        foreach ($row in $rows) {
            if ($row.operation -cnotin $operations -or $row.status -cne 'PASS') { throw 'Unexpected metric label.' }
            foreach ($property in $row.PSObject.Properties) {
                if ($property.Name -cin @('operation', 'status')) { continue }
                if ($property.Name -cnotin $numericFields -or $property.Value -is [string] -or $null -eq $property.Value -or $property.Value -is [bool]) {
                    throw 'Unexpected metric field.'
                }
                if ($property.Value -isnot [ValueType] -or [double]$property.Value -lt 0) { throw 'Unexpected metric type.' }
            }
        }
    }
}

Test-Case 'BAT-F3-003' 'subir_repo.bat check (real project; isolated index and objects)' {
    $env:GIT_INDEX_FILE = Join-Path $fixtureRoot 'project-index'
    $env:GIT_OBJECT_DIRECTORY = Join-Path $fixtureRoot 'project-objects'
    $env:GIT_ALTERNATE_OBJECT_DIRECTORIES = Join-Path $root '.git/objects'
    [void][IO.Directory]::CreateDirectory($env:GIT_OBJECT_DIRECTORY)
    Copy-Item -LiteralPath (Join-Path $root '.git/index') -Destination $env:GIT_INDEX_FILE
    try {
        Assert-Result (Invoke-Launcher $root) 0 'EXITO: cambios preparados'
        $staged = @(Invoke-FixtureGit $root @('ls-files', '--cached'))
        foreach ($path in $evidencePaths + @('.env.example')) {
            if ($staged -cnotcontains $path) { throw 'Expected file missing from isolated index.' }
        }
        if ($staged -match '(^|/)(\.env|\.cache)(/|$)') { throw 'Private files staged.' }
    } finally {
        $env:GIT_INDEX_FILE = $null
        $env:GIT_OBJECT_DIRECTORY = $null
        $env:GIT_ALTERNATE_OBJECT_DIRECTORIES = $null
    }
}

$allowed = New-Fixture 'reviewed evidence with spaces'
foreach ($path in $evidencePaths) {
    $destination = Join-Path $allowed $path
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $destination))
    Copy-Item -LiteralPath (Join-Path $root $path) -Destination $destination
}
Test-Case 'BAT-F3-004' 'subir_repo.bat check (exact reviewed files, staging)' {
    Assert-Result (Invoke-Launcher $allowed) 0 'EXITO: cambios preparados'
    $staged = @(Invoke-FixtureGit $allowed @('ls-files', '--cached'))
    foreach ($path in $evidencePaths) {
        if ($staged -cnotcontains $path) { throw 'Reviewed file was excluded.' }
    }
}
Invoke-FixtureGit $allowed @('commit', '--quiet', '-m', 'Synthetic reviewed evidence') | Out-Null
Test-Case 'BAT-F3-005' 'subir_repo.bat check (exact reviewed files in pending history)' {
    Assert-Result (Invoke-Launcher $allowed) 0 'EXITO: cambios preparados'
}
Test-Case 'BAT-F3-006' 'subir_repo.bat diff-only (synthetic fixture)' {
    Write-Text (Join-Path $allowed 'README.txt') "Synthetic change`n"
    $result = Invoke-Launcher $allowed 'diff-only'
    Assert-Result $result 0 'Diff guardado en:'
    if ($result.text -notmatch 'Diff guardado en: ([^\r\n]+)') { throw 'Missing patch path.' }
    if (-not (Test-Path -LiteralPath $Matches[1])) { throw 'Patch was not created.' }
}
Test-Case 'BAT-F3-007' 'subir_repo.bat check (modified reviewed file in index)' {
    [IO.File]::AppendAllText((Join-Path $allowed $evidencePaths[0]), "{}`n", $utf8)
    Assert-Result (Invoke-Launcher $allowed) 1 'Evidencia F3 modificada:'
}
Invoke-FixtureGit $allowed @('commit', '--quiet', '-m', 'Synthetic changed evidence') | Out-Null
Copy-Item -LiteralPath (Join-Path $root $evidencePaths[0]) -Destination (Join-Path $allowed $evidencePaths[0])
Invoke-FixtureGit $allowed @('add', '--all') | Out-Null
Invoke-FixtureGit $allowed @('commit', '--quiet', '-m', 'Synthetic restored evidence') | Out-Null
Test-Case 'BAT-F3-008' 'subir_repo.bat check (modified evidence in older commit; latest restored)' {
    Assert-Result (Invoke-Launcher $allowed) 1 'Evidencia F3 modificada:'
}

$blocked = New-Fixture 'unreviewed jsonl'
Write-Text (Join-Path $blocked 'reports/F3/runs/unreviewed/document-performance-rounds.jsonl') "{}`n"
Test-Case 'BAT-F3-009' 'subir_repo.bat check (new unreviewed JSONL excluded)' {
    Assert-Result (Invoke-Launcher $blocked) 0 'EXITO: cambios preparados'
    if (@(Invoke-FixtureGit $blocked @('ls-files', '--cached', '*.jsonl')).Count) { throw 'Unreviewed JSONL staged.' }
}
Invoke-FixtureGit $blocked @('add', '--all') | Out-Null
Test-Case 'BAT-F3-010' 'git add unreviewed JSONL; subir_repo.bat check' {
    Assert-Result (Invoke-Launcher $blocked) 1 'Archivo bloqueado:'
}
Invoke-FixtureGit $blocked @('commit', '--quiet', '-m', 'Synthetic unreviewed evidence') | Out-Null
Invoke-FixtureGit $blocked @('rm', '--quiet', '--', 'reports/F3/runs/unreviewed/document-performance-rounds.jsonl') | Out-Null
Invoke-FixtureGit $blocked @('commit', '--quiet', '-m', 'Synthetic later deletion') | Out-Null
Test-Case 'BAT-F3-011' 'subir_repo.bat check (blocked JSONL added then removed from history)' {
    Assert-Result (Invoke-Launcher $blocked) 1 'Bloqueado en'
}

$private = New-Fixture 'private files'
Write-Text (Join-Path $private '.env') "SYNTHETIC_TEST_ONLY=1`n"
Invoke-FixtureGit $private @('add', '--force', '--', '.env') | Out-Null
Test-Case 'BAT-F3-012' 'git add -f .env; subir_repo.bat check (synthetic fixture)' {
    Assert-Result (Invoke-Launcher $private) 1 'Archivo bloqueado: .env'
}
Invoke-FixtureGit $private @('commit', '--quiet', '-m', 'Synthetic private file') | Out-Null
Invoke-FixtureGit $private @('rm', '--quiet', '--', '.env') | Out-Null
Invoke-FixtureGit $private @('commit', '--quiet', '-m', 'Synthetic private file deletion') | Out-Null
Test-Case 'BAT-F3-013' 'subir_repo.bat check (.env added then removed from history)' {
    Assert-Result (Invoke-Launcher $private) 1 'Bloqueado en'
}
$key = New-Fixture 'synthetic key marker'
Write-Text (Join-Path $key 'sample.txt') "-----BEGIN PRIVATE KEY-----`nINVALID SYNTHETIC MARKER ONLY`n"
Test-Case 'BAT-F3-014' 'subir_repo.bat check (invalid synthetic private-key marker)' {
    Assert-Result (Invoke-Launcher $key) 1 'Posible clave privada:'
}

$sshFiles = @('key_astronexus_cmc', 'key_astronexus_cmc.pub')
Test-Case 'BAT-F3.1-001' 'git check-ignore --no-index (local SSH pair)' {
    $ignored = @(Invoke-FixtureGit $root (@('check-ignore', '--no-index', '--') + $sshFiles))
    if (Compare-Object $sshFiles $ignored) { throw 'SSH filenames missing from ignore rules.' }
}

# Exercise the launcher independently of .gitignore, using only synthetic files.
$sshFixture = New-Fixture 'synthetic SSH filenames'
foreach ($name in $sshFiles) {
    Write-Text (Join-Path $sshFixture $name) "SYNTHETIC FILENAME TEST ONLY`n"
}
Test-Case 'BAT-F3.1-002' 'subir_repo.bat diff-only (exclude SSH pair before staging)' {
    $result = Invoke-Launcher $sshFixture 'diff-only'
    Assert-Result $result 0 'Diff guardado en:'
    if ($result.text -notmatch 'Diff guardado en: ([^\r\n]+)') { throw 'Missing patch path.' }
    $patch = $Matches[1]
    if (Select-String -LiteralPath $patch -SimpleMatch 'diff --git a/key_astronexus_cmc' -Quiet) {
        throw 'SSH filename in patch.'
    }
    if (@(Invoke-FixtureGit $sshFixture (@('ls-files', '--cached', '--') + $sshFiles)).Count) {
        throw 'SSH filenames staged.'
    }
}
Test-Case 'BAT-F3.1-003' 'git add -f SSH pair and check (synthetic fixture)' {
    Invoke-FixtureGit $sshFixture (@('add', '--force', '--') + $sshFiles) | Out-Null
    $result = Invoke-Launcher $sshFixture
    foreach ($name in $sshFiles) {
        Assert-Result $result 1 ('(?m)Archivo bloqueado: ' + [regex]::Escape($name) + '\r?$')
    }
}
Test-Case 'BAT-F3.1-004' 'subir_repo.bat check (synthetic SSH filenames in pending history)' {
    Invoke-FixtureGit $sshFixture @('commit', '--quiet', '-m', 'Synthetic SSH filename test') | Out-Null
    Assert-Result (Invoke-Launcher $sshFixture) 1 'Bloqueado en'
}

Test-Case 'BAT-F3-015' 'Compare HEAD, index SHA-256 and original evidence SHA-256 before/after' {
    if (((Invoke-FixtureGit $root @('rev-parse', 'HEAD')) -join '') -cne $headBefore) { throw 'HEAD changed.' }
    if ((Get-FileHash -LiteralPath (Join-Path $root '.git/index')).Hash -cne $indexBefore) { throw 'Project index changed.' }
    $after = @($evidencePaths | ForEach-Object { (Get-FileHash -LiteralPath (Join-Path $root $_)).Hash })
    if (($after -join ',') -cne ($evidenceBefore -join ',')) { throw 'Evidence changed.' }
}

$results.Add(@{ id = 'BAT-F3-016'; status = 'NOT RUN'; command = 'Real fetch/commit/push'; reason = 'No publication requested.' })
$results.Add(@{ id = 'BAT-F3-017'; status = 'NOT RUN'; command = 'uv sync --locked; uv run pytest; Ruff; mypy; Django/migrations; Astro; Compose; Playwright/axe; dependency audits'; reason = 'Launcher-only change; application and historical validation unchanged.' })
$report = @{
    run_id = $run
    timestamp_utc = [DateTime]::UtcNow.ToString('o')
    head = $headBefore
    launcher_sha256 = (Get-FileHash -LiteralPath (Join-Path $root 'subir_repo.bat')).Hash
    results = @($results.ToArray())
}
Write-Text (Join-Path $reportDir 'git-upload-validation.json') ($report | ConvertTo-Json -Depth 8)
Write-Host "Evidence: reports/F3.1/runs/$run/git-upload-validation.json"
if (@($results | Where-Object { $_.status -eq 'FAIL' }).Count) { exit 1 }
