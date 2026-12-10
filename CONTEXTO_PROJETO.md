> Porta de entrada canônica: [`docs/README.md`](docs/README.md).
> Este arquivo é a visão de produto (ciclo de revisão do TCC).
> Ele se sobrepõe a `DemoAgentesHuggingFaces/CONTEXTO_SESSAO_AGENTES.md`.
> Não use os dois como a mesma fonte: o índice diz o que é canônico.
> A nota longa de arquitetura permanece em `DemoAgentesHuggingFaces/arquitetura_agentes_matching_tcc.md`.

# Contexto do Projeto de Gestão de TCC

O objetivo deste projeto é desenvolver um sistema para centralizar os processos de um Trabalho de Conclusão de Curso (TCC).

A plataforma visa facilitar a vida de alunos e professores, unificando a comunicação e todas as informações relevantes do TCC em um único local.

---

### Ciclo de Revisão (Orientador vs. Alunos) em cada Etapa

Para cada etapa que gera um documento, o ciclo que você descreveu se repetiria. O que muda é o **foco da revisão do orientador**.

---

#### **Etapa 1: Revisão do Projeto de Pesquisa (Pré-Projeto)**

1.  **Status Inicial:** `Aguardando Pré-Projeto`
2.  **Ação do Aluno:** O grupo faz o upload do documento do pré-projeto (v1). O status muda para `Pré-Projeto em Revisão`.
3.  **Foco da Revisão do Orientador:**
    *   **Coerência e Alinhamento:** O tema, o problema de pesquisa, os objetivos e a metodologia estão conectados e fazem sentido juntos?
    *   **Viabilidade:** O escopo do trabalho é realista para o tempo disponível? O cronograma proposto é factível?
    *   **Clareza e Relevância:** A justificativa é forte? Os objetivos são claros e mensuráveis?
    *   **Metodologia:** O método escolhido é adequado para responder ao problema de pesquisa?
4.  **Ação do Orientador no Sistema:**
    *   Adiciona comentários gerais sobre o documento. (Ex: "A justificativa precisa ser mais robusta. Conectem com dados do mercado.")
    *   **Decisão:**
        *   **Rejeitar:** O orientador clica em "Solicitar Ajustes". O status muda para `Ajustes no Pré-Projeto`. O sistema notifica os alunos, que podem ver os comentários e fazer o upload de uma nova versão (v2). O histórico da v1 é mantido.
        *   **Aceitar:** O orientador clica em "Aprovar". O sistema registra a aprovação do pré-projeto e atualiza o status geral do TCC para a próxima fase, por exemplo, `Desenvolvimento do Capítulo 1`.

---

#### **Etapa 2: Revisão dos Capítulos (Desenvolvimento)**

Isso se repetiria para cada capítulo ou entrega parcial combinada.

1.  **Status Inicial:** `Aguardando Capítulo 1 (Referencial Teórico)`
2.  **Ação do Aluno:** Upload do Capítulo 1 (v1). Status muda para `Capítulo 1 em Revisão`.
3.  **Foco da Revisão do Orientador:**
    *   **Qualidade da Pesquisa:** As fontes bibliográficas são confiáveis e relevantes (artigos, livros, etc.)?
    *   **Argumentação:** O texto está bem escrito? As ideias são apresentadas de forma lógica e conectada?
    *   **Profundidade:** A revisão da literatura é superficial ou aprofundada?
    *   **Citações e Normas (ABNT):** As citações e referências estão no formato correto?
4.  **Ação do Orientador no Sistema:**
    *   Adiciona comentários. (Ex: "Este parágrafo não tem citação. A fonte é fraca, procure por artigos mais recentes. Aprofundar a discussão sobre o autor X.")
    *   **Decisão:**
        *   **Rejeitar:** "Solicitar Ajustes". O ciclo de revisão para o Capítulo 1 continua até a aprovação.
        *   **Aceitar:** "Aprovar". O status avança para `Aguardando Capítulo 2 (Metodologia)`.

---

#### **Etapa 3: Revisão da Versão Final (Pré-Banca)**

1.  **Status Inicial:** `Aguardando Versão Final para Banca`
2.  **Ação do Aluno:** Upload do documento completo e consolidado (v1). Status muda para `Versão Final em Revisão`.
3.  **Foco da Revisão do Orientador:**
    *   **Visão Holística:** O trabalho como um todo está coeso? A introdução, o desenvolvimento e a conclusão estão alinhados?
    *   **Formatação Final:** Todo o documento está na formatação ABNT exigida? (Sumário, numeração de página, listas, etc.).
    *   **Linguagem e Gramática:** Revisão final de erros de português e clareza da escrita.
    *   **Prontidão:** O trabalho tem qualidade suficiente para ser apresentado a uma banca examinadora?
4.  **Ação do Orientador no Sistema:**
    *   Adiciona os comentários finais de ajuste. (Ex: "Corrigir a numeração do sumário. O resumo precisa ter no máximo 500 palavras. Reescrever o segundo parágrafo da conclusão.")
    *   **Decisão:**
        *   **Rejeitar:** "Solicitar Ajustes Finais". O aluno faz as últimas correções.
        *   **Aceitar:** "Aprovar para Banca". Este é um marco crítico. O sistema pode, a partir daqui, liberar funcionalidades para agendamento da banca, envio do documento para os membros da banca, etc.

### Resumo para o Sistema

Seu sistema precisa ter, no mínimo:

*   **Módulo de TCCs:** Cada TCC é uma entidade principal.
*   **Módulo de Etapas/Status:** Uma máquina de estados que controla o fluxo do TCC.
*   **Módulo de Usuários:** Com papéis (Aluno, Orientador).
*   **Módulo de Documentos:**
    *   Capacidade de upload.
    *   **Versionamento:** `documento_final_v1.pdf`, `documento_final_v2.pdf`.
    *   Associação de cada versão a uma etapa e a um status (Ex: v1 foi `Rejeitada`, v2 foi `Aprovada`).
*   **Módulo de Comentários:**
    *   Comentários associados a uma versão específica de um documento.
    *   Notificações para os usuários quando um novo comentário é feito.

---

### Casos de Uso Principais

---

#### **Professor (Orientador)**

*   **Visualizar Dashboard:** Ver todos os seus TCCs orientados em uma única tela, com o status atual de cada um (ex: "Aguardando Pré-Projeto", "Capítulo 1 em Revisão").
*   **Gerenciar Etapas:** Aprovar uma entrega (documento) para que o sistema avance o TCC para a próxima etapa automaticamente.
*   **Revisar Documento:** Fazer o download do arquivo enviado pelo grupo de alunos para avaliação.
*   **Registrar Feedback (Aceitar/Rejeitar):**
    *   **Aceitar:** Marcar um documento como "Aprovado", registrando a decisão.
    *   **Rejeitar:** Marcar como "Rejeitado com Ajustes", obrigando o aluno a enviar uma nova versão.
*   **Adicionar Comentários:** Escrever um feedback em texto que fica associado a uma versão específica do documento revisado.
*   **Consultar Histórico:** Visualizar todas as versões de um documento que foram enviadas, quem enviou, quando e quais foram os comentários feitos em cada uma.
*   **Comunicar-se:** Enviar e receber mensagens gerais no mural do projeto, que não estão necessariamente ligadas a uma entrega.

---

#### **Aluno**

*   **Visualizar Status do Projeto:** Ver em qual etapa o TCC se encontra e qual é a ação esperada do grupo.
*   **Submeter Documento:** Fazer o upload de um arquivo (pré-projeto, capítulo, etc.) quando o status do TCC permitir.
*   **Verificar Feedback:** Ler os comentários deixados pelo orientador sobre a entrega realizada.
*   **Consultar Histórico de Entregas:** Acessar todas as versões anteriores que foram submetidas e os feedbacks recebidos para entender a evolução.
*   **Receber Notificações:** Ser notificado quando o orientador revisa um trabalho, aprova uma etapa ou envia uma nova mensagem.
*   **Comunicar-se:** Usar o mural do projeto para tirar dúvidas e interagir com o orientador.