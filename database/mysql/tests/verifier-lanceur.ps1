param([Parameter(Mandatory)][string]$InstallationMysql)

$ErrorActionPreference = 'Stop'
$lanceur = Join-Path $PSScriptRoot '../Ouvrir-MySQL.ps1'
$parent = (Get-Item -LiteralPath ([IO.Path]::GetTempPath())).FullName
$temp = Join-Path $parent ('intracore-lanceur-' + [Guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($temp) | Out-Null

try {
    foreach ($nom in @('serveur.ini', 'connexion.ini')) {
        Set-Content -LiteralPath (Join-Path $temp $nom) -Value ''
    }
    Set-Content -LiteralPath (Join-Path $temp 'serveur.ini') -Value '[mysqld]', 'port=3307'
    $installation = Join-Path $temp 'mysql-8.4.99-winx64'
    $bin = Join-Path $installation 'bin'
    [IO.Directory]::CreateDirectory($bin) | Out-Null
    foreach ($nom in @('mysql.exe', 'mysqld.exe')) {
        Copy-Item -LiteralPath (Join-Path $InstallationMysql "bin/$nom") -Destination $bin
    }
    Get-ChildItem -LiteralPath (Join-Path $InstallationMysql 'bin') -Filter '*.dll' -File | Copy-Item -Destination $bin

    $resultat = & $lanceur -AtelierDirectory $temp -Verifier
    if ($resultat.Client -ne (Join-Path $bin 'mysql.exe') -or
        $resultat.Serveur -ne (Join-Path $bin 'mysqld.exe') -or
        $resultat.DossierMySQL -ne $installation) {
        throw 'Les deux binaires doivent provenir du dossier MySQL 8.4 choisi.'
    }

    Remove-Item -LiteralPath (Join-Path $bin 'mysqld.exe')
    try {
        & $lanceur -AtelierDirectory $temp -Verifier
        throw 'Le serveur manquant aurait du etre refuse.'
    } catch {
        if ($_.Exception.Message -notmatch 'mysqld.exe') { throw }
    }

    try {
        & $lanceur -AtelierDirectory (Join-Path $temp 'absent') -Verifier
        throw 'Le dossier manquant aurait du etre refuse.'
    } catch {
        if ($_.Exception.Message -notmatch 'absent') { throw }
    }
    Write-Output 'Resolution MySQL et erreurs du lanceur verifiees.'
} finally {
    $dossier = Get-Item -LiteralPath $temp
    if ($dossier.Parent.FullName -eq $parent -and $dossier.Name.StartsWith('intracore-lanceur-') -and
        -not ($dossier.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        Remove-Item -LiteralPath $dossier.FullName -Recurse -Force
    }
}
