[CmdletBinding()]
param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '../dist/IntraCore')
)

$ErrorActionPreference = 'Stop'
$project = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$parent = [IO.Directory]::CreateDirectory((Split-Path -Parent $output)).FullName
$zip = Join-Path $parent "$(Split-Path -Leaf $output)-Windows-x64.zip"
if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $zip)) {
    throw 'Choisis un dossier de sortie neuf pour construire la distribution.'
}

$build = Join-Path $parent ('.intracore-build-' + [Guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($build) | Out-Null

try {
    $frontend = Join-Path $project 'frontend'
    Push-Location -LiteralPath $frontend
    try {
        cargo build --locked --release --target x86_64-pc-windows-msvc
        if ($LASTEXITCODE -ne 0) { throw 'La compilation Rust a échoué.' }
    } finally {
        Pop-Location
    }

    $backend = Join-Path $project 'backend'
    $bundle = Join-Path $build 'bundle'
    $work = Join-Path $build 'work'
    Push-Location -LiteralPath $backend
    try {
        uv run --locked --group packaging pyinstaller --onedir --console --noupx --name IntraCoreBackend --distpath $bundle --workpath $work --specpath $build --paths $backend --collect-submodules uvicorn --collect-submodules websockets intracore/portable.py
        if ($LASTEXITCODE -ne 0) { throw "L'assemblage du backend a échoué." }
    } finally {
        Pop-Location
    }

    $package = Join-Path $build 'package'
    [IO.Directory]::CreateDirectory($package) | Out-Null
    $desktop = Join-Path $frontend 'target/x86_64-pc-windows-msvc/release/intracore-desktop.exe'
    Copy-Item -LiteralPath $desktop -Destination (Join-Path $package 'IntraCore.exe')
    $backendPackage = Join-Path $package 'backend'
    Copy-Item -LiteralPath (Join-Path $bundle 'IntraCoreBackend') -Destination $backendPackage -Recurse
    $demo = Join-Path $project 'contracts/examples/warehouse-snapshot-v1.json'
    Copy-Item -LiteralPath $demo -Destination (Join-Path $backendPackage 'warehouse-snapshot-v1.json')
    $models = Join-Path $project 'configuration/vehicles/jungheinrich/models-v1.json'
    Copy-Item -LiteralPath $models -Destination (Join-Path $backendPackage 'vehicle-models-reference-v1.json')
    Get-ChildItem -LiteralPath (Join-Path $backendPackage '_internal') -Filter 'vcruntime*.dll' -File |
        Copy-Item -Destination $package

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $stagedZip = Join-Path $build 'IntraCore-Windows-x64.zip'
    [IO.Compression.ZipFile]::CreateFromDirectory(
        $package, $stagedZip, [IO.Compression.CompressionLevel]::Optimal, $false
    )
    $stagedPackage = Get-Item -LiteralPath $package
    if ($stagedPackage.Parent.FullName -ne $build -or (Split-Path -Parent $output) -ne $parent) {
        throw 'Chemins inattendus dans la distribution.'
    }
    if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $zip)) {
        throw 'La destination a été créée pendant la construction.'
    }
    Move-Item -LiteralPath $stagedPackage.FullName -Destination $output
    Move-Item -LiteralPath $stagedZip -Destination $zip

    Write-Output $output
    Write-Output $zip
} finally {
    $scratch = Get-Item -LiteralPath $build -ErrorAction SilentlyContinue
    if ($scratch -and $scratch.Parent.FullName -eq $parent -and
        $scratch.Name.StartsWith('.intracore-build-') -and
        -not ($scratch.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
