# Roda o frontend Angular
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location (Join-Path $root 'client-front\orientai-web')

Write-Host "==> npm install + start" -ForegroundColor Cyan
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  throw "npm nao encontrado. Instale Node.js LTS."
}
npm.cmd install
npm.cmd start
