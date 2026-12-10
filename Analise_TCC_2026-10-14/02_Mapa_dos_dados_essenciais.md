# Mapa dos dados essenciais da base

Os dados centrais são **as competências dos professores e o conteúdo das propostas de TCC**. Alunos, grupos e catálogos dão contexto acadêmico e mantêm os vínculos necessários para a POC.

## Campos existentes no projeto

| Entidade | Informações documentadas |
|---|---|
| Professor | Usuário, biografia, palavras-chave, áreas, tecnologias, vagas e aceite de orientação |
| Aluno | Usuário, matrícula, curso, turma e vínculos aos catálogos |
| Grupo | Título, tema, resumo, palavras-chave, período, criador, membros e status |
| Proposta | Grupo, título, problema, objetivo, resumo, área principal, tecnologias, preferência docente, versão e status |
| Catálogos | Cursos, turmas, períodos, áreas, tecnologias e linhas de pesquisa |

Os vínculos de professor com áreas e tecnologias também podem registrar nível de conhecimento de 1 a 5. Para refletir os dados usados pelo fluxo atual, manter título, tema e resumo do grupo coerentes com sua proposta formal.

## Professor

**Essenciais:** identificador, nome fictício, biografia informativa, áreas, palavras-chave, tecnologias, atividade, aceite e vagas disponíveis.

**Complementos para especializar a base:**

- Subáreas e linhas de pesquisa.
- Métodos dominados, como classificação textual, séries temporais, testes de software ou pesquisa com usuários.
- Disciplinas e experiências relevantes, descritas de forma concreta.
- Domínios de aplicação, como saúde, educação, indústria ou finanças.
- Limites de atuação: conhecimentos que o docente não possui ou não oferece como orientação.

Uma biografia como “atua com tecnologia e Python” é pouco informativa. O texto deve mostrar em quais problemas e métodos o professor tem experiência. Conhecer a mesma ferramenta não significa dominar a mesma especialidade.

## Aluno

**Essenciais:** identificador, nome e e-mail fictícios, matrícula sintética, curso, turma e atividade.

O aluno deve estar ligado a um grupo por meio do cadastro de membros. Competências individuais da equipe podem ser descritas como contexto opcional, sem inventar que o cadastro atual já possui campos próprios para elas.

## Grupo e membros

**Grupo:** identificador, título, tema, resumo, palavras-chave, período, aluno líder e status.

**Membros:** grupo, aluno, liderança e estado de participação ou convite.

Cada grupo deve ter um líder que também conste como membro. A composição deve corresponder ao cenário escolhido: individual, dupla, trio ou quarteto.

## Proposta de TCC

**Essenciais:** identificador, grupo, título, problema, objetivo, resumo, área principal e tecnologias.

**Complementos para especializar a base:**

- Metodologia e métodos técnicos previstos.
- Áreas secundárias para projetos interdisciplinares.
- Domínio de aplicação e público-alvo.
- Artefato previsto, como aplicativo, pipeline, simulador ou estudo comparativo.
- Dados necessários ao desenvolvimento do TCC.
- Forma prevista de avaliação do projeto.
- Limites do escopo de graduação.

O campo de avaliação descreve como aquele TCC será avaliado — por exemplo, testes de usabilidade de um aplicativo ou erro de previsão de consumo. Ele faz parte do tema acadêmico cadastrado.

## Catálogos

| Catálogo | Conteúdo mínimo |
|---|---|
| Curso | ID, nome e sigla |
| Turma | ID, curso, nome e ano/semestre |
| Período | ID, nome e situação |
| Área | ID, nome e descrição |
| Linha de pesquisa | ID, nome, descrição e área relacionada |
| Tecnologia | ID, nome e categoria |

Padronizar nomes e aliases, como “aprendizado de máquina” e “machine learning”, preservando a forma original de escrita quando ela fizer parte da diversidade linguística planejada.

## Informações de controle da própria base

Cada registro deve ter origem, versão e situação de revisão. Registros derivados do mesmo projeto devem manter um vínculo de origem para não serem confundidos com projetos independentes.

Os campos complementares podem ficar nos arquivos da massa de dados na pasta TCC. Sua inclusão não significa que já existam como colunas ou formulários na aplicação.

## Regras de qualidade

1. Usar IDs únicos e referências válidas entre alunos, grupos, propostas e catálogos.
2. Manter curso e turma compatíveis.
3. Garantir que a biografia justifique as competências declaradas.
4. Descrever um problema e um objetivo concretos em cada proposta.
5. Escolher tecnologias coerentes com o método e com o artefato.
6. Distinguir área ampla, especialidade, ferramenta e domínio de aplicação.
7. Marcar cadastros incompletos ou contraditórios quando forem cenários intencionais.
8. Usar pessoas e trajetórias fictícias, com origem sintética documentada.
9. Evitar duplicação acidental de temas e biografias.
10. Manter os dados da massa separados dos repositórios.

## Referências locais

O mapeamento se apoia nas entidades Professor, Aluno, GrupoTcc e Proposta, na documentação de banco e telas e nos contratos de dados do projeto. A leitura documenta o conteúdo dos cadastros, sem revisão de qualidade do código ou execução da aplicação.
