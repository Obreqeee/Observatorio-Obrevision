# Suite Colbun / ObreVision - lanzador del instalador de Windows.
# Busca Python 3.11 de 64 bits y abre instalador\windows\instalar.py.
# 20-12: la ruta de Python ya no se lee de la consola (se rompia con tildes en el usuario,
# p. ej. C:\Users\Sebastian con tilde) y los mensajes de error de py.exe ya no cortan el script.
$ErrorActionPreference = 'Stop'
$raiz = $PSScriptRoot
$instalar = Join-Path $raiz 'instalador\windows\instalar.py'
$registro = Join-Path $raiz 'runtime_instalador\preparar_windows.log'

function Log([string]$texto) {
    try {
        $dir = Split-Path -Parent $registro
        if (!(Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
        Add-Content -LiteralPath $registro -Encoding UTF8 -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $texto)
    } catch { }
}

function Test-Python311([string[]]$comando) {
    # Con 'Stop', en PowerShell 5.1 cualquier texto en stderr de un programa corta el script: aqui se usa 'Continue'.
    # El codigo de prueba no lleva comillas dobles: PowerShell 5.1 las rompe al pasarlas a un programa.
    $antes = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $exe = $comando[0]
        $previos = @()
        if ($comando.Count -gt 1) { $previos = $comando[1..($comando.Count - 1)] }
        & $exe @previos -c 'import sys; sys.exit(0 if sys.version_info[:2]==(3,11) and sys.maxsize>2**32 else 3)' *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $antes
    }
}

function Find-Python311 {
    # Devuelve el comando como lista: @(programa, argumentos previos...). Nunca se pasa la ruta por la consola.
    $py = Get-Command py.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($py -and (Test-Python311 @($py.Source, '-3.11-64'))) { return ,@($py.Source, '-3.11-64') }
    $candidatos = @()
    foreach ($c in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
        if ($c.Source -notlike '*\WindowsApps\*') { $candidatos += $c.Source }
    }
    $candidatos += (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe')
    if ($env:ProgramFiles) { $candidatos += (Join-Path $env:ProgramFiles 'Python311\python.exe') }
    $candidatos += 'C:\Python311\python.exe'
    foreach ($ruta in $candidatos) {
        if ($ruta -and (Test-Path -LiteralPath $ruta) -and (Test-Python311 @($ruta))) { return ,@($ruta) }
    }
    return $null
}

try {
    Log ('---- inicio ' + ($args -join ' '))
    if (!(Test-Path -LiteralPath $instalar)) { throw 'No se encuentra instalador\windows\instalar.py junto a este archivo.' }
    $python = Find-Python311
    if (!$python) {
        if ($args -contains 'verificar' -or $args -contains 'accesos' -or $args -contains 'accesos-local') {
            throw 'No se encontro Python 3.11 de 64 bits; ejecuta INSTALAR_WINDOWS primero.'
        }
        $r = Read-Host 'Falta Python 3.11 de 64 bits. Instalar con WinGet? [S/n]'
        if ($r -match '^(n|no)$') { throw 'Instalacion cancelada.' }
        if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
            throw 'WinGet no disponible. Instala App Installer o Python 3.11 x64 desde python.org.'
        }
        $ErrorActionPreference = 'Continue'
        & winget.exe install --id Python.Python.3.11 --exact --source winget --architecture x64 --silent --accept-package-agreements --accept-source-agreements
        $codigo = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($codigo -ne 0) { throw "WinGet devolvio $codigo." }
        $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
        $python = Find-Python311
        if (!$python) { throw 'Python instalado pero aun no detectado. Abre nuevamente el instalador.' }
    }
    Log ('Python: ' + ($python -join ' '))
    $exe = $python[0]
    $previos = @()
    if ($python.Count -gt 1) { $previos = $python[1..($python.Count - 1)] }
    $ErrorActionPreference = 'Continue'
    & $exe @previos -X utf8 $instalar @args
    $codigo = $LASTEXITCODE
    Log "fin: instalar.py devolvio $codigo"
    exit $codigo
} catch {
    Log ('ERROR ' + $_.Exception.Message)
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Detalle en: $registro"
    exit 1
}
