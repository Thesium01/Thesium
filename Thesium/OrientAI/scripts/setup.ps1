# Setup inicial: SQL + restore + npm install
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

Write-Host "==> 1/3 SQL Server" -ForegroundColor Cyan
& "$PSScriptRoot\start-sql.ps1"

Write-Host "==> 2/3 Backend restore" -ForegroundColor Cyan
dotnet restore OrientAI.sln

Write-Host "==> 3/3 Frontend npm install" -ForegroundColor Cyan
Push-Location (Join-Path $root 'client-front\orientai-web')
npm.cmd install
Pop-Location

Write-Host ""
Write-Host "Setup ok. Em dois terminais:" -ForegroundColor Green
Write-Host "  .\scripts\run-api.ps1"
Write-Host "  .\scripts\run-web.ps1"
Write-Host ""
Write-Host "API:  http://localhost:5049/swagger"
Write-Host "Web:  http://localhost:4200"
Write-Host "Login demo: coordenador@orientai.local / Coord@123"
