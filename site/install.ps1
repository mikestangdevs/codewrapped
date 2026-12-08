# codewrapped: spotify wrapped for your coding agents. https://codewrapped.ai
#
#   irm https://codewrapped.ai/install.ps1 | iex
#
# installs nothing permanent: uses uvx or pipx if you have them, otherwise runs the
# source from github with your own python 3.9+, from a temp folder it deletes after.
$ErrorActionPreference = "Stop"

if (Get-Command uvx -ErrorAction SilentlyContinue) { uvx codewrapped-cli @args; return }
if (Get-Command pipx -ErrorAction SilentlyContinue) { pipx run codewrapped-cli @args; return }

$py = $null
foreach ($cmd in @("py", "python3", "python")) {
  if (Get-Command $cmd -ErrorAction SilentlyContinue) {
    & $cmd -c "import sys; sys.exit(sys.version_info < (3, 9))" 2>$null
    if ($LASTEXITCODE -eq 0) { $py = $cmd; break }
  }
}
if (-not $py) { Write-Error "codewrapped needs Python 3.9+, or uv (https://docs.astral.sh/uv/)"; return }

$tmp = Join-Path ([IO.Path]::GetTempPath()) ("codewrapped-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
  $zip = Join-Path $tmp "src.zip"
  Invoke-WebRequest -UseBasicParsing "https://github.com/mikestangdevs/codewrapped/archive/refs/heads/main.zip" -OutFile $zip
  Expand-Archive -Path $zip -DestinationPath $tmp
  $env:PYTHONPATH = Join-Path $tmp "codewrapped-main"
  & $py -m codewrapped @args
} finally {
  Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
