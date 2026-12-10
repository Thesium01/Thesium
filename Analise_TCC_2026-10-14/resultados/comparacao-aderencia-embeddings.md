# Comparação de embeddings nos três cenários de aderência

Execução: 2026-10-28T13:39:50-03:00

A proposta é a mesma nos três cenários: PR001, recuperação semântica de orientadores de TCC.
A nota é a média dos cossenos de tema, tecnologia e experiência, em escala de 0 a 100, no mesmo recorte do ranking do OrientAI.
Tokens e tempo são os da chamada daquele par. O custo é a tarifa de lista (Ollama 0, Voyage 0,02 e Jina 0,05 USD por 1 milhão de tokens). Crédito grátis e imposto não entram.
A base não declara um gabarito numérico. A precisão aqui segue a regra pedida: mais alto no melhor caso, mais perto da média no caso médio, mais baixo no pior caso.

## Fonte dos cenários

A massa está em `Analise_TCC_2026-10-14/base_dados/Base_Thesium.json` (versão 1.0, 15 de outubro de 2026): 36 professores, 150 alunos, 60 grupos e 60 propostas fictícias, em 12 famílias de TI. O índice da pasta é `00_LEIA_PRIMEIRO.md`.

O tema sai do catálogo `04_Catalogo_de_temas.csv`, linha T001. A matriz `05_Matriz_de_cenarios.csv` tem 30 cenários (S01–S30) para compor a massa. Esta comparação não executa os 30. Ela fixa a proposta T001/PR001 e escolhe três professores já gravados na base, cada um representando um grau de aderência:

- Melhor cenário: S01, proposta e professor na mesma especialidade. Helena Duarte está marcada como especialista central dessa família.
- Cenário médio: S05, mesma área com subáreas distintas. Joana Peixoto está marcada como especialista de área próxima.
- Pior cenário: contraste de família, no espírito de S12 (tema fora da especialidade coberta). Marina Seixas é especialista central de Jogos, XR e gráfica. S12 não está marcado neste registro; a distância vem da área gravada na base.

A proposta e o grupo G001 trazem os cenários S01, S02, S07, S24, S25, S29 e S30. Os três professores trazem S01, S05, S19 e S10. S24, S25, S29 e S30 são de cadastro (equipe, turma, título e catálogo) e não entram nesta nota.

## Tema usado

T001 / PR001 / G001. Família IA, PLN e recomendação. Âmbito educação. Domínio Educação. Público: coordenação acadêmica.

Título: Recuperação semântica de orientadores de TCC.

Problema: comparar propostas a perfis de um corpo docente fixo, no recorte de uma instituição fictícia.

Objetivo: desenvolver e avaliar um protótipo de recomendação textual para a coordenação, usando esse corpo docente.

Metodologia: embeddings e baseline lexical, com relevância anotada depois por especialistas. Dados previstos: propostas e perfis docentes fictícios em português.

Palavras-chave: IA PLN e recomendação, Educação, PLN, recuperação de informação. Tecnologias: Python, PyTorch e PostgreSQL. Artefato: protótipo de recomendação textual.

O catálogo descreve a expertise docente esperada como PLN e recuperação de informação, e pede um perfil próximo para diferenciar: docente full-stack sem experiência em avaliação de recuperação. Na base, esse papel de contraste próximo ficou com a especialista de área vizinha, não com um perfil full-stack.

## Erros

Nenhum provedor falhou.

## Melhor cenário

PR001 é recuperação semântica de orientadores. P001 Helena Duarte é a especialista central de PLN e recuperação de informação.

Professor altamente aderente. O modelo com a nota mais alta é o mais preciso.

Professor P001, Helena Duarte, Especialista central.
Áreas: IA PLN e recomendação.
Especialidades: busca textual, recomendação por conteúdo, PLN em português.
Métodos: recuperação de informação, aprendizado contrastivo, anotação de relevância.
Disciplinas: Processamento de Linguagem Natural, Recuperação de Informação.
Tecnologias: Python, PyTorch, spaCy, PostgreSQL.
Domínios: educação, serviço público.
Limite declarado: Não atua em classificação de imagens nem em otimização de infraestrutura de redes.
Biografia: Atua em busca textual, recomendação por conteúdo, PLN em português. Conduziu um protótipo fictício de busca de normas institucionais e um estudo de recomendação de especialistas com propostas em português. Sua orientação prioriza recuperação de informação, aprendizado contrastivo, anotação de relevância. Não atua em classificação de imagens nem em otimização de infraestrutura de redes.

| Modelo | Professor | Nota | Tokens | Origem | Tempo (s) | USD | Dimensão | Erro |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| nomic-embed-text (ollama) | Helena Duarte | 82.32 | 1046 | resposta | 5.12 | 0.000000 | 768 | — |
| voyage-4-lite (voyage) | Helena Duarte | 65.85 | 790 | resposta | 23.15 | 0.000016 | 1024 | — |
| jina-embeddings-v5-text-small (jina) | Helena Duarte | 65.29 | 808 | resposta | 1.50 | 0.000040 | 1024 | — |

Ranking deste cenário, do mais preciso ao menos preciso: ollama > voyage > jina.

## Cenário médio

P013 Joana Peixoto cobre a mesma família (IA e PLN), mas em classificação e mineração de opinião, não em busca.

Professor mediamente aderente. O modelo cuja nota fica mais perto da média dos três é o mais preciso.

Professor P013, Joana Peixoto, Especialista de área próxima.
Áreas: IA PLN e recomendação.
Especialidades: mineração de opinião, extração de aspectos, classificação textual.
Métodos: anotação linguística, classificação multiclasse, avaliação macro F1.
Disciplinas: Mineração de Textos, Linguística Computacional.
Tecnologias: Python, spaCy, scikit-learn, pandas.
Domínios: comércio, jurídico.
Limite declarado: Sua atuação em PLN concentra-se em classificação, com pouca experiência em sistemas de busca e recuperação.
Biografia: Atua em mineração de opinião, extração de aspectos, classificação textual. Estudou reclamações de produtos e triagem de solicitações sintéticas por assunto, com categorias revisadas e análise de desbalanceamento. Sua orientação prioriza anotação linguística, classificação multiclasse, avaliação macro F1. Sua atuação em PLN concentra-se em classificação, com pouca experiência em sistemas de busca e recuperação.

| Modelo | Professor | Nota | Tokens | Origem | Tempo (s) | USD | Dimensão | Erro |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| nomic-embed-text (ollama) | Joana Peixoto | 69.09 | 1048 | resposta | 5.12 | 0.000000 | 768 | — |
| voyage-4-lite (voyage) | Joana Peixoto | 52.32 | 800 | resposta | 63.86 | 0.000016 | 1024 | — |
| jina-embeddings-v5-text-small (jina) | Joana Peixoto | 43.33 | 818 | resposta | 1.36 | 0.000041 | 1024 | — |

Ranking deste cenário, do mais preciso ao menos preciso: voyage > jina > ollama.

## Pior cenário

P011 Marina Seixas atua em jogos, interação imersiva e renderização, fora da recuperação textual da proposta.

Professor praticamente nada aderente. O modelo com a nota mais baixa é o mais preciso.

Professor P011, Marina Seixas, Especialista central.
Áreas: Jogos XR e gráfica.
Especialidades: jogos educativos, interação imersiva, renderização.
Métodos: prototipação de mecânicas, avaliação de navegação 3D, perfilamento gráfico.
Disciplinas: Computação Gráfica, Desenvolvimento de Jogos.
Tecnologias: Unity, C#, Blender, Godot, WebGL.
Domínios: educação, patrimônio cultural, treinamento.
Limite declarado: Não trabalha com otimização de consultas SQL nem com análise de sentimento.
Biografia: Atua em jogos educativos, interação imersiva, renderização. Desenvolveu um jogo didático de lógica e uma visita virtual a acervo de demonstração, com alternativas de controle e registro de tarefas. Sua orientação prioriza prototipação de mecânicas, avaliação de navegação 3D, perfilamento gráfico. Não trabalha com otimização de consultas SQL nem com análise de sentimento.

| Modelo | Professor | Nota | Tokens | Origem | Tempo (s) | USD | Dimensão | Erro |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| nomic-embed-text (ollama) | Marina Seixas | 64.21 | 1021 | resposta | 5.17 | 0.000000 | 768 | — |
| voyage-4-lite (voyage) | Marina Seixas | 37.02 | 781 | resposta | 1.54 | 0.000016 | 1024 | — |
| jina-embeddings-v5-text-small (jina) | Marina Seixas | 25.20 | 799 | resposta | 1.13 | 0.000040 | 1024 | — |

Ranking deste cenário, do mais preciso ao menos preciso: jina > voyage > ollama.

A média das notas no cenário médio foi 54.92.

## Ranking final do modelo

Cada primeiro lugar vale 3 pontos, o segundo vale 2 e o terceiro vale 1. Quem falhou não pontua.

1. voyage — 7 pontos
2. jina — 6 pontos
3. ollama — 5 pontos
