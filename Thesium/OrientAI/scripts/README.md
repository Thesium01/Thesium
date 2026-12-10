# Scripts OrientAI

Execute a partir da **raiz** do repositorio.

| Script | Descricao |
|--------|-----------|
| `setup.ps1` | SQL + restore .NET + npm install |
| `start-sql.ps1` | Sobe SQL via Docker e espera ficar pronto |
| `run-api.ps1` | Sobe a API (HTTP 5049) |
| `run-web.ps1` | Sobe o Angular (4200) |
| `drop-db.ps1` | DROP DATABASE OrientAI (seed na proxima API) |

Na AWS: `NF-infra/start.sh` (Terraform + Ansible). Ver `NF-infra/README.md`.

```powershell
cd ...\OrientAI
.\scripts\setup.ps1
.\scripts\run-api.ps1
# outro terminal
.\scripts\run-web.ps1
```

Se o PowerShell bloquear scripts:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
