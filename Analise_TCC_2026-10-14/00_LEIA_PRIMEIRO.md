# Preparação da base de dados do Thesium

O foco desta etapa é preparar uma base especializada de professores, alunos, grupos e propostas de TCC de TI/TECH. Os materiais descrevem quais dados criar, como organizá-los e quais cenários representar.

1. [Arquivos da base e evidências da preparação](01_Artefatos_e_evidencias.md).
2. [Mapa dos dados essenciais](02_Mapa_dos_dados_essenciais.md).
3. [Plano de criação da base](03_Plano_de_criacao_da_base.md).
4. [Catálogo de 60 temas de TI/TECH](04_Catalogo_de_temas.csv).
5. [Cenários para compor a massa](05_Matriz_de_cenarios.csv).
6. [Estruturas de cadastro para preencher](estruturas_cadastro/LEIA_PRIMEIRO.md).

A base preenchida contém **36 professores, 150 alunos, 60 grupos e 60 propostas**, distribuídas em 12 famílias de TI.

Arquivos gerados em 15 de outubro de 2026:

- [Base completa em JSON](base_dados/Base_Thesium.json).
- [Base em Excel XLS formatado](base_dados/Base_Thesium.xls).
- [Base em Excel XLSX formatado](base_dados/Base_Thesium.xlsx).

Os CSVs usam UTF-8 com BOM para reconhecimento automático no Microsoft Excel. As planilhas têm largura ajustada ao conteúdo, quebra de texto e altura de linha adequada. CSV, XLS e XLSX foram abertos no Microsoft Excel para conferir acentuação e integridade, mantendo os mesmos registros e cabeçalhos.

Os registros são fictícios. Foram conferidos automaticamente IDs, vínculos e quantidades; a revisão humana do conteúdo acadêmico permanece pendente. O catálogo e as estruturas de cadastro continuam disponíveis para ampliar a massa.

Os dados devem preservar a especialização dos professores, o problema e a metodologia de cada TCC e a coerência dos vínculos acadêmicos. Isso permitirá reutilizar a base na avaliação futura da hipótese, sem escolher modelos ou definir a execução dos testes nesta etapa.

Todos os materiais ficam nesta subpasta da pasta TCC. Os repositórios e o documento original do TCC foram preservados.
