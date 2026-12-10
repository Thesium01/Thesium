# Estruturas de cadastro da base

Esta pasta contém campos vazios para orientar o preenchimento da massa fictícia.

| Arquivo | Conteúdo |
|---|---|
| `professor.estrutura.json` | Identificação, biografia, especialidades, métodos, tecnologias e disponibilidade |
| `proposta.estrutura.json` | Tema, problema, objetivo, metodologia, tecnologias e escopo de um TCC |
| `pessoas_grupos.estrutura.csv` | Aluno, curso, turma e vínculo de participação em grupo |

Os JSONs representam a organização dos arquivos da massa. Campos complementares não pressupõem que existam como campos próprios na aplicação. Valores vazios ou `null` devem ser preenchidos e revisados.

O CSV usa ponto e vírgula como separador e reúne o vínculo aluno–grupo para facilitar a preparação. Na entrega final, alunos, grupos e membros podem ficar em arquivos separados.

Usar IDs estáveis, pessoas fictícias e origem sintética documentada. `caso_base_id` permite identificar versões do mesmo projeto, caso sejam criadas. Não preencher automaticamente um orientador esperado: as propostas devem descrever problemas acadêmicos por si mesmas.

Os arquivos ainda não contêm registros completos da massa.
