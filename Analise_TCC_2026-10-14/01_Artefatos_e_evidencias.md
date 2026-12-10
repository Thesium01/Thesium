# Arquivos da base e evidências da preparação

Nesta etapa, os artefatos devem documentar a criação e a qualidade da massa de dados: quem são os professores e alunos fictícios, quais temas os grupos desenvolvem e como os registros se relacionam.

| Arquivo a produzir | Conteúdo | Finalidade |
|---|---|---|
| `professores.jsonl` | Biografia, especialidades, métodos, áreas, tecnologias, experiência e disponibilidade | Representar competências docentes com profundidade |
| `alunos.csv` | Identificação fictícia, matrícula, curso, turma e atividade | Representar os autores das propostas |
| `grupos.csv` | Identificador, título, tema, resumo, período e líder | Organizar as equipes e seus projetos |
| `membros.csv` | Relação entre aluno e grupo, liderança e estado de participação | Documentar a composição das equipes |
| `propostas.jsonl` | Problema, objetivo, resumo, metodologia, tecnologias e escopo | Descrever o conteúdo acadêmico dos TCCs |
| `catalogos.json` | Cursos, turmas, períodos, áreas, linhas de pesquisa e tecnologias | Padronizar os cadastros e suas referências |
| `dicionario_de_dados.md` | Significado, tipo e obrigatoriedade dos campos | Explicar como preencher e interpretar a base |
| `ficha_da_base.md` | Origem sintética, volumes, distribuição temática e versão | Documentar a composição da massa |
| `revisao_da_base.csv` | Registro revisado, problema encontrado, correção e responsável | Evidenciar conferência de plausibilidade e consistência |
| `resumo_da_base.csv` | Contagens de professores, alunos, grupos, temas e cenários | Demonstrar cobertura e diversidade |

Os catálogos de temas e cenários já preparados servem de insumo para preencher esses arquivos. As estruturas da pasta `estruturas_cadastro` orientam o preenchimento inicial.

## O que anexar à proposta nesta fase

- Mapa dos dados essenciais e plano de criação da base.
- Catálogo dos temas de TI e matriz de cenários contemplados.
- Dicionário dos campos e ficha de composição da massa.
- Exemplos de registros completos, identificados como fictícios, quando forem produzidos.
- Resumo da distribuição e registro de revisão, depois que a base estiver preenchida.

Esses materiais evidenciam a preparação dos dados necessários à pesquisa. A comprovação da hipótese ocorrerá em uma etapa posterior, com a avaliação da base e dos resultados.

## Materiais existentes que servem de referência

- `TCC - v2.docx`: problema, hipótese e descrição da proposta.
- `Back-end/docs/02-banco-de-dados.md`: entidades e relacionamentos.
- `Back-end/docs/06-telas.md`: informações solicitadas nos cadastros.
- `Back-end/docs/tcc/DUVIDAS-NEGOCIO.md`: significado de áreas, tecnologias e linhas.
- `Back-end/docs/MASSA-DEMO.md`: massa demonstrativa documentada com 18 professores, 60 alunos e 25 grupos. É uma referência de conteúdo, sem confirmação de uma instância de banco em execução.

A preparação proposta amplia a diversidade e a profundidade dos dados descritos nesses materiais.
