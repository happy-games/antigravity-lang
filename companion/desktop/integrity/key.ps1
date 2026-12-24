# PowerShell 7 on the release workstation. The private key stays in Windows CNG.
param([switch]$Initialize,[string]$Manifest)
$ErrorActionPreference = 'Stop'
$name = 'AXZEN.AntigravityLang.Release.1'
$pub = Join-Path $PSScriptRoot 'release.spki'
if ($Initialize) {
    if (Test-Path -LiteralPath $pub) {throw 'Public key already pinned'}
    if (![Security.Cryptography.CngKey]::Exists($name)) {
        $config = [Security.Cryptography.CngKeyCreationParameters]::new()
        $config.ExportPolicy = [Security.Cryptography.CngExportPolicies]::None
        $config.KeyUsage = [Security.Cryptography.CngKeyUsages]::Signing
        $key = [Security.Cryptography.CngKey]::Create([Security.Cryptography.CngAlgorithm]::ECDsaP256,$name,$config)
        $key.Dispose()
    }
}
$key = [Security.Cryptography.CngKey]::Open($name)
$signer = [Security.Cryptography.ECDsaCng]::new($key)
try {
    $bytes = $signer.ExportSubjectPublicKeyInfo()
    if ($Initialize) {
        [IO.File]::WriteAllBytes($pub,$bytes)
    } else {
        if ([Convert]::ToBase64String($bytes) -cne [Convert]::ToBase64String([IO.File]::ReadAllBytes($pub))) {
            throw 'Release key mismatch'
        }
        $file = (Resolve-Path -LiteralPath $Manifest).Path
        $data = [IO.File]::ReadAllBytes($file)
        $signature = $signer.SignData($data,[Security.Cryptography.HashAlgorithmName]::SHA256)
        [IO.File]::WriteAllBytes("$file.sig",$signature)
    }
    Get-FileHash -LiteralPath $pub -Algorithm SHA256 | Select-Object -ExpandProperty Hash
} finally {
    $signer.Dispose()
    $key.Dispose()
}
