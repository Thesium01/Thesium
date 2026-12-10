# OrientAI — Estrutura do Backend

ASP.NET Core 8 · EF Core · JWT + BCrypt · Repository · MediatR (CQRS) · FluentValidation · Swagger.

```
src/
├── OrientAI.API/
│   ├── Controllers/
│   │   ├── AuthController.cs
│   │   ├── ProfessoresController.cs
│   │   ├── AlunosController.cs
│   │   ├── GruposController.cs
│   │   ├── PropostasController.cs
│   │   ├── MatchesController.cs
│   │   ├── DashboardController.cs
│   │   ├── NotificacoesController.cs
│   │   ├── AreasController.cs
│   │   ├── TecnologiasController.cs
│   │   └── PeriodosController.cs
│   ├── Program.cs
│   └── appsettings.json
│
├── OrientAI.Application/
│   ├── Auth/Commands/{Login,Registrar}/
│   ├── Alunos/{Commands,Queries}/
│   ├── Professores/{Commands,Queries}/
│   ├── Grupos/{Commands,Queries}/
│   ├── Propostas/{Commands,Queries}/
│   ├── Matches/
│   │   ├── Commands/{GerarSugestoes,AprovarOrientacao,RejeitarOrientacao}/
│   │   ├── Queries/ListarSugestoes/
│   │   └── MatchScoreCalculator.cs
│   ├── Dashboard/Queries/
│   ├── Notificacoes/{Commands,Queries}/
│   ├── Areas/Queries/
│   ├── Tecnologias/Queries/
│   ├── Periodos/Queries/
│   ├── Common/{Result,Behaviors/ValidationBehavior}
│   └── Interfaces/
│
├── OrientAI.Domain/
│   ├── Common/EntityBase.cs
│   ├── Entities/          # 16 entidades
│   ├── Enums/
│   └── Interfaces/        # I*Repository + IUnitOfWork
│
└── OrientAI.Infrastructure/
    ├── Auth/{JwtTokenService,BcryptPasswordHasher}
    ├── OpenAI/OpenAiMatchingService.cs
    ├── Persistence/
    │   ├── AppDbContext.cs
    │   ├── Configurations/
    │   ├── Migrations/
    │   ├── Repositories/
    │   └── UnitOfWork.cs
    └── DependencyInjection.cs
```

**Observação:** autenticação customizada (JWT + BCrypt) no lugar de ASP.NET Identity, mantendo a entidade `Usuario` como identidade do domínio.
