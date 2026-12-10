# Sobe o SQL Server (Docker) para o OrientAI
$ErrorActionPreference = 'Stop'
if (-not $env:ORIENTAI_SQL_SA_PASSWORD) {
  throw 'Defina ORIENTAI_SQL_SA_PASSWORD. A senha do SQL não fica no repositório.'
}
Set-Location (Split-Path $PSScriptRoot -Parent)

Write-Host "==> Subindo SQL Server (orientai-sql)..." -ForegroundColor Cyan
docker compose up -d

Write-Host "Aguardando SQL ficar pronto..." -ForegroundColor Cyan
for ($i = 1; $i -le 30; $i++) {
  Start-Sleep -Seconds 2
  docker exec orientai-sql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P $env:ORIENTAI_SQL_SA_PASSWORD -C -Q "SELECT 1" 2>$null | Out-Null
  if ($LASTEXITCODE -eq 0) {
    Write-Host "SQL pronto em localhost:1433" -ForegroundColor Green
    exit 0
  }
  Write-Host "  tentativa $i..."
}
Write-Host "SQL ainda nao respondeu. Veja: docker logs orientai-sql" -ForegroundColor Yellow
exit 1
