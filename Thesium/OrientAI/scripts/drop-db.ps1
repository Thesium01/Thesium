# Apaga o banco OrientAI (recria no proximo start da API + seed demo)
$ErrorActionPreference = 'Stop'
if (-not $env:ORIENTAI_SQL_SA_PASSWORD) {
  throw 'Defina ORIENTAI_SQL_SA_PASSWORD. A senha do SQL não fica no repositório.'
}

Write-Host "==> Derrubando banco OrientAI..." -ForegroundColor Cyan
docker exec orientai-sql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P $env:ORIENTAI_SQL_SA_PASSWORD -C -Q @"
IF DB_ID('OrientAI') IS NOT NULL
BEGIN
  ALTER DATABASE OrientAI SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
  DROP DATABASE OrientAI;
  PRINT 'dropped';
END
ELSE PRINT 'no db';
"@

Write-Host "Pronto. Suba a API para migrar e carregar a massa demo." -ForegroundColor Green
