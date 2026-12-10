using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Infrastructure.Persistence;

namespace OrientAI.Infrastructure;

/// <summary>
/// Massa de demonstração para exercitar telas e fluxos do ERP.
/// Idempotente: só cria se ainda não existir o aluno âncora.
/// </summary>
public static class DemoDataSeeder
{
    public const string AnchorEmail = "aluno.ana@orientai.local";

    public static async Task SeedAsync(IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        var hasher = scope.ServiceProvider.GetRequiredService<IPasswordHasher>();

        await db.Database.MigrateAsync();
        await SeedCatalogosAsync(db);
        await SeedConfigAsync(db);

        if (await db.Usuarios.AnyAsync(u => u.Email == AnchorEmail))
            return;

        await SeedDemoCompletoAsync(db, hasher);
    }

    private static async Task SeedCatalogosAsync(AppDbContext db)
    {
        if (!await db.AreasPesquisa.AnyAsync())
        {
            db.AreasPesquisa.AddRange(
                AreaPesquisa.Criar("Inteligência Artificial", "ML, NLP e sistemas inteligentes"),
                AreaPesquisa.Criar("Engenharia de Software", "Arquitetura, qualidade e processos"),
                AreaPesquisa.Criar("Bancos de Dados", "Modelagem, performance e Big Data"),
                AreaPesquisa.Criar("Redes e Segurança", "Cibersegurança e infraestrutura"),
                AreaPesquisa.Criar("Interação Humano-Computador", "UX, usabilidade e acessibilidade"),
                AreaPesquisa.Criar("Computação em Nuvem", "Cloud, DevOps e containers"));
            await db.SaveChangesAsync();
        }

        if (!await db.Tecnologias.AnyAsync())
        {
            db.Tecnologias.AddRange(
                Tecnologia.Criar("C# / .NET", "Backend"),
                Tecnologia.Criar("Angular", "Frontend"),
                Tecnologia.Criar("SQL Server", "Dados"),
                Tecnologia.Criar("Python", "Dados/IA"),
                Tecnologia.Criar("OpenAI / LLMs", "IA"),
                Tecnologia.Criar("React", "Frontend"),
                Tecnologia.Criar("Docker", "DevOps"),
                Tecnologia.Criar("PostgreSQL", "Dados"),
                Tecnologia.Criar("TensorFlow", "IA"),
                Tecnologia.Criar("Azure", "Cloud"));
            await db.SaveChangesAsync();
        }

        if (!await db.Periodos.AnyAsync())
        {
            var hoje = DateOnly.FromDateTime(DateTime.UtcNow);
            var atual = Periodo.Criar($"TCC {hoje.Year}.2", hoje.AddMonths(-1), hoje.AddMonths(4), hoje.AddMonths(6));
            var anterior = Periodo.Criar($"TCC {hoje.Year - 1}.2", hoje.AddYears(-1), hoje.AddMonths(-8), hoje.AddMonths(-6));
            anterior.Encerrar();
            db.Periodos.AddRange(atual, anterior);
            await db.SaveChangesAsync();
        }

        if (!await db.Cursos.AnyAsync())
        {
            var cc = Curso.Criar("Ciência da Computação", "CC", "Bacharelado em Ciência da Computação");
            var si = Curso.Criar("Sistemas de Informação", "SI", "Bacharelado em SI");
            var ads = Curso.Criar("Análise e Desenvolvimento de Sistemas", "ADS", "Tecnólogo");
            db.Cursos.AddRange(cc, si, ads);
            await db.SaveChangesAsync();

            db.Turmas.AddRange(
                Turma.Criar(cc.Id, "CC 2026.1", "2026.1"),
                Turma.Criar(cc.Id, "CC 2025.2", "2025.2"),
                Turma.Criar(si.Id, "SI 2026.1", "2026.1"),
                Turma.Criar(ads.Id, "ADS Noturno 2026.1", "2026.1"));
            await db.SaveChangesAsync();
        }

        if (!await db.LinhasPesquisa.AnyAsync())
        {
            var areas = await db.AreasPesquisa.ToListAsync();
            AreaPesquisa? Find(string nome) => areas.FirstOrDefault(a => a.Nome.Contains(nome, StringComparison.OrdinalIgnoreCase));

            db.LinhasPesquisa.AddRange(
                LinhaPesquisa.Criar("Sistemas Inteligentes", "IA aplicada e agentes", Find("Inteligência")?.Id),
                LinhaPesquisa.Criar("Qualidade de Software", "Testes, arquitetura e métricas", Find("Engenharia")?.Id),
                LinhaPesquisa.Criar("Dados e Analytics", "DW, BI e bancos", Find("Bancos")?.Id),
                LinhaPesquisa.Criar("Cibersegurança Aplicada", "SOC, pentest e privacidade", Find("Redes")?.Id),
                LinhaPesquisa.Criar("UX Educacional", "Interfaces para ensino", Find("Interação")?.Id));
            await db.SaveChangesAsync();
        }
    }

    private static async Task SeedConfigAsync(AppDbContext db)
    {
        if (!await db.ConfiguracoesSistema.AnyAsync(c => c.Chave == "MatchPesos"))
        {
            db.ConfiguracoesSistema.Add(ConfiguracaoSistema.Criar(
                "MatchPesos",
                """{"tematica":0.4,"tecnologias":0.25,"area":0.15,"experiencia":0.1,"disponibilidade":0.05,"balanceamento":0.05}""",
                "Pesos do algoritmo de match"));
        }

        if (!await db.ConfiguracoesSistema.AnyAsync(c => c.Chave == "OpenAIModel"))
        {
            db.ConfiguracoesSistema.Add(ConfiguracaoSistema.Criar(
                "OpenAIModel",
                """{"model":"gpt-4o-mini"}""",
                "Modelo OpenAI"));
        }

        if (!await db.ConfiguracoesSistema.AnyAsync(c => c.Chave == "Smtp"))
        {
            db.ConfiguracoesSistema.Add(ConfiguracaoSistema.Criar(
                "Smtp",
                """{"host":"","port":587,"user":"","from":"noreply@orientai.local","enabled":false}""",
                "SMTP (desabilitado = log/outbox apenas)"));
        }

        await db.SaveChangesAsync();
    }

    private static async Task SeedDemoCompletoAsync(AppDbContext db, IPasswordHasher hasher)
    {
        var areas = await db.AreasPesquisa.OrderBy(a => a.Nome).ToListAsync();
        var techs = await db.Tecnologias.OrderBy(t => t.Nome).ToListAsync();
        var periodo = await db.Periodos.FirstAsync(p => p.Status == StatusPeriodo.Aberto);
        var cursoCc = await db.Cursos.FirstAsync(c => c.Codigo == "CC");
        var cursoSi = await db.Cursos.FirstAsync(c => c.Codigo == "SI");
        var turmaCc = await db.Turmas.FirstAsync(t => t.Nome == "CC 2026.1");
        var turmaSi = await db.Turmas.FirstAsync(t => t.Nome == "SI 2026.1");

        Guid Area(string parte) => areas.First(a => a.Nome.Contains(parte, StringComparison.OrdinalIgnoreCase)).Id;
        Guid Tech(string parte) => techs.First(t => t.Nome.Contains(parte, StringComparison.OrdinalIgnoreCase)).Id;

        // ——— Usuários admin / coord ———
        var admin = Usuario.Criar("Admin OrientAI", "admin@orientai.local", hasher.Hash("Admin@123"), PerfilUsuario.Admin);
        var coord = await db.Usuarios.FirstOrDefaultAsync(u => u.Email == "coordenador@thesium.local");
        if (coord is null)
        {
            coord = Usuario.Criar("Coord. Thesium", "coordenador@thesium.local", hasher.Hash("Coord@123"), PerfilUsuario.Coordenador);
            db.Usuarios.Add(coord);
        }
        db.Usuarios.Add(admin);
        await db.SaveChangesAsync();

        // ——— Professores ———
        var (uAna, pAna) = CriarProfessor(db, hasher, "Profa. Ana Souza", "prof.ana@orientai.local",
            "Doutora em IA. Pesquisa em NLP, LLMs e sistemas de recomendação acadêmica.",
            "IA, NLP, LLM, matching", 4, true);
        var (uBruno, pBruno) = CriarProfessor(db, hasher, "Prof. Bruno Lima", "prof.bruno@orientai.local",
            "Mestre em Engenharia de Software. Foco em Clean Architecture, testes e DevOps.",
            "arquitetura, testes, .NET, Angular", 3, true);
        var (uCarla, pCarla) = CriarProfessor(db, hasher, "Profa. Carla Mendes", "prof.carla@orientai.local",
            "Especialista em bancos de dados, performance e analytics.",
            "SQL, Big Data, ETL", 2, true);
        var (uDiego, pDiego) = CriarProfessor(db, hasher, "Prof. Diego Rocha", "prof.diego@orientai.local",
            "Segurança da informação e redes. Poucas vagas neste período.",
            "segurança, redes, LGPD", 1, true);
        var (uElena, pElena) = CriarProfessor(db, hasher, "Profa. Elena Dias", "prof.elena@orientai.local",
            "IHC e design de interfaces educacionais.",
            "UX, acessibilidade, design", 3, false); // não aceita orientação agora
        await db.SaveChangesAsync();

        VincularAreasTechs(db, pAna.Id, [Area("Inteligência"), Area("Nuvem")], [Tech("Python"), Tech("OpenAI"), Tech("TensorFlow"), Tech("Azure")]);
        VincularAreasTechs(db, pBruno.Id, [Area("Engenharia"), Area("Nuvem")], [Tech("C#"), Tech("Angular"), Tech("Docker"), Tech("Azure")]);
        VincularAreasTechs(db, pCarla.Id, [Area("Bancos")], [Tech("SQL"), Tech("PostgreSQL"), Tech("Python")]);
        VincularAreasTechs(db, pDiego.Id, [Area("Redes")], [Tech("Docker"), Tech("Azure"), Tech("Python")]);
        VincularAreasTechs(db, pElena.Id, [Area("Interação")], [Tech("Angular"), Tech("React")]);
        await db.SaveChangesAsync();

        // ——— Alunos ———
        var alunos = new List<(Usuario U, Aluno A)>();
        void AddAluno(string nome, string email, string mat, string cursoNome, Guid cursoId, Guid turmaId, string turmaNome, bool deveTrocar = false, bool bloqueado = false, bool inativo = false)
        {
            var u = Usuario.Criar(nome, email, hasher.Hash("Aluno@123"), PerfilUsuario.Aluno, deveTrocarSenha: deveTrocar);
            if (bloqueado) u.Bloquear();
            if (inativo) u.Desativar();
            var a = Aluno.Criar(u.Id, mat, cursoNome, turmaNome);
            a.AtualizarPerfil(mat, cursoNome, turmaNome, cursoId, turmaId);
            db.Usuarios.Add(u);
            db.Alunos.Add(a);
            alunos.Add((u, a));
        }

        AddAluno("Ana Clara Silva", AnchorEmail, "2024001", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1");
        AddAluno("Bruno Ferreira", "aluno.bruno@orientai.local", "2024002", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1");
        AddAluno("Camila Torres", "aluno.camila@orientai.local", "2024003", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1");
        AddAluno("Diego Alves", "aluno.diego@orientai.local", "2024004", "Sistemas de Informação", cursoSi.Id, turmaSi.Id, "SI 2026.1");
        AddAluno("Eduarda Nunes", "aluno.eduarda@orientai.local", "2024005", "Sistemas de Informação", cursoSi.Id, turmaSi.Id, "SI 2026.1");
        AddAluno("Felipe Costa", "aluno.felipe@orientai.local", "2024006", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1");
        AddAluno("Gabriela Ramos", "aluno.gabriela@orientai.local", "2024007", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1");
        AddAluno("Henrique Melo", "aluno.henrique@orientai.local", "2024008", "Sistemas de Informação", cursoSi.Id, turmaSi.Id, "SI 2026.1");
        AddAluno("Iris Temp", "aluno.temp@orientai.local", "2024099", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1", deveTrocar: true);
        AddAluno("João Bloqueado", "aluno.bloqueado@orientai.local", "2024000", "Ciência da Computação", cursoCc.Id, turmaCc.Id, "CC 2026.1", bloqueado: true);
        await db.SaveChangesAsync();

        var aAna = alunos[0].A;
        var aBruno = alunos[1].A;
        var aCamila = alunos[2].A;
        var aDiego = alunos[3].A;
        var aEduarda = alunos[4].A;
        var aFelipe = alunos[5].A;
        var aGabriela = alunos[6].A;
        var aHenrique = alunos[7].A;
        var uAnaAluno = alunos[0].U;
        var uBrunoAluno = alunos[1].U;
        var uCamila = alunos[2].U;
        var uDiegoAluno = alunos[3].U;
        var uEduarda = alunos[4].U;
        var uFelipe = alunos[5].U;
        var uGabriela = alunos[6].U;
        var uHenrique = alunos[7].U;

        // ——— Grupo 1: ciclo completo (orientado + alocado) ———
        var g1 = GrupoTcc.Criar(
            "OrientAI — Match de Orientadores",
            "Sistema de recomendação de orientadores de TCC com IA",
            "Plataforma que combina perfil do professor, proposta do grupo e pesos configuráveis para sugerir o melhor match.",
            "IA, matching, TCC, ERP acadêmico",
            aAna.Id,
            periodo.Id);
        g1.Membros.Add(MembroGrupo.Criar(g1.Id, aBruno.Id, ehLider: false));
        db.GruposTcc.Add(g1);
        await db.SaveChangesAsync();

        var prop1 = Proposta.Criar(
            g1.Id,
            "OrientAI: matching inteligente de orientação de TCC",
            "Coordenadorias gastam tempo alocando orientadores sem critérios transparentes.",
            "Automatizar sugestões ponderadas e permitir aprovação humana com rastreabilidade.",
            "ERP acadêmico com shell comercial, CRUDs e motor de match com notas parciais.",
            Area("Inteligência"),
            pAna.Id);
        prop1.Tecnologias.Add(PropostaTecnologia.Criar(prop1.Id, Tech("C#")));
        prop1.Tecnologias.Add(PropostaTecnologia.Criar(prop1.Id, Tech("Angular")));
        prop1.Tecnologias.Add(PropostaTecnologia.Criar(prop1.Id, Tech("OpenAI")));
        prop1.Tecnologias.Add(PropostaTecnologia.Criar(prop1.Id, Tech("SQL")));
        prop1.Enviar();
        prop1.MarcarEmAnalise();
        db.Propostas.Add(prop1);
        await db.SaveChangesAsync();

        db.ComentariosProposta.AddRange(
            ComentarioProposta.Criar(prop1.Id, coord.Id, "Proposta alinhada ao período. Podem seguir para match."),
            ComentarioProposta.Criar(prop1.Id, uAna.Id, "Tenho interesse — encaixa na linha de sistemas inteligentes."));
        db.DocumentosProposta.Add(DocumentoProposta.Criar(
            prop1.Id, "proposta-v1.pdf", "/uploads/demo/proposta-v1.pdf", "application/pdf", 245760, uAnaAluno.Id));
        await db.SaveChangesAsync();

        var notas1 = """{"tematica":92,"tecnologias":88,"area":90,"experiencia":85,"disponibilidade":80,"balanceamento":78}""";
        var notas2 = """{"tematica":70,"tecnologias":85,"area":75,"experiencia":80,"disponibilidade":90,"balanceamento":82}""";
        var notas3 = """{"tematica":55,"tecnologias":60,"area":50,"experiencia":70,"disponibilidade":95,"balanceamento":88}""";

        var s1 = SugestaoMatch.Criar(g1.Id, pAna.Id, 91.5m, 1,
            "Forte alinhamento temático com IA/NLP e stack .NET + LLMs. Vagas disponíveis.",
            coord.Id, notas1);
        var s2 = SugestaoMatch.Criar(g1.Id, pBruno.Id, 78.2m, 2,
            "Excelente fit técnico (.NET/Angular); temática de IA é secundária no perfil.",
            coord.Id, notas2);
        var s3 = SugestaoMatch.Criar(g1.Id, pCarla.Id, 61.0m, 3,
            "Overlap parcial em dados; pouco histórico em matching/IA generativa.",
            coord.Id, notas3);
        s1.Aprovar();
        s2.Rejeitar();
        s3.Substituir();
        db.SugestoesMatch.AddRange(s1, s2, s3);
        await db.SaveChangesAsync();

        db.DecisoesOrientacao.Add(DecisaoOrientacao.Criar(s1.Id, coord.Id, TipoDecisao.Aprovado, "Melhor score e afinidade com o tema."));
        g1.AtribuirOrientador(pAna.Id);
        pAna.ConsumirVaga();

        var aloc1 = Alocacao.Criar(g1.Id, pAna.Id, coord.Id, s1.Id, "Aprovado via massa demo — ciclo completo.");
        db.Alocacoes.Add(aloc1);
        await db.SaveChangesAsync();
        db.HistoricosAlocacao.Add(HistoricoAlocacao.Criar(aloc1.Id, null, pAna.Id, coord.Id,
            "Alocação inicial confirmada no seed de demonstração.", "Pendente", "Confirmada"));

        // ——— Grupo 2: match pendente (coordenador testa aprovar) ———
        var g2 = GrupoTcc.Criar(
            "Portal de Monitoria Inteligente",
            "Aplicativo para matching de monitores e disciplinas",
            "Usar perfis e disponibilidade para alocar monitores com transparência.",
            "monitoria, matching, educação",
            aCamila.Id,
            periodo.Id);
        g2.Membros.Add(MembroGrupo.Criar(g2.Id, aDiego.Id, ehLider: false));
        g2.MarcarEmAnalise();
        db.GruposTcc.Add(g2);
        await db.SaveChangesAsync();

        var prop2 = Proposta.Criar(
            g2.Id,
            "Matching de monitores acadêmicos",
            "Alocação manual de monitores gera sobrecarga e injustiça.",
            "Sugerir monitores por competência e carga horária.",
            "MVP web com ranking e aprovação da coordenação.",
            Area("Engenharia"),
            pBruno.Id);
        prop2.Tecnologias.Add(PropostaTecnologia.Criar(prop2.Id, Tech("Angular")));
        prop2.Tecnologias.Add(PropostaTecnologia.Criar(prop2.Id, Tech("C#")));
        prop2.Tecnologias.Add(PropostaTecnologia.Criar(prop2.Id, Tech("Docker")));
        prop2.Enviar();
        db.Propostas.Add(prop2);
        await db.SaveChangesAsync();

        db.SugestoesMatch.AddRange(
            SugestaoMatch.Criar(g2.Id, pBruno.Id, 88.0m, 1,
                "Perfil forte em engenharia de software e stack alinhada.",
                coord.Id, """{"tematica":85,"tecnologias":90,"area":88,"experiencia":82,"disponibilidade":85,"balanceamento":80}"""),
            SugestaoMatch.Criar(g2.Id, pAna.Id, 72.5m, 2,
                "Pode contribuir com modelo de recomendação; menos foco em processos de software.",
                coord.Id, """{"tematica":75,"tecnologias":70,"area":65,"experiencia":80,"disponibilidade":70,"balanceamento":75}"""),
            SugestaoMatch.Criar(g2.Id, pElena.Id, 64.0m, 3,
                "Ângulo de UX interessante, mas professora não aceita orientação no momento.",
                coord.Id, """{"tematica":60,"tecnologias":68,"area":70,"experiencia":75,"disponibilidade":40,"balanceamento":90}"""));
        await db.SaveChangesAsync();

        // ——— Grupo 3: rascunho + convite pendente ———
        var g3 = GrupoTcc.Criar(
            "Dashboard LGPD para IES",
            "Painel de consentimento e anonimização de dados acadêmicos",
            "Ferramenta para gestão de bases e trilhas de auditoria LGPD.",
            "LGPD, privacidade, auditoria",
            aEduarda.Id,
            periodo.Id);
        g3.Membros.Add(MembroGrupo.Convidar(g3.Id, aFelipe.Id)); // pendente — login Felipe
        g3.Membros.Add(MembroGrupo.Convidar(g3.Id, aHenrique.Id));
        db.GruposTcc.Add(g3);
        await db.SaveChangesAsync();

        var prop3 = Proposta.Criar(
            g3.Id,
            "Compliance LGPD em sistemas acadêmicos",
            "IES precisam evidenciar consentimento e anonimização.",
            "Prototipar módulo de consentimento e logs de acesso.",
            "Rascunho inicial — ainda não enviado.",
            Area("Redes"),
            pDiego.Id);
        prop3.Tecnologias.Add(PropostaTecnologia.Criar(prop3.Id, Tech("C#")));
        prop3.Tecnologias.Add(PropostaTecnologia.Criar(prop3.Id, Tech("SQL")));
        db.Propostas.Add(prop3);
        await db.SaveChangesAsync();

        // ——— Grupo 4: só líder, sem proposta (empty states) ———
        var g4 = GrupoTcc.Criar(
            "Chatbot de Atendimento ao Aluno",
            "Assistente virtual para dúvidas frequentes da coordenação",
            "Bot com base de FAQ institucional e handoff humano.",
            "chatbot, NLP, atendimento",
            aGabriela.Id,
            periodo.Id);
        db.GruposTcc.Add(g4);
        await db.SaveChangesAsync();

        // ——— Notificações ———
        db.Notificacoes.AddRange(
            Notificacao.Criar(coord.Id, "Match pendente de aprovação",
                "O grupo Portal de Monitoria Inteligente tem 3 sugestões aguardando decisão.",
                TipoNotificacao.MatchGerado, "GrupoTcc", g2.Id),
            Notificacao.Criar(uAna.Id, "Nova alocação confirmada",
                "Você foi alocada como orientadora do grupo OrientAI — Match de Orientadores.",
                TipoNotificacao.AlocacaoConfirmada, "GrupoTcc", g1.Id),
            Notificacao.Criar(uAnaAluno.Id, "Orientador confirmado",
                "A coordenação confirmou a Profa. Ana Souza como orientadora do seu grupo.",
                TipoNotificacao.AlocacaoConfirmada, "GrupoTcc", g1.Id),
            Notificacao.Criar(uBrunoAluno.Id, "Orientador confirmado",
                "Seu grupo recebeu orientadora oficial.",
                TipoNotificacao.AlocacaoConfirmada, "GrupoTcc", g1.Id),
            Notificacao.Criar(uFelipe.Id, "Convite para grupo",
                "Eduarda Nunes convidou você para o grupo Dashboard LGPD para IES.",
                TipoNotificacao.ConviteGrupo, "GrupoTcc", g3.Id),
            Notificacao.Criar(uHenrique.Id, "Convite para grupo",
                "Você foi convidado ao grupo Dashboard LGPD para IES.",
                TipoNotificacao.ConviteGrupo, "GrupoTcc", g3.Id),
            Notificacao.Criar(uCamila.Id, "Proposta enviada",
                "Sua proposta foi enviada e o match foi gerado. Aguarde a coordenação.",
                TipoNotificacao.PropostaEnviada, "Proposta", prop2.Id),
            Notificacao.Criar(uBruno.Id, "Você aparece no ranking",
                "Há uma sugestão de match com o grupo Portal de Monitoria Inteligente.",
                TipoNotificacao.MatchGerado, "GrupoTcc", g2.Id),
            Notificacao.Criar(admin.Id, "Seed de demonstração",
                "Massa demo carregada. Explore usuários, CRUDs, match e auditoria.",
                TipoNotificacao.Sistema));
        // marcar algumas como lidas
        var nLida = Notificacao.Criar(coord.Id, "Período aberto",
            $"O período {periodo.Nome} está aberto para inscrições.",
            TipoNotificacao.PeriodoAberto, "Periodo", periodo.Id);
        nLida.MarcarLida();
        db.Notificacoes.Add(nLida);
        await db.SaveChangesAsync();

        // ——— Auditoria + e-mails ———
        db.AuditoriaLogs.AddRange(
            AuditoriaLog.Criar(admin.Id, "Seed", "Sistema", null, "Massa de demonstração aplicada", "127.0.0.1"),
            AuditoriaLog.Criar(coord.Id, "Aprovar", "SugestaoMatch", s1.Id.ToString(), "Aprovação demo grupo OrientAI", null),
            AuditoriaLog.Criar(coord.Id, "Criar", "Usuario", uAna.Id.ToString(), "Professor seed", null),
            AuditoriaLog.Criar(null, "Login", "Usuario", coord.Id.ToString(), "Login coordenador (simulado)", null),
            AuditoriaLog.Criar(admin.Id, "SalvarConfig", "ConfiguracaoSistema", "MatchPesos", "Pesos padrão carregados", null));

        var emailOk = EmailOutbox.Criar("aluno.ana@orientai.local", "Orientador confirmado",
            "Olá Ana, sua orientação foi confirmada com a Profa. Ana Souza.");
        emailOk.MarcarEnviado();
        var emailPend = EmailOutbox.Criar("aluno.felipe@orientai.local", "Convite para grupo de TCC",
            "Você recebeu um convite para o grupo Dashboard LGPD.");
        var emailFail = EmailOutbox.Criar("invalido@dominio", "Teste falha SMTP", "Corpo de teste");
        emailFail.MarcarFalha("SMTP desabilitado / host inválido (demo)");
        db.EmailsOutbox.AddRange(emailOk, emailPend, emailFail);

        await db.SaveChangesAsync();
    }

    private static (Usuario U, Professor P) CriarProfessor(
        AppDbContext db, IPasswordHasher hasher, string nome, string email,
        string bio, string keywords, int vagas, bool aceita)
    {
        var u = Usuario.Criar(nome, email, hasher.Hash("Prof@123"), PerfilUsuario.Professor);
        var p = Professor.Criar(u.Id, vagas);
        p.AtualizarPerfil(bio, keywords, vagas, aceita);
        db.Usuarios.Add(u);
        db.Professores.Add(p);
        return (u, p);
    }

    private static void VincularAreasTechs(AppDbContext db, Guid professorId, Guid[] areaIds, Guid[] techIds)
    {
        byte nivel = 4;
        foreach (var a in areaIds.Distinct())
            db.Set<ProfessorArea>().Add(ProfessorArea.Criar(professorId, a, nivel));
        foreach (var t in techIds.Distinct())
            db.Set<ProfessorTecnologia>().Add(ProfessorTecnologia.Criar(professorId, t, nivel));
    }
}
