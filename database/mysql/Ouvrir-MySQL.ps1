[CmdletBinding()]
param(
    [string]$AtelierDirectory,
    [string]$MySqlHome = $env:INTRACORE_MYSQL_HOME,
    [switch]$ServeurSeul,
    [switch]$Verifier
)

$ErrorActionPreference = 'Stop'
if (!$AtelierDirectory) {
    if (!$env:LOCALAPPDATA) { throw 'LOCALAPPDATA est introuvable.' }
    $AtelierDirectory = Join-Path $env:LOCALAPPDATA 'IntraCore/mysql-atelier'
}
if (!(Test-Path -LiteralPath $AtelierDirectory -PathType Container)) {
    throw "Dossier de l'atelier MySQL absent : $AtelierDirectory"
}
$atelier = (Get-Item -LiteralPath $AtelierDirectory).FullName
$configuration = Join-Path $atelier 'serveur.ini'
$profil = Join-Path $atelier 'connexion.ini'
foreach ($chemin in @($configuration, $profil)) {
    if (!(Test-Path -LiteralPath $chemin -PathType Leaf)) {
        throw "Configuration MySQL absente : $chemin"
    }
}

$contenu = Get-Content -LiteralPath $configuration -Raw
if ($contenu -notmatch '(?m)^\s*port\s*=\s*(\d+)\s*(?:[#;].*)?$') {
    throw "Port MySQL absent de $configuration."
}
$port = [int]$Matches[1]
if ($port -lt 1 -or $port -gt 65535) { throw "Port MySQL invalide : $port" }

if (!$MySqlHome) {
    $installations = @(Get-ChildItem -LiteralPath $atelier -Directory |
        Where-Object Name -Match '^mysql-8\.4\.\d+-winx64$' |
        Sort-Object { [version]($_.Name -replace '^mysql-(.*)-winx64$', '$1') } -Descending)
    if (!$installations.Count) { throw "Installation MySQL 8.4 introuvable dans $atelier." }
    $MySqlHome = $installations[0].FullName
    if (!$Verifier) {
        $ecoutes = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
        foreach ($ecoute in $ecoutes) {
            $actif = Get-Process -Id $ecoute.OwningProcess -ErrorAction SilentlyContinue
            foreach ($installation in $installations) {
                if ($actif -and $actif.Path -eq (Join-Path $installation.FullName 'bin/mysqld.exe')) {
                    $MySqlHome = $installation.FullName
                }
            }
        }
    }
}

if (!(Test-Path -LiteralPath $MySqlHome -PathType Container)) {
    throw "Installation MySQL introuvable : $MySqlHome"
}
$mysql = (Get-Item -LiteralPath $MySqlHome).FullName
$client = Join-Path $mysql 'bin/mysql.exe'
$serveur = Join-Path $mysql 'bin/mysqld.exe'
foreach ($binaire in @($client, $serveur)) {
    if (!(Test-Path -LiteralPath $binaire -PathType Leaf)) {
        throw "Binaire MySQL absent : $binaire"
    }
}
$version = & $client --no-defaults --version
if ($LASTEXITCODE -ne 0 -or $version -notmatch '\b8\.4\.\d+\b') {
    throw "Le client de $mysql doit etre compatible avec MySQL 8.4."
}

if ($Verifier) {
    [pscustomobject]@{ DossierMySQL = $mysql; Client = $client; Serveur = $serveur; Port = $port }
    return
}

function Test-AtelierListener {
    $ecoutes = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    foreach ($ecoute in $ecoutes) {
        $actif = Get-Process -Id $ecoute.OwningProcess -ErrorAction SilentlyContinue
        if (!$actif -or $actif.Path -ne $serveur -or $ecoute.LocalAddress -ne '127.0.0.1') {
            throw "Le port $port est deja utilise par un autre serveur."
        }
    }
    return ($ecoutes.Count -gt 0)
}

if (!(Test-AtelierListener)) {
    $arguments = @('--defaults-file="' + $configuration + '"'; '--basedir="' + $mysql + '"')
    $processus = Start-Process -FilePath $serveur -ArgumentList $arguments -WindowStyle Hidden -PassThru
    $limite = [DateTime]::UtcNow.AddSeconds(35)
    while (!(Test-AtelierListener)) {
        $processus.Refresh()
        if ($processus.HasExited) { throw "MySQL a quitte avec le code $($processus.ExitCode)." }
        if ([DateTime]::UtcNow -ge $limite) { throw "MySQL ne repond pas sur le port $port." }
        Start-Sleep -Milliseconds 400
    }
}

if (!$ServeurSeul) {
    & $client ('--defaults-file=' + $profil) --host=127.0.0.1 "--port=$port"
    exit $LASTEXITCODE
}
