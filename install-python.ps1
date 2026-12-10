$ErrorActionPreference = 'Stop'
$version = '3.13.17'
$architecture = $env:PROCESSOR_ARCHITEW6432
if (-not $architecture) {
    $architecture = $env:PROCESSOR_ARCHITECTURE
}

$installers = @{
    AMD64 = @{ Suffix = '-amd64'; Sha256 = '5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190' }
    ARM64 = @{ Suffix = '-arm64'; Sha256 = '3089a1977c32b26f5078e5a7d0285b7a861b8c96250c5dac3b6af59fbe9e9a75' }
    x86   = @{ Suffix = '';       Sha256 = '91cd5b0293162e11c5599f80dc5bd14658cf086c8234a3117b58cfcb93c4eff3' }
}
$installer = $installers[$architecture]
if (-not $installer) {
    throw "Unsupported Windows architecture: $architecture"
}

$filename = "python-$version$($installer.Suffix).exe"
$temp = Join-Path ([System.IO.Path]::GetTempPath()) "savings-python-$([guid]::NewGuid())"
$download = Join-Path $temp $filename
$installDir = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313'
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -Uri "https://www.python.org/ftp/python/$version/$filename" -OutFile $download
    if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $installer.Sha256) {
        throw 'Python installer checksum mismatch.'
    }
    $arguments = @(
        '/quiet', 'InstallAllUsers=0', "TargetDir=`"$installDir`"",
        'PrependPath=0', 'Include_launcher=0', 'Include_pip=1', 'Include_test=0',
        'Include_doc=0', 'Include_tcltk=0'
    )
    $process = Start-Process -FilePath $download -ArgumentList $arguments -Wait -PassThru
    if ($process.ExitCode -notin @(0, 3010)) {
        throw "Python installer exited with code $($process.ExitCode)."
    }
}
finally {
    Remove-Item -LiteralPath $temp -Recurse -Force
}
