# Roda a API (.NET)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

Write-Host "==> Restore + run API" -ForegroundColor Cyan
dotnet restore OrientAI.sln
dotnet run --project src/OrientAI.API
