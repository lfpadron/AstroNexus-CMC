@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Single-file launcher. PowerShell below handles paths and commit messages safely.
set "CMC_UPLOAD_SCRIPT=%~f0"
set "CMC_UPLOAD_MODE=%~1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$source = [IO.File]::ReadAllText($env:CMC_UPLOAD_SCRIPT); & ([scriptblock]::Create(($source -split '(?m)^# POWERSHELL\r?$', 2)[1]))"
set "RESULT_CODE=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RESULT_CODE%
# POWERSHELL
$ErrorActionPreference = 'Stop'
$repoUrl = 'https://github.com/lfpadron/AstroNexus-CMC.git'
$mode = $env:CMC_UPLOAD_MODE
$step = 'Iniciar la operacion'
$temporaryFiles = @()

# Git pathspecs work recursively, including files already tracked or staged.
$blockedGlobs = @(
    '**/.env', '**/.env.*', '**/secrets.toml', '**/credentials.json',
    '**/*.key', '**/*.pem', '**/*.ppk', '**/*.p8', '**/*.p12', '**/*.pfx',
    '**/id_rsa', '**/id_ed25519', '**/id_ecdsa', '**/id_dsa',
    '**/key_astronexus_cmc', '**/key_astronexus_cmc.pub',
    '**/*.db', '**/*.duckdb', '**/*.sqlite', '**/*.sqlite3',
    '**/diff_*.txt', '**/*.patch', '**/*.log', '**/*.tmp', '**/*.part',
    '**/*.zip', '**/*.gz', '**/*.7z', '**/*.tar', '**/*.parquet', '**/*.jsonl',
    '**/.venv/**', '**/venv/**', '**/__pycache__/**', '**/*.pyc',
    '**/.cache/**', '**/.pytest_cache/**', '**/.uv-cache/**', '**/data/**',
    '**/.mypy_cache/**', '**/.ruff_cache/**', '**/.coverage', '**/.coverage.*',
    '**/node_modules/**', '**/.astro/**', '**/backups/**', '**/*.dump',
    '**/.vscode/**', '**/.idea/**', '**/.DS_Store', '**/Thumbs.db',
    '**/reports/local/**', '**/reports/F0.2/candidate-commit.json',
    '**/frontend/public-site/test-results/**', '**/frontend/public-site/playwright-report/**',
    '**/frontend/public-site/reports/**',
    '**/.aws/**', '**/.ssh/**', '**/build/**', '**/dist/**', '**/*.egg-info/**'
)
# Reviewed F3 metrics are immutable evidence, not arbitrary JSONL exports.
# Exceptions require both the exact path and the reviewed Git blob in every scope.
$allowedEvidenceBlobs = @{
    'reports/F3/runs/20261208T044910Z-bccd72de/document-performance-rounds.jsonl' = '99add0d10c4998b842f57f67881bcdd47b9d93c1'
    'reports/F3/runs/20261208T051532Z-b7eb5fdc/document-performance-rounds.jsonl' = '812cb50a1069f8133b5749a577f04eb711fd9a6d'
    'reports/F3/runs/20261208T051808Z-5bf9e141/document-performance-rounds.jsonl' = '9d449cca0a9f0897858f55c1322719d7282f6f99'
}
# The root template is tracked intentionally; no other .env variant is allowed.
$allowedPaths = @('.env.example') + @($allowedEvidenceBlobs.Keys)
$blockedPaths = @($blockedGlobs | ForEach-Object { ':(glob,icase)' + $_ }) +
    @($allowedPaths | ForEach-Object { ':(exclude,literal)' + $_ })
$safePaths = @('.') + @($blockedGlobs | ForEach-Object { ':(exclude,glob,icase)' + $_ })
$blockedNamePattern = '^(?i:' + ((@($blockedGlobs | ForEach-Object {
    [regex]::Escape($_).Replace('\*\*/', '(?:.*/)?').Replace('\*\*', '.*').Replace('\*', '[^/]*')
})) -join '|') + ')$'
$keyPattern = '^[[:space:]]*-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}'

function Invoke-Git {
    param([string[]]$GitArgs)
    & git @GitArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Git fallo con codigo $LASTEXITCODE. Revisa el detalle anterior."
    }
}

function Test-Head {
    & git rev-parse --verify --quiet HEAD *> $null
    if ($LASTEXITCODE -gt 1) { throw 'No se pudo leer HEAD.' }
    return ($LASTEXITCODE -eq 0)
}

function Assert-NoPrivateKeys {
    param([string[]]$Scope)
    $found = @(& git grep -I -l -E -e $keyPattern @Scope -- .)
    $code = $LASTEXITCODE
    if ($code -gt 1) { throw 'No se pudo revisar material PRIVATE KEY.' }
    if ($code -eq 0) {
        $found | ForEach-Object { Write-Host "  Posible clave privada: $_" }
        throw 'Se detecto material PRIVATE KEY. Revisa los archivos y la historia antes de publicar.'
    }
}

function Assert-Paths {
    param([string[]]$Paths)
    # Small CSV fixtures are intentional; downloaded/exported CSV files are not code.
    $badCsv = @($Paths | Where-Object { $_ -match '\.csv$' -and $_ -notmatch '^tests/fixtures/[^/]+\.csv$' })
    if ($badCsv.Count) {
        $badCsv | ForEach-Object { Write-Host "  CSV fuera de fixtures: $_" }
        throw 'Mueve los datos y exportaciones fuera del repositorio.'
    }
}

function Assert-EvidenceBlobs {
    param([string]$Treeish, [string[]]$Paths)
    foreach ($path in $allowedEvidenceBlobs.Keys) {
        if ($Paths -ccontains $path) {
            $blob = Invoke-Git @('rev-parse', '--verify', "${Treeish}:$path")
            if ($blob -cne $allowedEvidenceBlobs[$path]) {
                throw "Evidencia F3 modificada: $path. Solo se permite la version revisada; conserva el original."
            }
        }
    }
}

function Assert-Index {
    $blocked = @(Invoke-Git (@('ls-files', '--cached', '--') + $blockedPaths))
    $ignored = @(Invoke-Git @('ls-files', '--cached', '--ignored', '--exclude-standard'))
    if ($blocked.Count -or $ignored.Count) {
        @($blocked + $ignored) | Sort-Object -Unique | ForEach-Object { Write-Host "  Archivo bloqueado: $_" }
        throw 'Hay datos, caches o archivos privados rastreados. Retiralos del indice antes de publicar.'
    }
    $paths = @(Invoke-Git @('-c', 'core.quotepath=false', 'ls-files', '--cached'))
    Assert-Paths $paths
    Assert-EvidenceBlobs -Treeish '' -Paths $paths
    Assert-NoPrivateKeys @('--cached')
    $entries = @(Invoke-Git @('ls-files', '--stage'))
    $ids = @($entries | ForEach-Object {
        if ($_ -notmatch '^\d+ ([0-9a-f]+) 0\t') { throw 'Hay conflictos sin resolver en el indice.' }
        $Matches[1]
    } | Sort-Object -Unique)
    if ($ids.Count) {
        $sizes = @($ids | & git cat-file '--batch-check=%(objectsize)')
        if ($LASTEXITCODE -ne 0) { throw 'No se pudo revisar el tamano de los archivos preparados.' }
        foreach ($size in $sizes) {
            if ($size -notmatch '^\d+$') { throw 'No se pudo verificar un objeto preparado.' }
            if ([long]$size -ge 95MB) { throw 'Hay un archivo preparado de 95 MiB o mas. Manten los datos fuera de Git.' }
        }
    }
}

function Assert-History {
    if (-not (Test-Head)) { return }
    # Inspect every pending commit, including files added and then deleted.
    $commits = @(Invoke-Git @('rev-list', 'HEAD', '--not', '--remotes=origin'))
    foreach ($commit in $commits) {
        $paths = @(Invoke-Git @('-c', 'core.quotepath=false', 'ls-tree', '-r', '--name-only', $commit))
        $blocked = @($paths | Where-Object { $_ -match $blockedNamePattern -and $_ -cnotin $allowedPaths })
        if ($blocked.Count) {
            $blocked | ForEach-Object { Write-Host "  Bloqueado en ${commit}: $_" }
            throw 'La historia pendiente contiene archivos bloqueados. Limpia la historia antes de publicar.'
        }
        Assert-Paths $paths
        Assert-EvidenceBlobs -Treeish $commit -Paths $paths
        Assert-NoPrivateKeys @($commit)
    }
    $objects = @(Invoke-Git @('rev-list', '--objects', 'HEAD', '--not', '--remotes=origin'))
    if ($objects.Count) {
        $sizes = @($objects | & git cat-file '--batch-check=%(objecttype) %(objectsize) %(rest)')
        if ($LASTEXITCODE -ne 0) { throw 'No se pudo revisar el tamano de la historia pendiente.' }
        foreach ($entry in $sizes) {
            if ($entry -notmatch '^\w+ \d+( |$)') { throw 'No se pudo verificar un objeto de la historia.' }
            if ($entry -match '^blob (\d+) (.*)$' -and [long]$Matches[1] -ge 95MB) {
                throw "Archivo de 95 MiB o mas en la historia: $($Matches[2])"
            }
        }
    }
}

function Show-Help {
    Write-Host @"
AstroNexus CMC - publicar en GitHub
Uso:
  subir_repo.bat            Menu interactivo
  subir_repo.bat check      Prepara y revisa cambios; sin red, commit ni push
  subir_repo.bat push       Prepara, crea commit y sube la rama actual
  subir_repo.bat diff       Guarda diff preparado y sube la rama actual
  subir_repo.bat diff-only  Prepara cambios y guarda diff; sin red, commit ni push
  subir_repo.bat help       Muestra esta ayuda

Destino: $repoUrl
Requiere Git y Windows PowerShell. Usa la identidad y autenticacion de Git.
check y diff-only modifican el indice local (staging); no crean commits.
push y diff publican codigo: usalos solo con autorizacion explicita.
No despliega el portal ni modifica los gates institucionales de F0.2.
Los diffs se guardan en la carpeta temporal del sistema, fuera del proyecto.
Incluye .env.example; excluye .env, respaldos, dependencias y caches.
Solo tres JSONL de metricas F3 revisados tienen excepcion por ruta y hash Git.
Las revisiones por nombres, tamano y claves privadas no detectan todo secreto.
"@
}

try {
    Set-Location -LiteralPath (Split-Path -Parent $env:CMC_UPLOAD_SCRIPT)
    if ($mode -in @('help', '-h', '/?')) { Show-Help; exit 0 }
    if (-not $mode) {
        Write-Host "`nAstroNexus CMC - publicar en GitHub`nRepo: $repoUrl`n"
        Write-Host "1. Subir codigo`n2. Guardar diff y subir codigo`n3. Solo guardar diff`n4. Revisar cambios`n5. Salir"
        switch (Read-Host 'Elige una opcion [1-5]') {
            '1' { $mode = 'push' }
            '2' { $mode = 'diff' }
            '3' { $mode = 'diff-only' }
            '4' { $mode = 'check' }
            '5' { exit 0 }
            default { throw 'Opcion no reconocida.' }
        }
    }
    if ($mode -notin @('check', 'push', 'diff', 'diff-only')) { Show-Help; throw 'Opcion no reconocida.' }
    $publish = $mode -in @('push', 'diff')
    $step = 'Comprobar Git y el repositorio local'
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Instala Git y agregalo a PATH.' }
    if (-not (Test-Path -LiteralPath '.git')) {
        throw 'No hay repositorio local. Conserva la linea base Git de AstroNexus CMC antes de usar este archivo.'
    }
    if ((Invoke-Git @('rev-parse', '--is-inside-work-tree')) -ne 'true') { throw 'Se requiere un repositorio con archivos de trabajo.' }
    $repoRoot = [IO.Path]::GetFullPath((Invoke-Git @('rev-parse', '--show-toplevel')))
    if ($repoRoot -ne (Get-Location).Path) { throw 'Coloca subir_repo.bat en la raiz de AstroNexus CMC.' }
    $branch = Invoke-Git @('symbolic-ref', '--quiet', '--short', 'HEAD')
    if (-not $branch) { throw 'Selecciona una rama antes de publicar; HEAD esta separado.' }

    if ($publish) {
        $step = 'Configurar y consultar origin'
        $remotes = @(Invoke-Git @('remote'))
        if ($remotes -notcontains 'origin') { Invoke-Git @('remote', 'add', 'origin', $repoUrl) | Out-Host }
        $acceptedUrls = @(
            $repoUrl, ($repoUrl -replace '\.git$', ''),
            'git@github.com:lfpadron/AstroNexus-CMC.git', 'git@github.com:lfpadron/AstroNexus-CMC',
            'ssh://git@github.com/lfpadron/AstroNexus-CMC.git', 'ssh://git@github.com/lfpadron/AstroNexus-CMC'
        )
        $urls = @(Invoke-Git @('remote', 'get-url', '--all', 'origin'))
        $pushUrls = @(Invoke-Git @('remote', 'get-url', '--push', '--all', 'origin'))
        foreach ($url in @($urls + $pushUrls)) {
            if ($acceptedUrls -notcontains $url) { throw 'origin apunta a otro destino. Revisa su configuracion antes de publicar.' }
        }
        Invoke-Git @('fetch', '--prune', 'origin') | Out-Host
        & git show-ref --verify --quiet "refs/remotes/origin/$branch"
        if ($LASTEXITCODE -gt 1) { throw 'No se pudo revisar la rama remota.' }
        if ($LASTEXITCODE -eq 0) {
            if (-not (Test-Head)) { throw 'La rama remota ya contiene commits. Clona o integra su historia primero.' }
            & git merge-base --is-ancestor "refs/remotes/origin/$branch" HEAD
            if ($LASTEXITCODE -ne 0) { throw 'La rama remota tiene cambios que faltan aqui. Integra esos cambios antes de volver a subir.' }
        }
    }

    $step = 'Revisar la historia pendiente'
    Assert-History
    $step = 'Preparar y revisar cambios'
    Invoke-Git (@('add', '--all', '--') + $safePaths) | Out-Host
    # Exclusion pathspecs win over inclusions; stage exact exceptions separately.
    foreach ($allowedPath in $allowedPaths) {
        $tracked = @(Invoke-Git @('ls-files', '--cached', '--', $allowedPath))
        if ((Test-Path -LiteralPath $allowedPath) -or $tracked.Count) {
            Invoke-Git @('add', '--all', '--', $allowedPath) | Out-Host
        }
    }
    Assert-Index
    Invoke-Git @('status', '--short') | Out-Host
    if ($mode -in @('diff', 'diff-only')) {
        $step = 'Guardar el diff preparado'
        $diffFile = Join-Path ([IO.Path]::GetTempPath()) ('AstroNexus_CMC_diff_{0}_{1}.patch' -f [DateTime]::UtcNow.ToString('yyyyMMdd_HHmmssZ'), [guid]::NewGuid().ToString('N').Substring(0, 8))
        Invoke-Git @('diff', '--cached', '--no-ext-diff', '--no-textconv', '--binary', "--output=$diffFile") | Out-Host
        Write-Host "Diff guardado en: $diffFile"
    }
    if (-not $publish) { Write-Host 'EXITO: cambios preparados y revisados. No se hizo commit ni push.'; exit 0 }

    $step = 'Crear el commit'
    & git diff --cached --quiet
    $diffCode = $LASTEXITCODE
    if ($diffCode -gt 1) { throw 'No se pudo comprobar el indice.' }
    if ($diffCode -eq 1) {
        $message = Read-Host 'Mensaje de commit [Actualiza AstroNexus CMC]'
        if ([string]::IsNullOrWhiteSpace($message)) { $message = 'Actualiza AstroNexus CMC' }
        $messageFile = [IO.Path]::GetTempFileName()
        $temporaryFiles += $messageFile
        [IO.File]::WriteAllText($messageFile, $message, (New-Object Text.UTF8Encoding($false)))
        Invoke-Git @('commit', '--file', $messageFile) | Out-Host
    }
    if (-not (Test-Head)) { throw 'No hay commits para subir.' }
    # Hooks may modify the index or add commits; inspect the final state again.
    Assert-Index
    Assert-History
    $step = "Subir la rama $branch"
    # Explicit refspec; never force, delete, mirror, merge or rebase automatically.
    Invoke-Git @('-c', 'push.followTags=false', 'push', '-u', 'origin', "refs/heads/${branch}:refs/heads/${branch}") | Out-Host
    Write-Host "EXITO: rama $branch subida a $repoUrl"
    exit 0
} catch {
    Write-Host "`nERROR en el paso: $step" -ForegroundColor Red
    Write-Host $_.Exception.Message
    Write-Host 'Si Git indico un problema de identidad o acceso, revisa user.name/user.email y tu autenticacion en GitHub.'
    exit 1
} finally {
    foreach ($temporaryFile in $temporaryFiles) {
        Remove-Item -LiteralPath $temporaryFile -Force -ErrorAction SilentlyContinue
    }
}
