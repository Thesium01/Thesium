SET NOCOUNT ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
BEGIN TRAN;
DELETE FROM HistoricosAlocacao;
DELETE FROM Alocacoes;
DELETE FROM DecisoesOrientacao;
DELETE FROM SugestoesMatch;
DELETE FROM ComentariosProposta;
DELETE FROM DocumentosProposta;
DELETE FROM PropostasTecnologias;
DELETE FROM Propostas;
DELETE FROM MembrosGrupo;
DELETE FROM Notificacoes;
UPDATE GruposTcc SET OrientadorId = NULL;
DELETE FROM GruposTcc;
UPDATE p
SET VagasDisponiveis = CASE u.Email
    WHEN 'prof.ana@orientai.local' THEN 4
    WHEN 'prof.bruno@orientai.local' THEN 3
    WHEN 'prof.carla@orientai.local' THEN 2
    WHEN 'prof.diego@orientai.local' THEN 1
    WHEN 'prof.elena@orientai.local' THEN 3
    ELSE p.VagasDisponiveis
END
FROM Professores p
INNER JOIN Usuarios u ON u.Id = p.UsuarioId;
COMMIT;
SELECT 'grupos' AS k, COUNT(*) AS n FROM GruposTcc
UNION ALL
SELECT 'profs_vagas', SUM(VagasDisponiveis) FROM Professores;
