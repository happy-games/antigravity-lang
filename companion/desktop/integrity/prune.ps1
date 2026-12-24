param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$dist = Join-Path $root 'dist'
function Test-PlainItem($item) {
    return ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0
}
if (!(Test-PlainItem (Get-Item -LiteralPath $dist))) { throw 'Linked dist directory' }
$names = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'trusted.txt') | ForEach-Object { ($_ -split '  ')[1] })
if ($names.Count -ne 9) { throw 'Incomplete release' }
$exe = @($names | Where-Object { $_ -match '^Antigravity-Lang-\d+\.\d+\.\d+\.exe$' })
$linux = @($names | Where-Object { $_ -match '^Antigravity-Lang-\d+\.\d+\.\d+-Linux-x64\.zip$' })
if ($exe.Count -ne 1 -or $linux.Count -ne 1) { throw 'Missing product version' }
$win = [version]($exe[0] -replace '^Antigravity-Lang-|\.exe$','')
$desktop = [version]($linux[0] -replace '^Antigravity-Lang-|-Linux-x64\.zip$','')
$current = Join-Path $dist "Antigravity-Lang-$desktop"
$kit = Join-Path $dist "Antigravity-Lang-Verification-Kit-$desktop.zip"
if (!(Test-PlainItem (Get-Item -LiteralPath $current)) -or !(Test-PlainItem (Get-Item -LiteralPath $kit))) { throw 'Unsafe release path' }
$zip = [IO.Compression.ZipFile]::OpenRead($kit)
try {
    if (!$zip.GetEntry('Verify.html') -or !$zip.GetEntry('release.json.sig')) { throw 'Missing verification tools' }
} finally { $zip.Dispose() }
$targets = 'Linux-arm64','Linux-x64','Windows-arm64','Windows-x64','macOS-arm64','macOS-x64','Source'
$required = @($targets | ForEach-Object { "Antigravity-Lang-$desktop-$_.zip" })
$required += "Antigravity-Lang-$win.exe","Antigravity-Lang-$win-Source.zip"
foreach ($name in $required) {
    if ($names -cnotcontains $name) { throw "Missing $name" }
    $base = if ($name.StartsWith("Antigravity-Lang-$win-") -and $name.EndsWith('-Source.zip') -or $name.EndsWith('.exe')) { $dist } else { $current }
    & node (Join-Path $current 'Verify.cjs') (Join-Path $base $name)
    if ($LASTEXITCODE -ne 0) { throw "Verification failed: $name" }
}
$files = @()
$dirs = @()
foreach ($entry in Get-ChildItem -LiteralPath $dist -Force) {
    if (!(Test-PlainItem $entry)) { continue }
    if ($entry.PSIsContainer) {
        if ($entry.Name -cnotmatch '^Antigravity-Lang-(\d+\.\d+\.\d+)$') { continue }
        $v = [version]$Matches[1]
        if ($v -ge $desktop) { continue }
        $children = @(Get-ChildItem -LiteralPath $entry.FullName -Force)
        $allowed = @('README-Verify.txt','release.json','release.json.sig','release.spki','SHA256SUMS.txt','Verify.cjs','Verify.html')
        foreach ($platform in $targets) {
            $archive = "Antigravity-Lang-$v-$platform.zip"
            $allowed += $archive,"$archive.sha256","$archive.files.json"
        }
        if ($children.Name -cnotcontains 'release.json') { continue }
        $unknown = @($children | Where-Object {
            $_.PSIsContainer -or !(Test-PlainItem $_) -or ($allowed -cnotcontains $_.Name -and
                $_.Name -cnotmatch '^Antigravity-Lang-\d+\.\d+\.\d+-Source\.zip\.files\.json$')
        })
        if ($unknown.Count) { Write-Warning "Keeping mixed directory $entry"; continue }
        $files += $children
        $dirs += $entry
    } elseif ($entry.Name -cmatch '^Antigravity-Lang-(\d+\.\d+\.\d+)((\.exe|-Source\.zip)(\.sha256)?|-SHA256SUMS\.txt)$') {
        if ([version]$Matches[1] -lt $win) { $files += $entry }
    } elseif ($entry.Name -cmatch '^Antigravity-Lang-Verification-Kit-(\d+\.\d+\.\d+)\.zip$') {
        if ([version]$Matches[1] -lt $desktop) { $files += $entry }
    } elseif ($entry.Name -ceq 'Antigravity-Lang-Verification-Kit.zip' -and
        (Get-FileHash -LiteralPath $entry.FullName).Hash -eq 'B9FD1D43060F989C8F39B3E654C2958943A07D6DF73C5CC8449BB6298C57F5E0') {
        $files += $entry
    }
}
$bytes = ($files | Measure-Object Length -Sum).Sum
Write-Output "Apply=$Apply files=$($files.Count) bytes=$bytes"
foreach ($item in ($files + $dirs)) {
    $path = (Resolve-Path -LiteralPath $item.FullName).Path
    if (!$path.StartsWith($dist + [IO.Path]::DirectorySeparatorChar) -or $path -cne $item.FullName) { throw $path }
    if (!$Apply) { Write-Output $path; continue }
    if ($item.PSIsContainer) { [IO.Directory]::Delete($path,$false) }
    else { Remove-Item -LiteralPath $path -ErrorAction Stop }
}
