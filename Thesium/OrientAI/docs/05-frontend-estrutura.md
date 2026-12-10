# OrientAI — Estrutura do Frontend (Angular 20)

Standalone components · Angular Material · lazy `loadComponent`.

```
client-front/orientai-web/src/app/
├── app.component.ts
├── app.config.ts
├── app.routes.ts
├── core/
│   ├── auth.service.ts
│   ├── api.service.ts
│   ├── auth.guard.ts
│   ├── role.guard.ts
│   ├── auth.interceptor.ts
│   └── models/
│       ├── auth.model.ts
│       ├── professor.model.ts
│       ├── aluno.model.ts
│       ├── grupo.model.ts
│       ├── proposta.model.ts
│       ├── match.model.ts
│       ├── dashboard.model.ts
│       └── notificacao.model.ts
├── layouts/
│   ├── auth-layout.component.ts
│   └── shell-layout.component.ts
└── features/
    ├── auth/login.component.ts
    ├── dashboard/dashboard.component.ts
    ├── coordenador/coordenador-dashboard.component.ts
    ├── professores/
    │   ├── professores.component.ts
    │   └── perfil-professor.component.ts
    ├── alunos/alunos.component.ts
    ├── grupos/
    │   ├── grupos.component.ts
    │   └── grupo-detalhe.component.ts
    ├── propostas/proposta.component.ts
    ├── matches/matches.component.ts
    └── configuracoes/configuracoes.component.ts
```

## Responsabilidades

| Camada | Função |
|--------|--------|
| **layouts** | Auth (centrado) e Shell (toolbar + nav por perfil) |
| **core/services** | HTTP, sessão JWT (signal), API tipada |
| **guards** | `authGuard`, `roleGuard([...])` |
| **interceptor** | Anexa Bearer token |
| **models** | Interfaces TypeScript alinhadas aos DTOs |
| **features** | Pages/telas por domínio |

## Rotas

| Rota | Perfil |
|------|--------|
| `/login` | público |
| `/dashboard` | autenticado |
| `/coordenador` | Coordenador/Admin |
| `/professores`, `/professores/me` | autenticado / Professor |
| `/alunos` | Coordenador |
| `/grupos`, `/grupos/:id` | autenticado |
| `/grupos/:id/proposta` | Aluno/Coord |
| `/matches/:grupoId` | Coordenador |
| `/configuracoes` | autenticado |
