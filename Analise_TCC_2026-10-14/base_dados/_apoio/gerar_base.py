from pathlib import Path
from collections import Counter
import csv
import json
import uuid
import math
import sys
from csv_excel import preparar_csvs_para_excel

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'base_dados'
preparar_csvs_para_excel(ROOT)
NS = uuid.UUID('0e81eff1-1e5d-4dbe-940e-e88f535a601e')

def uid(code):
    return str(uuid.uuid5(NS, 'thesium-base-v1:' + code))

def parts(s):
    return [v.strip() for v in s.split('|') if v.strip()]

with (ROOT / '04_Catalogo_de_temas.csv').open(encoding='utf-8-sig', newline='') as f:
    topics = list(csv.DictReader(f, delimiter=';'))
with (ROOT / '05_Matriz_de_cenarios.csv').open(encoding='utf-8-sig', newline='') as f:
    scenario_catalog = list(csv.DictReader(f, delimiter=';'))
families = list(dict.fromkeys(t['familia'] for t in topics))

area_descriptions = [
    'Representação de linguagem, busca textual, mineração de opinião e recomendação baseada em conteúdo.',
    'Modelagem estatística, aprendizado de máquina tabular, previsão e avaliação de generalização.',
    'Processamento de imagens, detecção, rastreamento e segmentação de objetos.',
    'Requisitos, arquitetura, manutenção, testes e qualidade de software.',
    'Modelagem, integração, qualidade, armazenamento e análise de dados.',
    'Segurança de sistemas, identidade, proteção de dados e análise de ameaças.',
    'Comunicação em redes, infraestrutura cloud, consistência e serviços distribuídos.',
    'Sensoriamento, instrumentação, sistemas embarcados e processamento de borda.',
    'Pesquisa com usuários, usabilidade, interfaces e acessibilidade digital.',
    'Aplicações web e mobile, sincronização, regras transacionais e integração.',
    'Jogos, interação imersiva, modelagem tridimensional e renderização.',
    'Modelagem de restrições, algoritmos de otimização e simulação de sistemas.'
]
line_names = [
    ('Recuperação e recomendação textual', 'Mineração e classificação de linguagem'),
    ('Aprendizado tabular e explicabilidade', 'Previsão e análise temporal'),
    ('Reconhecimento e detecção visual', 'Segmentação e processamento de vídeo'),
    ('Arquitetura e manutenção', 'Verificação e testes automatizados'),
    ('Qualidade e integração de dados', 'Modelagem e desempenho de bancos'),
    ('Segurança de aplicações', 'Engenharia de privacidade'),
    ('Redes e avaliação de protocolos', 'Cloud e consistência distribuída'),
    ('Instrumentação e sensoriamento', 'Inferência em dispositivos de borda'),
    ('Usabilidade e pesquisa com usuários', 'Acessibilidade e interação inclusiva'),
    ('Aplicações transacionais', 'Mobile offline e sincronização'),
    ('Jogos e interação imersiva', 'Computação gráfica e renderização'),
    ('Otimização combinatória', 'Simulação de eventos discretos')
]
areas = [dict(id=uid(f'AR{i+1:02}'), codigo=f'AR{i+1:02}', nome=n, descricao=area_descriptions[i], ativo=True) for i,n in enumerate(families)]
lines = []
for a, names in zip(areas, line_names):
    for j, name in enumerate(names):
        code = f'LP{len(lines)+1:02}'
        lines.append(dict(id=uid(code), codigo=code, area_id=a['id'], nome=name, descricao=f'Linha de pesquisa em {name.lower()} com projetos delimitados de graduação.', ativo=True))

course_defs = [('SI','Sistemas de Informação'), ('CC','Ciência da Computação'), ('ADS','Análise e Desenvolvimento de Sistemas'), ('EC','Engenharia da Computação'), ('CD','Ciência de Dados')]
courses = [dict(id=uid(f'C{i+1:02}'), codigo=c, nome=n, ativo=True) for i,(c,n) in enumerate(course_defs)]
periods = [dict(id=uid(f'PER{i+1:02}'), codigo=f'PER{i+1:02}', nome=f'2026.{i+1}', status='Aberto' if i else 'Encerrado', data_inicio=f'2026-0{2 if i==0 else 8}-02', data_fim=f'2026-{6 if i==0 else 12:02}-18') for i in range(2)]
classes = []
for course in courses:
    for j in range(2):
        code = f'TUR{len(classes)+1:02}'
        classes.append(dict(id=uid(code), codigo=code, curso_id=course['id'], nome=f"{course['codigo']} {'Diurno' if j == 0 else 'Noturno'} 2026", ano_semestre='2026.2', turno='Diurno' if j==0 else 'Noturno', ativo=True))

# Nome, categoria, áreas (1–12), especialidades, métodos, disciplinas,
# experiências, domínios, limites e tecnologias. Todos os perfis são fictícios.
prof_defs = [
('Helena Duarte','Especialista central',[1], 'busca textual|recomendação por conteúdo|PLN em português', 'recuperação de informação|aprendizado contrastivo|anotação de relevância', 'Processamento de Linguagem Natural|Recuperação de Informação', 'Conduziu um protótipo fictício de busca de normas institucionais e um estudo de recomendação de especialistas com propostas em português.', 'educação|serviço público', 'Não atua em classificação de imagens nem em otimização de infraestrutura de redes.', 'Python|PyTorch|spaCy|PostgreSQL'),
('Miguel Azevedo','Especialista central',[2], 'dados tabulares|séries temporais|modelos explicáveis', 'validação temporal|classificação supervisionada|detecção de anomalias', 'Aprendizado de Máquina|Estatística Aplicada', 'Investigou previsões de consumo e detecção de eventos atípicos em séries sintéticas, com atenção a vazamento de dados e calibração.', 'energia|finanças|indústria', 'Não oferece orientação principal em tradução automática ou renderização 3D.', 'Python|scikit-learn|pandas|Jupyter'),
('Camila Nogueira','Especialista central',[3], 'segmentação|rastreamento visual|inspeção por imagem', 'anotação de imagens|transfer learning|avaliação por classe', 'Visão Computacional|Processamento de Imagens', 'Desenvolveu em contexto fictício inspeção de superfícies industriais e contagem de veículos, separando imagens por origem na avaliação.', 'indústria|mobilidade|agro', 'Não trabalha com pesquisa de usabilidade ou classificação de documentos jurídicos.', 'Python|OpenCV|PyTorch|CVAT'),
('Rafael Tavares','Especialista central',[4], 'arquitetura de software|testes de contrato|manutenção', 'refatoração incremental|testes de mutação|análise de acoplamento', 'Arquitetura de Software|Teste de Software', 'Coordenou uma migração didática de módulo legado e comparou estratégias de regressão e verificação de contratos de APIs.', 'software legado|APIs', 'Não possui atuação em aquisição de sinais elétricos ou diagnóstico clínico.', 'C#|.NET|xUnit|Docker|Git'),
('Beatriz Lemos','Especialista central',[5], 'qualidade de dados|modelagem dimensional|consultas analíticas', 'ETL|resolução de duplicatas|análise de planos de execução', 'Banco de Dados|Engenharia de Dados', 'Orientou projetos fictícios de integração de bases municipais e melhoria de qualidade de dados de agendamento, com linhagem das transformações.', 'governo|saúde|comércio', 'Não domina segmentação visual nem construção de interfaces imersivas.', 'SQL|PostgreSQL|Python|dbt|Power BI'),
('André Valença','Especialista central',[6], 'autenticação|segurança de aplicações|engenharia de privacidade', 'modelagem de ameaças|análise de controles|avaliação de anonimização', 'Segurança de Software|Privacidade de Dados', 'Construiu laboratórios fictícios de identidade digital e inventário de tratamento de dados, avaliando controles em ambientes isolados.', 'identidade digital|privacidade|governança', 'Não realiza estudos clínicos nem desenvolve algoritmos de roteamento físico.', 'Python|OWASP ZAP|Keycloak|SQL|Docker'),
('Larissa Brandão','Especialista central',[7], 'observabilidade|consistência distribuída|arquiteturas cloud', 'experimentos de desempenho|tracing distribuído|injeção de falhas', 'Sistemas Distribuídos|Computação em Nuvem', 'Comparou estratégias de cache e infraestrutura de pequenos serviços, com medições repetidas de latência e análise de eventos duplicados.', 'serviços digitais|logística|cloud', 'Não atua em redes neurais nem em testes pedagógicos de jogos.', 'Docker|Kubernetes|Redis|Kafka|OpenTelemetry'),
('Tiago Farias','Especialista central',[8], 'sensores|instrumentação|inferência embarcada', 'calibração|telemetria|medição de consumo energético', 'Sistemas Embarcados|Internet das Coisas', 'Prototipou em bancada um sistema de irrigação e uma estação ambiental, comparando transmissão de dados e processamento local.', 'agro|meio ambiente|energia', 'Não orienta como especialista principal previsão financeira ou interfaces de consentimento.', 'ESP32|Arduino|MQTT|MicroPython|TensorFlow Lite'),
('Sofia Menezes','Especialista central',[9], 'acessibilidade web|pesquisa com usuários|privacidade utilizável', 'avaliação de tarefas|inspeção de acessibilidade|entrevista semiestruturada', 'Interação Humano-Computador|Design de Interfaces', 'Investigou barreiras de navegação em bibliotecas digitais e compreensão de preferências de cadastro em protótipos fictícios.', 'serviço público|educação|saúde', 'Não possui experiência em detecção de objetos ou criptografia de baixo nível.', 'Figma|HTML|CSS|axe-core|JavaScript'),
('Daniel Queiroz','Especialista central',[10], 'mobile offline|sincronização|aplicações transacionais', 'modelagem de jornadas|teste de conflitos|recuperação de falhas de conexão', 'Desenvolvimento Mobile|Sistemas Web', 'Criou um coletor fictício de inventário offline e aplicações de agenda com validação de conflitos e persistência local.', 'trabalho de campo|pequenos negócios', 'Não atua em treinamento de redes neurais ou renderização de cenas.', 'Flutter|Dart|SQLite|TypeScript|Node.js'),
('Marina Seixas','Especialista central',[11], 'jogos educativos|interação imersiva|renderização', 'prototipação de mecânicas|avaliação de navegação 3D|perfilamento gráfico', 'Computação Gráfica|Desenvolvimento de Jogos', 'Desenvolveu um jogo didático de lógica e uma visita virtual a acervo de demonstração, com alternativas de controle e registro de tarefas.', 'educação|patrimônio cultural|treinamento', 'Não trabalha com otimização de consultas SQL nem com análise de sentimento.', 'Unity|C#|Blender|Godot|WebGL'),
('Paulo Vilar','Especialista central',[12], 'otimização combinatória|escalonamento|simulação de filas', 'programação inteira|heurísticas|simulação de eventos discretos', 'Pesquisa Operacional|Modelagem e Simulação', 'Formulou escalas de equipes fictícias e problemas de alocação de salas, comparando soluções por viabilidade e custo computacional.', 'logística|gestão acadêmica|saúde', 'Não atua em roteamento de pacotes de redes nem em mensageria distribuída.', 'Python|OR-Tools|SimPy|PuLP'),
('Joana Peixoto','Especialista de área próxima',[1], 'mineração de opinião|extração de aspectos|classificação textual', 'anotação linguística|classificação multiclasse|avaliação macro F1', 'Mineração de Textos|Linguística Computacional', 'Estudou reclamações de produtos e triagem de solicitações sintéticas por assunto, com categorias revisadas e análise de desbalanceamento.', 'comércio|jurídico', 'Sua atuação em PLN concentra-se em classificação, com pouca experiência em sistemas de busca e recuperação.', 'Python|spaCy|scikit-learn|pandas'),
('Eduardo Sales','Especialista de área próxima',[2], 'BI descritivo|estatística exploratória|indicadores', 'análise exploratória|desenho de indicadores|visualização de dados', 'Inteligência de Negócios|Estatística Descritiva', 'Produziu painéis fictícios de vendas e atendimento, conciliando definições de indicadores e qualidade da informação apresentada.', 'comércio|serviços', 'Não atua em validação preditiva temporal, detecção de anomalias ou treinamento de modelos de ML.', 'Power BI|SQL|Excel|pandas'),
('Luiza Cabral','Especialista de área próxima',[3], 'aquisição de imagens|iluminação|processamento clássico', 'filtragem|análise de bordas|calibração de câmera', 'Fundamentos de Imagens|Instrumentação Visual', 'Comparou configurações de iluminação em bancada e métodos clássicos de realce de imagens de superfícies.', 'indústria|laboratório', 'Não possui experiência em anotação de segmentação profunda ou rastreamento de vídeos extensos.', 'Python|OpenCV|NumPy'),
('Felipe Moura','Especialista de área próxima',[4], 'gestão de requisitos|processos ágeis|priorização', 'entrevista de requisitos|modelagem de processo|rastreabilidade funcional', 'Engenharia de Requisitos|Gestão de Projetos', 'Organizou backlog e matrizes de rastreabilidade de um sistema acadêmico fictício, associando critérios de aceite a necessidades dos usuários.', 'gestão acadêmica|serviços', 'Não possui experiência aprofundada em teste de mutação ou avaliação de modelos estatísticos.', 'Jira|Git|Figma|TypeScript'),
('Clara Rezende','Especialista de área próxima',[5], 'bancos relacionais|transações|modelagem de dados', 'modelagem entidade-relacionamento|normalização|testes de integridade', 'Banco de Dados Relacional|Projeto de Sistemas', 'Projetou esquemas fictícios de agenda e estoque, verificando chaves, restrições e conflitos transacionais.', 'comércio|pequenos negócios', 'Não atua em reconciliação probabilística de registros, visão computacional ou aprendizado profundo.', 'SQL|PostgreSQL|SQLite|C#'),
('Vinícius Paiva','Especialista de área próxima',[6], 'segurança de redes|segmentação|controles de comunicação', 'análise de tráfego|modelagem de topologia|testes de políticas', 'Segurança de Redes|Redes de Computadores', 'Simulou segmentação de uma rede de campus e avaliou controles de acesso entre segmentos em laboratório isolado.', 'redes de campus|infraestrutura', 'Não atua em pesquisa com usuários, anonimização estatística ou identidade em aplicativos.', 'Wireshark|Linux|Python|Docker'),
('Renata Bastos','Especialista de área próxima',[7], 'SDN|roteamento|avaliação de protocolos', 'simulação de redes|medição de vazão|análise de perda e atraso', 'Protocolos de Redes|Redes Definidas por Software', 'Comparou políticas de roteamento em topologias sintéticas e observou o efeito de falhas controladas sobre vazão.', 'redes de campus|telecomunicações', 'Não atua em recuperação de normas textuais nem em aprendizado com redes neurais.', 'Mininet|Python|Wireshark|Linux'),
('Caio Siqueira','Especialista de área próxima',[8], 'automação de bancada|microcontroladores|sensoriamento', 'calibração de sensores|controle por limiar|prototipação eletrônica', 'Eletrônica Digital|Microcontroladores', 'Montou uma estação de temperatura e umidade e um alarme de abertura de porta com avaliação de eventos perdidos.', 'meio ambiente|assistência', 'Não possui experiência em inferência neural embarcada ou previsão de séries temporais.', 'ESP32|Arduino|C++|MQTT'),
('Bruna Matos','Especialista de área próxima',[9], 'design visual|arquitetura da informação|prototipação', 'organização de conteúdo|wireframing|avaliação heurística', 'Design de Interfaces|Arquitetura da Informação', 'Redesenhou a navegação de um acervo fictício e organizou componentes visuais de um painel de operação.', 'educação|trabalho', 'Não atua em renderização gráfica de baixo nível e tem experiência limitada em estudos experimentais com usuários.', 'Figma|HTML|CSS'),
('Lucas Pimentel','Especialista de área próxima',[10], 'backend transacional|APIs|integração de sistemas', 'modelagem de domínio|testes de integração|consistência transacional', 'Desenvolvimento Backend|Integração de Sistemas', 'Implementou APIs fictícias de agenda e inscrição em oportunidades, com operações idempotentes e validações de negócio.', 'pequenos negócios|participação comunitária', 'Não domina sincronização offline de dispositivos móveis ou pesquisa em game design.', 'C#|.NET|PostgreSQL|Docker|xUnit'),
('Aline Vasconcelos','Especialista de área próxima',[11], 'modelagem 3D|materiais|organização de cenas', 'modelagem poligonal|otimização de malha|composição visual', 'Modelagem Tridimensional|Computação Gráfica', 'Produziu um acervo tridimensional fictício e avaliou alternativas de geometria para manter detalhes com menor custo gráfico.', 'patrimônio cultural|visualização', 'Não atua em avaliação de aprendizagem, acessibilidade de jogos ou algoritmos de recomendação.', 'Blender|Unity|WebGL'),
('Gustavo Noronha','Especialista de área próxima',[12], 'simulação de filas|estatística de processos|capacidade', 'simulação de eventos discretos|análise de sensibilidade|estimação de espera', 'Simulação de Sistemas|Estatística Aplicada', 'Modelou um atendimento fictício e comparou políticas de fila para estimar espera e ocupação de recursos.', 'serviços|logística', 'Não possui experiência em otimização inteira de grande porte ou mensageria de software.', 'Python|SimPy|NumPy|Jupyter'),
('Isabela Reis','Interdisciplinar',[1,6], 'PLN para segurança|classificação de logs|evidências textuais', 'extração de padrões|anotação de eventos|avaliação de falsos alertas', 'Segurança Aplicada|Mineração de Textos', 'Estudou descrições sintéticas de incidentes e classificação de eventos de segurança, diferenciando contexto textual e sinais operacionais.', 'operação de segurança|governança', 'Não atua em reconhecimento de gestos ou segurança de hardware.', 'Python|spaCy|scikit-learn|Linux'),
('Henrique Alencar','Interdisciplinar',[2,8], 'telemetria|ML embarcado|manutenção preditiva', 'engenharia de atributos de sinais|inferência local|medição de energia', 'Análise de Sinais|Computação de Borda', 'Comparou inferência local e remota em vibrações sintéticas de equipamento, registrando latência e consumo em bancada.', 'indústria|energia', 'Não trabalha com interfaces de consentimento ou geração de conteúdo jurídico.', 'Python|ESP32|TensorFlow Lite|MQTT|NumPy'),
('Letícia Prado','Interdisciplinar',[5,6], 'governança de dados|linhagem|privacidade em pipelines', 'inventário de campos|controle de acesso|avaliação de utilidade de anonimização', 'Governança de Dados|Engenharia de Privacidade', 'Projetou pipelines fictícios que registram origem e transformação de campos pessoais, comparando tratamentos de dados sintéticos.', 'saúde|governança|serviço público', 'Não oferece orientação principal em aprendizado de imagens ou desenvolvimento de jogos.', 'SQL|Python|dbt|PostgreSQL'),
('Pedro Amaral','Interdisciplinar',[9,11], 'acessibilidade de jogos|jogos educativos|interação alternativa', 'avaliação de tarefas|prototipação de controles|estudo de interação', 'Jogos Inclusivos|Interação Humano-Computador', 'Adaptou um jogo didático fictício para controles alternativos e observou compreensão das mecânicas em tarefas delimitadas.', 'inclusão|educação', 'Não possui experiência em otimização de consultas ou roteamento de rede.', 'Godot|Unity|Figma|C#'),
('Natália Costa','Interdisciplinar',[7,10], 'aplicações distribuídas|offline-first|mensageria', 'testes de sincronização|reconciliação de conflitos|injeção de falhas', 'Aplicações Distribuídas|Desenvolvimento Mobile', 'Construiu um inventário fictício com persistência local e sincronização de eventos, verificando duplicação e recuperação após perda de conexão.', 'trabalho de campo|logística', 'Não atua em NLP ou processamento de imagens clínicas.', 'TypeScript|Node.js|SQLite|Redis|Kafka'),
('Otávio Mello','Interdisciplinar',[2,12], 'previsão de demanda|otimização de escalas|planejamento', 'validação temporal|programação inteira|comparação de heurísticas', 'Pesquisa Operacional|Previsão de Demanda', 'Articulou previsões sintéticas de demanda a escalas de atendimento, distinguindo erro preditivo de violação de restrições.', 'saúde|logística|gestão acadêmica', 'Não domina instrumentação de sensores ou renderização 3D.', 'Python|OR-Tools|pandas|PuLP'),
('Elisa Barreto','Generalista',[4,10], 'sistemas web|regras de negócio|integração', 'modelagem de requisitos|desenvolvimento iterativo|teste funcional', 'Sistemas de Informação|Desenvolvimento Web', 'Desenvolveu sistemas fictícios de agenda e inscrição para pequenos negócios, acompanhando requisitos e validação de jornadas.', 'pequenos negócios|participação comunitária', 'Não atua como especialista em visão, ML ou otimização matemática.', 'TypeScript|React|Node.js|PostgreSQL'),
('Gabriel Freitas','Generalista',[4,5], 'aplicações corporativas|persistência relacional|qualidade funcional', 'modelagem de domínio|testes de integração|normalização', 'Programação Orientada a Objetos|Banco de Dados', 'Implementou um sistema fictício de estoque com regras transacionais, API e verificação de consistência dos registros.', 'varejo|serviços', 'Não possui experiência em recuperação semântica ou redes neurais.', 'C#|.NET|SQL|xUnit|Git'),
('Manuela Dias','Generalista',[9,10], 'prototipação web|frontend|jornadas de uso', 'wireframing|teste funcional|inspeção de interface', 'Desenvolvimento Frontend|Projeto de Interfaces', 'Criou protótipos fictícios de serviços públicos e implementou interfaces responsivas para jornadas delimitadas.', 'cidadania|serviço público', 'Não possui formação especializada em experimentos clínicos, criptografia ou renderização gráfica.', 'Figma|React|TypeScript|HTML|CSS'),
('Diego Fontes','Generalista',[7,4], 'entrega de aplicações|contêineres|integração contínua', 'automação de build|teste de integração|monitoramento básico', 'DevOps|Engenharia de Software', 'Organizou entrega de uma aplicação didática em contêineres e automação de testes, com coleta básica de logs.', 'software legado|serviços digitais', 'Não atua em estudos aprofundados de protocolos de rede, otimização de rotas ou NLP.', 'Docker|GitHub Actions|Linux|C#|Git'),
('Cecília Ramos','Generalista',[5,10], 'sistemas administrativos|relatórios|integração de cadastros', 'levantamento de requisitos|modelagem de dados|validação de indicadores', 'Sistemas Administrativos|Banco de Dados', 'Estruturou cadastros fictícios de atendimento e relatórios gerenciais, definindo campos e regras de consistência com usuários.', 'saúde|comércio|gestão acadêmica', 'Não atua em previsão clínica, séries temporais ou visão computacional.', 'SQL|PostgreSQL|Power BI|Python'),
('Vitor Leal','Generalista',[4,10], 'desenvolvimento de sistemas', 'desenvolvimento iterativo', 'Projeto Integrador', 'Docente fictício em início de cadastro. Informou atuação ampla em sistemas, sem detalhar métodos ou orientações anteriores.', 'serviços', 'Especialidades ainda não informadas. O perfil é intencionalmente incompleto.', 'JavaScript|SQL')
]

users = []
def make_user(code, name, email, role, active=True):
    user = dict(id=uid(code), codigo=code, nome=name, email=email, perfil=role, ativo=active, origem='sintetica')
    users.append(user)
    return user

make_user('U-COORD', 'Coordenação Fictícia Thesium', 'coordenacao@thesium.example', 'Coordenador')
make_user('U-ADMIN', 'Administração Fictícia Thesium', 'administracao@thesium.example', 'Admin')

tech_names = []
def add_tech(name):
    if name not in tech_names:
        tech_names.append(name)
    return uid(f'TEC{tech_names.index(name)+1:03}')

professors = []
for i, d in enumerate(prof_defs):
    name,category,area_indices,special,methods,disciplines,experience,domains,limits,technologies = d
    code=f'P{i+1:03}'
    active = i != 22
    accepts = i != 19
    vacancies = 0 if i in [5,14,30] else [1,2,3,4][i%4]
    workload = [0,1,2,4,3][i%5]
    user=make_user('U-'+code,name,f'professor{i+1:03}@thesium.example','Professor',active)
    scenarios=['S01','S05','S19']
    if len(area_indices)>1: scenarios.append('S09')
    if i in [13,16,23]:scenarios.extend(['S06','S08'])
    if vacancies==0:scenarios.append('S20')
    if not accepts:scenarios.append('S21')
    if not active:scenarios.append('S22')
    if i==35:scenarios.extend(['S16','S18'])
    else:scenarios.append('S10')
    if workload>=3:scenarios.append('S23')
    biography=f"Atua em {', '.join(parts(special))}. {experience} Sua orientação prioriza {', '.join(parts(methods))}. {limits}"
    professors.append(dict(
        id=uid(code), codigo=code, usuario_id=user['id'], nome=name, email=user['email'], categoria_perfil=category,
        biografia=biography, palavras_chave=parts(special), especialidades=parts(special), metodos_dominados=parts(methods),
        disciplinas=parts(disciplines), experiencias_relevantes=[experience], dominios_aplicacao=parts(domains), limites_atuacao=limits,
        areas=[dict(area_id=areas[a-1]['id'],nivel_conhecimento=5 if category=='Especialista central' else 4 if category!='Generalista' else 3) for a in area_indices],
        linha_pesquisa_ids=[lines[(a-1)*2+(i%2)]['id'] for a in area_indices],
        tecnologias=[dict(tecnologia_id=add_tech(t),nivel_conhecimento=4 if j<2 else 3) for j,t in enumerate(parts(technologies))],
        usuario_ativo=active, aceita_orientacao=accepts, vagas_disponiveis=vacancies, carga_atual=workload,
        cenario_ids=list(dict.fromkeys(scenarios)), origem='sintetica', versao=1,
        perfil_incompleto_intencional=i==35, revisao_humana_status='Pendente'
    ))

# Tecnologias, entrada, público, artefato, recorte específico e verificação do TCC.
proposal_details = [
('Python|PyTorch|PostgreSQL','Propostas e perfis docentes fictícios em português','coordenação acadêmica','protótipo de recomendação textual','corpo docente fixo de uma instituição fictícia','Relevância das sugestões anotada posteriormente por especialistas'),
('Python|spaCy|FastAPI','Conjunto pequeno de normas públicas selecionadas e perguntas fictícias','atendentes de serviços públicos','interface de busca com trechos de suporte','um único processo de atendimento','Precisão dos trechos recuperados para perguntas previamente definidas'),
('Python|scikit-learn|pandas','Solicitações textuais sintéticas com categorias de assunto','equipe fictícia de triagem','classificador de solicitações','cinco categorias delimitadas e sem emissão de parecer','Macro F1 e erros por categoria'),
('Python|spaCy|Jupyter','Avaliações de produtos abertas ou redigidas para a demonstração','analistas de atendimento','extrator de aspectos em avaliações','entrega qualidade e atendimento','Precisão e recall por aspecto em amostra anotada'),
('Python|PostgreSQL|FastAPI','Dúvidas técnicas e perfis fictícios de competências','equipe de suporte institucional','busca de especialistas por conteúdo','um catálogo técnico pequeno sem histórico de popularidade','Posição de perfis pertinentes segundo anotação humana futura'),
('Python|scikit-learn|pandas','Transações tabulares sintéticas com eventos atípicos conhecidos','analistas fictícios de prevenção','pipeline de detecção de anomalias','uma classe de anomalia e dados sem identificação pessoal','Precisão recall e falsos alertas em classes desbalanceadas'),
('Python|scikit-learn|Jupyter','Agendamentos sintéticos com datas e histórico de presença','gestores de uma clínica fictícia','estudo de previsão de ausência','cenário administrativo sem inferência clínica','Calibração e recall em partição temporal'),
('Python|pandas|Jupyter','Série pública ou simulada de consumo horário','gestores de instalações','comparador de previsões de consumo','horizonte de 24 horas em um edifício simulado','Erro absoluto médio por horizonte de previsão'),
('Python|scikit-learn|pandas','Coorte inteiramente sintética com variáveis acadêmicas','coordenação de curso fictícia','estudo explicável de sinais de risco','hipóteses controladas sem rotular alunos reais','Desempenho preditivo e estabilidade das explicações'),
('Python|scikit-learn|NumPy','Séries públicas ou sintéticas de equipamentos','equipe fictícia de manutenção','pipeline de estimativa de falhas','um tipo de equipamento e validação por período','Recall de falhas e quantidade de alertas indevidos'),
('Python|PyTorch|OpenCV','Imagens públicas de folhas com classes documentadas','pesquisadores de computação aplicada ao agro','classificador visual','poucas classes com separação por origem das imagens','Macro F1 por classe e condição de captura'),
('Python|OpenCV|CVAT','Imagens públicas ou sintéticas de superfícies com defeitos','equipe fictícia de inspeção','detector de defeitos visuais','um material e duas condições de iluminação','Precisão de detecção e IoU quando houver máscaras'),
('Python|OpenCV|PyTorch','Vídeos públicos licenciados ou gerados para demonstração','analistas de mobilidade','contador de veículos em vídeo','uma câmera e um trecho viário simulado','Erro de contagem por intervalo e eventos de oclusão'),
('Python|OpenCV|MediaPipe','Sequências de gestos de base pública ou coleta autorizada','pessoas interessadas em interfaces gestuais','reconhecedor de pequeno vocabulário de gestos','dez gestos sem alegar tradução completa de Libras','Desempenho com participantes não usados no desenvolvimento'),
('Python|PyTorch|CVAT','Imagens abertas de resíduos com máscaras anotadas','equipe fictícia de triagem de resíduos','segmentador de resíduos','três tipos de resíduos em contexto controlado','IoU por classe e análise de objetos sobrepostos'),
('C#|.NET|xUnit|Git','Código didático de um módulo monolítico e seus testes','desenvolvedores de sistemas legados','módulo refatorado com testes','um módulo sem reescrever o sistema inteiro','Regressões detectadas e mudança de acoplamento'),
('C#|.NET|Docker|Pact','Dois serviços didáticos com versões de contrato','equipes de integração de APIs','suíte de testes de contrato','alterações compatíveis e incompatíveis planejadas','Quebras de contrato detectadas e custo de manutenção'),
('C#|xUnit|Stryker.NET','Aplicação pequena com defeitos introduzidos de forma controlada','equipes de qualidade','estudo comparativo de estratégias de teste','um domínio funcional e conjunto conhecido de falhas','Mutantes detectados e esforço de execução'),
('Python|SonarQube|Git','Um módulo de projeto aberto com licença adequada','equipe fictícia de manutenção','inventário priorizado de dívida técnica','amostra de achados revisada manualmente','Concordância da priorização com inspeção técnica'),
('Python|PostgreSQL|Git','Requisitos e testes de um sistema didático','analistas de requisitos','matriz de rastreabilidade requisito-teste','um conjunto pequeno de funcionalidades','Cobertura de requisitos e vínculos incorretos identificados'),
('Python|dbt|PostgreSQL','Agendamentos sintéticos com duplicidades e campos inválidos','equipe fictícia de dados de clínica','pipeline de qualidade de dados','conjunto explícito de regras de consistência','Erros detectados e preservação de registros válidos'),
('SQL|PostgreSQL|Power BI','Vendas produtos e estoque de varejo fictício','gestores de pequeno comércio','data warehouse e painel de vendas','três fontes sintéticas e indicadores delimitados','Reconciliação de totais e integridade dimensional'),
('Python|PostgreSQL|dbt','Duas fontes municipais abertas com formatos distintos','analistas de dados públicos','pipeline de harmonização com linhagem','duas fontes e um assunto comum','Taxa de registros conciliados e erros de transformação'),
('SQL|PostgreSQL|Docker','Carga sintética de tabelas e consultas analíticas','administradores de bancos','estudo de estratégias de índice','banco isolado com carga repetível','Latência de consulta e recursos consumidos'),
('Python|pandas|PostgreSQL','Metadados bibliográficos públicos com variações de grafia','gestores de acervos científicos','pipeline de resolução de duplicatas','duplicatas conhecidas em amostra pequena','Precisão e recall de vínculos propostos'),
('Keycloak|Docker|TypeScript','Contas e cenários de login inteiramente fictícios','desenvolvedores de aplicações','aplicação didática com autenticação multifator','ambiente local sem tentativas contra serviços externos','Resistência aos cenários previstos e erros de autenticação'),
('Python|Git|Gitleaks','Repositório artificial com segredos falsos e exemplos benignos','equipes de desenvolvimento seguro','benchmark de detecção de segredos','credenciais sem validade em qualquer serviço','Precisão recall e falsos positivos'),
('Python|pandas|SQL','Base tabular sintética com atributos quase identificadores','analistas de privacidade','comparador de técnicas de anonimização','um conjunto de atributos e tarefas analíticas delimitadas','Risco aproximado de reidentificação e perda de utilidade'),
('Python|scikit-learn|Linux','Logs gerados em laboratório com eventos rotulados','analistas fictícios de segurança','classificador de eventos suspeitos','sem ataques ou coleta de tráfego de terceiros','Falsos alertas e recall de eventos suspeitos'),
('SQL|Python|PostgreSQL','Esquema e fluxos de um sistema fictício com campos pessoais','responsáveis fictícios por governança','inventário técnico de tratamento','rastreamento de campos em três fluxos delimitados','Completude do inventário frente ao esquema conhecido'),
('Docker|OpenTelemetry|Prometheus','Métricas e traces de três serviços de laboratório','equipes de operação','ambiente demonstrativo de observabilidade','uma cadeia de chamadas e falhas controladas','Tempo para localizar gargalos e completude dos traces'),
('Docker|Python|AWS','Função didática e cargas pequenas geradas localmente','equipes de infraestrutura','estudo de execução em contêineres e serverless','limites de consumo definidos antes da execução','Latência recursos e custo efetivamente observado'),
('Mininet|Python|Wireshark','Topologias pequenas com fluxos de tráfego simulados','estudantes de redes','simulador de políticas SDN','topologias e falhas previamente delimitadas','Vazão perda e atraso por política'),
('Kafka|Node.js|Docker','Eventos sintéticos de atualização de entregas','equipes de integração logística','pipeline orientado a eventos','duplicação e reordenação em ambiente controlado','Consistência final e tratamento de duplicatas'),
('Redis|Node.js|PostgreSQL','Catálogo fictício de produtos com atualizações geradas','equipes de aplicações distribuídas','comparador de invalidação de cache','duas políticas e uma carga sintética','Tempo de desatualização e latência de leitura'),
('ESP32|MicroPython|MQTT','Leituras de umidade em bancada e sinais simulados','estudantes de automação agrícola','protótipo de irrigação','um vaso ou bancada sem implantação em lavoura','Erro de medição e resposta do controle'),
('ESP32|Arduino|MQTT','Medições de bancada com dispositivos de baixa tensão','estudantes de instrumentação','monitor de consumo em bancada','procedimento seguro e um conjunto pequeno de cargas','Erro de medição e perda de telemetria'),
('ESP32|MicroPython|MQTT','Temperatura e umidade de ambiente controlado','estudantes de monitoramento ambiental','estação ambiental','dois sensores e um ponto de coleta','Autonomia comunicação e estabilidade das medidas'),
('ESP32|TensorFlow Lite|Python','Sinais sintéticos de um sensor e classes conhecidas','equipes fictícias de automação industrial','protótipo de inferência de borda','modelo pequeno e um dispositivo','Latência energia e acerto em sinais reservados'),
('ESP32|MQTT|Node.js','Eventos de abertura de uma porta de bancada','usuários de demonstração de sistemas assistivos','protótipo de alerta','ambiente simulado sem vigilância de pessoas','Eventos detectados perdidos e latência do aviso'),
('HTML|CSS|axe-core|Figma','Páginas públicas selecionadas de um portal municipal','usuários de serviços públicos','relatório de acessibilidade e protótipo revisado','cinco páginas e tarefas delimitadas','Barreiras identificadas e sucesso das tarefas quando autorizado'),
('Figma|HTML|CSS','Fluxos e telas de agendamento totalmente fictícios','participantes autorizados de teste de interface','protótipo de agendamento','tarefas administrativas sem dados de pacientes','Tempo erro e compreensão do fluxo'),
('Figma|HTML|axe-core','Acervo demonstrativo com textos de domínio público','leitores com necessidades variadas de navegação','biblioteca digital acessível','consulta e navegação em um pequeno acervo','Barreiras técnicas e realização de tarefas'),
('Figma|HTML|JavaScript','Duas telas fictícias de preferências e consentimento','participantes autorizados de estudo de interface','protótipos comparáveis de cadastro','compreensão da escolha sem coleta de dados sensíveis','Compreensão e erro de escolha em tarefas controladas'),
('Figma|React|TypeScript','Indicadores de operação gerados para demonstração','operadores de um serviço fictício','painel reorganizado','duas versões com os mesmos dados e tarefas','Tempo de localização e erro de interpretação'),
('Flutter|Dart|SQLite','Ocorrências urbanas e coordenadas inteiramente fictícias','usuários de demonstração de cidadania digital','aplicativo de registro geolocalizado','fluxo de registro sem acionar serviços públicos','Integridade do registro e recuperação após interrupção'),
('Flutter|SQLite|Node.js','Inventário sintético e eventos de conexão simulados','equipes de coleta de campo fictícias','aplicativo offline-first','criação edição e sincronização de registros','Perda de registros e resolução de conflitos'),
('TypeScript|React|PostgreSQL','Prestadores horários e reservas fictícias','pequenos prestadores de serviço','agenda web','reserva cancelamento e conflito em um serviço','Cumprimento de regras e consistência transacional'),
('TypeScript|Node.js|PostgreSQL','Oportunidades e candidaturas de instituição fictícia','organização comunitária fictícia','portal de voluntariado','inscrição e acompanhamento de candidaturas','Integridade da jornada e das permissões de acesso'),
('Flutter|Dart|SQLite','Produtos e códigos de demonstração sem dados de clientes','operadores de pequeno varejo fictício','aplicativo de consulta de estoque','leitura de código e atualização de quantidades','Confiabilidade da leitura e consistência de estoque'),
('Godot|GDScript|Figma','Desafios didáticos de lógica produzidos para o protótipo','estudantes iniciantes de programação','jogo educativo','uma mecânica e dez desafios delimitados','Conclusão de tarefas e compreensão das regras'),
('Blender|Unity|C#','Modelos de objetos de acervo produzidos para demonstração','visitantes de acervo virtual','visita virtual interativa','uma sala e poucos objetos tridimensionais','Navegação e tempo de renderização'),
('Unity|C#|Blender','Procedimento industrial fictício e objetos de demonstração','participantes autorizados de treinamento simulado','simulação imersiva','uma sequência segura sem reproduzir operação perigosa','Execução de etapas e erros de navegação'),
('Godot|GDScript|Figma','Jogo simples e controles alternativos de demonstração','participantes autorizados de teste de interação','protótipo de jogo com controles adaptáveis','duas formas de entrada e tarefas equivalentes','Sucesso das tarefas e barreiras de controle'),
('Blender|WebGL|JavaScript','Cena didática com iluminação e geometria controladas','estudantes de computação gráfica','comparador de renderização','uma cena e duas técnicas delimitadas','Taxa de quadros e avaliação visual de artefatos'),
('Python|OR-Tools|NumPy','Coordenadas e demandas sintéticas de entregas','planejadores de logística fictícia','comparador de heurísticas de rotas','até trinta destinos e capacidade de veículo definida','Custo da rota viabilidade e tempo de execução'),
('Python|OR-Tools|PuLP','Salas disciplinas e horários inteiramente sintéticos','coordenação acadêmica fictícia','alocador de salas e horários','um curso e conjunto pequeno de restrições','Conflitos capacidade e atendimento de preferências declaradas'),
('Python|SimPy|NumPy','Distribuições sintéticas de chegada e atendimento','gestores de atendimento fictício','simulador de filas','duas políticas e cenário operacional delimitado','Espera ocupação e sensibilidade aos parâmetros'),
('Python|PuLP|OR-Tools','Tarefas sintéticas com duração e consumo conhecidos','gestores fictícios de recursos computacionais','agendador com restrição de consumo','pequeno conjunto de tarefas e orçamento energético','Violações de restrições custo e duração do escalonamento'),
('Python|PuLP|OR-Tools','Equipe e regras de turnos totalmente fictícias','planejadores fictícios de equipes de saúde','gerador de escalas','uma semana e regras explícitas de disponibilidade','Cobertura de turnos e cumprimento de restrições')
]

first_names = ['Ana','Bruno','Carolina','Davi','Elena','Fábio','Giovana','Heitor','Íris','João','Karen','Leandro','Mirela','Nicolas','Olívia','Pedro','Quésia','Renan','Sabrina','Tales','Úrsula','Vicente','Yasmin','Zeca','Amanda','Breno','Cíntia','Danilo','Ester','Fernando']
surnames = ['Monteiro','Cavalcanti','Pereira','Albuquerque','Lima']
students = []
for i in range(150):
    code=f'A{i+1:03}'; course=courses[i//30]; cls=classes[(i//30)*2+(i%2)]
    name=f'{first_names[i%30]} {surnames[i//30]}'
    active=i not in [148,149]
    user=make_user('U-'+code,name,f'aluno{i+1:03}@thesium.example','Aluno',active)
    students.append(dict(id=uid(code),codigo=code,usuario_id=user['id'],nome=name,email=user['email'],matricula=f'SYN2026{i+1:04}',curso_id=course['id'],turma_id=cls['id'],usuario_ativo=active,origem='sintetica',cenario_ids=['S25']+(['S28'] if not active else [])))

sizes=[1]*15+[2]*15+[3]*15+[4]*15
teams=[];offset=0
for size in sizes:
    teams.append(list(range(offset,offset+size)));offset+=size
# Trocas preservam os 150 alunos e criam grupos interdisciplinares explícitos.
for a,b in [(30,48),(31,49),(32,50),(33,51),(34,52),(35,53)]:
    teams[a][1],teams[b][1]=teams[b][1],teams[a][1]

groups=[];members=[];proposals=[]
for i,(t,detail,team) in enumerate(zip(topics,proposal_details,teams)):
    code=f'G{i+1:03}'; pcode=f'PR{i+1:03}'
    technologies,data_input,audience,artifact,scope,evaluation=detail
    area=areas[i//5]
    scenarios=['S01','S24','S25','S29','S30']
    scenarios += [['S02','S07'],['S03'],['S04','S08'],['S05'],['S11']][i%5]
    if i in [5,6,7,8,9,28,38]:scenarios.append('S09')
    if i in [1,32,54,55,57]:scenarios.append('S06')
    if i in [13,32,53]:scenarios.append('S13')
    if len({students[s]['curso_id'] for s in team})>1:scenarios.append('S26')
    problem=t['problema_e_recorte'].rstrip('.')+'. O recorte considera '+scope+'.'
    objective=f"Desenvolver e avaliar {artifact} para {audience}, usando {scope}."
    methodology=f"{t['metodo_e_avaliacao']}. Trabalhar com {data_input.lower()}. A avaliação será delimitada a: {evaluation.lower()}."
    sentences=[
        f"O projeto investiga {t['titulo'].lower()} no âmbito de {t['ambito'].lower()}.",
        t['problema_e_recorte'].rstrip('.')+'.',
        f"O trabalho propõe {artifact} para {audience}, limitado a {scope}.",
        f"Os dados previstos são {data_input.lower()}.",
        f"A abordagem inclui {t['metodo_e_avaliacao'].lower()} e utiliza {', '.join(parts(technologies))} conforme a função de cada ferramenta.",
        f"A análise do protótipo considera {evaluation.lower()}.",
        'O desenvolvimento deve registrar os procedimentos e as limitações do recorte para permitir a interpretação dos resultados do próprio TCC.'
    ]
    # Variação editorial controlada e compreensível, sem rótulo de orientador.
    if i in [13,32,53]:
        sentences[0]=f"A proposta procura resolver um problema de {t['ambito'].lower()}: {t['problema_e_recorte'][0].lower()+t['problema_e_recorte'][1:]}."
    summary=' '.join(sentences)
    keywords=list(dict.fromkeys([t['familia'],t['ambito']]+[v.strip() for v in t['expertise_docente'].replace(' e ',',').split(',')]))
    course_ids=list(dict.fromkeys(students[s]['curso_id'] for s in team))
    group=dict(id=uid(code),codigo=code,titulo=t['titulo'],tema=t['problema_e_recorte'],resumo=summary,palavras_chave=keywords,periodo_id=periods[1]['id'],criado_por_aluno_id=students[team[0]]['id'],curso_ids=course_ids,quantidade_membros=len(team),status='AguardandoOrientador',orientador_id=None,origem='sintetica',cenario_ids=list(dict.fromkeys(scenarios)))
    groups.append(group)
    for j,s in enumerate(team):
        mcode=f'M{len(members)+1:03}'
        members.append(dict(id=uid(mcode),codigo=mcode,grupo_id=group['id'],aluno_id=students[s]['id'],eh_lider=j==0,status_participacao='Confirmado'))
    proposals.append(dict(id=uid(pcode),codigo=pcode,tema_catalogo_codigo=t['tema_id'],caso_base_id=uid(pcode),grupo_id=group['id'],titulo=t['titulo'],tema=t['problema_e_recorte'],problema=problem,objetivo=objective,resumo=summary,metodologia=methodology,palavras_chave=keywords,area_principal_id=area['id'],areas_secundarias_ids=[areas[1]['id']] if i==38 else [areas[8]['id']] if i==53 else [],tecnologia_ids=[add_tech(n) for n in parts(technologies)],dominio_aplicacao=t['ambito'],publico_alvo=audience,artefato_previsto=artifact,dados_de_entrada=data_input,avaliacao_prevista=evaluation,escopo_graduacao=scope,status='Rascunho' if i%5==0 else 'Enviada',versao=1,preferencia_professor_id=None,origem='sintetica',revisao_humana_status='Pendente',cenario_ids=list(dict.fromkeys(scenarios)),observacao='Proposta fictícia para compor a massa de dados. A avaliação prevista refere-se a este tema de TCC.'))

invites=[]
for j in range(6):
    code=f'CON{j+1:02}'
    invites.append(dict(id=uid(code),codigo=code,grupo_id=groups[j]['id'],aluno_id=students[120+j]['id'],convidado_por_aluno_id=groups[j]['criado_por_aluno_id'],status='Pendente' if j<3 else 'Recusado',integracao_ao_grupo=False,cenario_ids=['S27']))

technology_category = {
    'Python':'Linguagem','C#':'Linguagem','C++':'Linguagem','Dart':'Linguagem','TypeScript':'Linguagem','JavaScript':'Linguagem','SQL':'Linguagem de consulta','GDScript':'Linguagem',
    'PostgreSQL':'Banco de dados','SQLite':'Banco de dados','Redis':'Cache e armazenamento','Power BI':'BI','Excel':'Planilha',
    'ESP32':'Hardware','Arduino':'Plataforma embarcada','MQTT':'Protocolo IoT','MicroPython':'Runtime embarcado','TensorFlow Lite':'Inferência de borda',
    'PyTorch':'Aprendizado de máquina','scikit-learn':'Aprendizado de máquina','spaCy':'PLN','OpenCV':'Visão computacional','MediaPipe':'Visão computacional','CVAT':'Anotação de imagens',
    'pandas':'Tratamento de dados','NumPy':'Computação numérica','Jupyter':'Ambiente de análise','dbt':'Transformação de dados',
    'Docker':'Infraestrutura','Kubernetes':'Orquestração','Linux':'Sistema operacional','AWS':'Cloud','GitHub Actions':'Automação','Git':'Versionamento',
    'OpenTelemetry':'Observabilidade','Prometheus':'Observabilidade','Kafka':'Mensageria','Mininet':'Simulação de redes','Wireshark':'Análise de redes',
    'Unity':'Motor de jogos','Godot':'Motor de jogos','Blender':'Computação gráfica','WebGL':'Renderização',
    'Figma':'Prototipação','HTML':'Marcação','CSS':'Estilo','axe-core':'Acessibilidade','React':'Frontend','Node.js':'Backend','.NET':'Backend','FastAPI':'Backend',
    'xUnit':'Testes','Stryker.NET':'Testes de mutação','Pact':'Testes de contrato','SonarQube':'Análise estática','Jira':'Gestão de requisitos',
    'OWASP ZAP':'Segurança','Keycloak':'Identidade','Gitleaks':'Segurança','OR-Tools':'Otimização','PuLP':'Otimização','SimPy':'Simulação'
}
technologies=[dict(id=uid(f'TEC{i+1:03}'),codigo=f'TEC{i+1:03}',nome=n,categoria=technology_category.get(n,'Ferramenta técnica'),ativo=True) for i,n in enumerate(tech_names)]

def entities_by_id(seq):return {x['id']:x for x in seq}
counts=dict(professores=len(professors),alunos=len(students),grupos=len(groups),membros_confirmados=len(members),convites=len(invites),propostas=len(proposals),usuarios=len(users),cursos=len(courses),turmas=len(classes),periodos=len(periods),areas=len(areas),linhas_pesquisa=len(lines),tecnologias=len(technologies))
base=dict(metadados=dict(nome='Base sintética Thesium',versao='1.0',data_criacao='2026-10-15',fuso='America/Sao_Paulo',origem='Registros fictícios gerados a partir do catálogo de temas e do plano de criação da base.',finalidade='Preparação da massa de dados da POC de TCC.',revisao_humana_status='Pendente',validacao_estrutural='Conferida automaticamente',observacoes=['Nomes e trajetórias são fictícios. E-mails usam o domínio reservado thesium.example.','Não contém senhas, chaves de API, resultados de modelos ou orientadores esperados.','Convites pendentes ou recusados são separados dos 150 vínculos confirmados.','Dois alunos inativos e um perfil docente incompleto são cenários intencionais.','Os campos complementares não representam mudanças de schema nos repositórios.'],quantidades=counts),catalogos=dict(cursos=courses,turmas=classes,periodos=periods,areas=areas,linhas_pesquisa=lines,tecnologias=technologies),usuarios=users,professores=professors,alunos=students,grupos=groups,membros=members,convites=invites,propostas=proposals,cenarios=scenario_catalog)

# Conferência estrutural: relações, quantidades, diversidade e completude.
assert len(professors)==36 and len(students)==150 and len(groups)==60 and len(proposals)==60
assert Counter(p['categoria_perfil'] for p in professors)=={'Especialista central':12,'Especialista de área próxima':12,'Interdisciplinar':6,'Generalista':6}
assert Counter(g['quantidade_membros'] for g in groups)=={1:15,2:15,3:15,4:15}
assert Counter(p['area_principal_id'] for p in proposals)=={a['id']:5 for a in areas}
assert Counter(a['curso_id'] for a in students)=={c['id']:30 for c in courses}
assert len({m['aluno_id'] for m in members})==150
all_entities=users+professors+students+groups+members+invites+proposals+courses+classes+periods+areas+lines+technologies
assert len({x['id'] for x in all_entities})==len(all_entities)
U,A,G,AR,TEC,C,T,PER,LP=map(entities_by_id,[users,students,groups,areas,technologies,courses,classes,periods,lines])
for a in students:
    assert a['usuario_id'] in U and a['curso_id'] in C and a['turma_id'] in T
    assert T[a['turma_id']]['curso_id']==a['curso_id']
for g in groups:
    gm=[m for m in members if m['grupo_id']==g['id']]
    assert len(gm)==g['quantidade_membros'] and sum(m['eh_lider'] for m in gm)==1
    assert any(m['aluno_id']==g['criado_por_aluno_id'] and m['eh_lider'] for m in gm)
    assert g['periodo_id'] in PER and all(m['aluno_id'] in A for m in gm)
for p in professors:
    assert p['usuario_id'] in U and p['biografia'] and all(a['area_id'] in AR for a in p['areas'])
    assert all(t['tecnologia_id'] in TEC and 1<=t['nivel_conhecimento']<=5 for t in p['tecnologias'])
    assert all(l in LP for l in p['linha_pesquisa_ids'])
for p in proposals:
    assert p['grupo_id'] in G and p['area_principal_id'] in AR and all(t in TEC for t in p['tecnologia_ids'])
    assert all(p[k] for k in ['titulo','problema','objetivo','resumo','metodologia','dados_de_entrada','avaliacao_prevista','escopo_graduacao'])
    assert p['resumo']==G[p['grupo_id']]['resumo'] and p['titulo']==G[p['grupo_id']]['titulo']
for invite in invites:
    assert invite['grupo_id'] in G and invite['aluno_id'] in A
    assert not any(m['grupo_id']==invite['grupo_id'] and m['aluno_id']==invite['aluno_id'] for m in members)

json_path=OUT/'Base_Thesium.json'
json_path.write_text(json.dumps(base,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

# Views tabulares: sem perda dos campos de negócio do JSON.
def join_names(ids, lookup):return '\n'.join(lookup[v]['nome'] for v in ids)
P=entities_by_id(professors)
def code_of(identifier, lookup):return lookup[identifier]['codigo']
tables=[]
def table(name,headers,rows,widths=None):tables.append(dict(name=name,headers=headers,rows=rows,widths=widths or []))
summary_rows=[['Professores',len(professors),'12 centrais, 12 de área próxima, 6 interdisciplinares e 6 generalistas'],['Alunos',150,'30 por curso'],['Grupos',60,'15 individuais, 15 duplas, 15 trios e 15 quartetos'],['Propostas',60,'Cinco propostas por família de TI'],['Membros confirmados',150,'Cada aluno tem um vínculo confirmado'],['Convites',6,'Três pendentes e três recusados, fora da composição confirmada'],['Áreas de TI',12,'Famílias do catálogo de temas'],['Linhas de pesquisa',24,'Duas linhas por área'],['Tecnologias',len(technologies),'Ferramentas associadas aos perfis e às propostas'],['Cursos',5,'SI, CC, ADS, EC e CD'],['Turmas',10,'Duas por curso'],['Períodos',2,'Projetos vinculados a 2026.2'],['Usuários',len(users),'Inclui coordenação e administração fictícias']]
table('Resumo',['Componente','Quantidade','Composição'],summary_rows,[28,14,90])
table('Professores',['Código','Nome fictício','Tipo de perfil','Áreas','Biografia','Palavras-chave','Especialidades','Métodos dominados','Disciplinas','Experiência relevante','Domínios','Limites de atuação','Ativo','Aceita orientação','Vagas','Carga atual','Perfil incompleto','Cenários','Revisão humana','E-mail fictício','ID','Usuário ID'],[[p['codigo'],p['nome'],p['categoria_perfil'],join_names([a['area_id'] for a in p['areas']],AR),p['biografia'],'\n'.join(p['palavras_chave']),'\n'.join(p['especialidades']),'\n'.join(p['metodos_dominados']),'\n'.join(p['disciplinas']),'\n'.join(p['experiencias_relevantes']),'\n'.join(p['dominios_aplicacao']),p['limites_atuacao'],'Sim' if p['usuario_ativo'] else 'Não','Sim' if p['aceita_orientacao'] else 'Não',p['vagas_disponiveis'],p['carga_atual'],'Sim' if p['perfil_incompleto_intencional'] else 'Não',', '.join(p['cenario_ids']),p['revisao_humana_status'],p['email'],p['id'],p['usuario_id']] for p in professors],[12,24,25,28,80,28,30,35,30,65,28,60,12,18,10,12,18,30,18,42,40,40])
competencies=[]
for p in professors:
    for a in p['areas']:competencies.append([p['codigo'],'Área',AR[a['area_id']]['codigo'],AR[a['area_id']]['nome'],a['nivel_conhecimento'],a['area_id']])
    for l in p['linha_pesquisa_ids']:competencies.append([p['codigo'],'Linha de pesquisa',LP[l]['codigo'],LP[l]['nome'],None,l])
    for t in p['tecnologias']:competencies.append([p['codigo'],'Tecnologia',TEC[t['tecnologia_id']]['codigo'],TEC[t['tecnologia_id']]['nome'],t['nivel_conhecimento'],t['tecnologia_id']])
table('Competências',['Professor','Tipo','Código do item','Nome','Nível 1 a 5','Item ID'],competencies,[14,23,18,55,16,40])
table('Alunos',['Código','Nome fictício','Matrícula sintética','Curso','Turma','Ativo','E-mail fictício','Cenários','ID','Usuário ID'],[[a['codigo'],a['nome'],a['matricula'],C[a['curso_id']]['nome'],T[a['turma_id']]['nome'],'Sim' if a['usuario_ativo'] else 'Não',a['email'],', '.join(a['cenario_ids']),a['id'],a['usuario_id']] for a in students],[12,27,24,42,30,12,40,22,40,40])
table('Grupos',['Código','Título','Tema','Resumo','Palavras-chave','Período','Líder','Cursos dos membros','Membros confirmados','Status','Cenários','ID'],[[g['codigo'],g['titulo'],g['tema'],g['resumo'],'\n'.join(g['palavras_chave']),PER[g['periodo_id']]['nome'],A[g['criado_por_aluno_id']]['codigo'],join_names(g['curso_ids'],C),g['quantidade_membros'],g['status'],', '.join(g['cenario_ids']),g['id']] for g in groups],[12,48,65,100,32,14,14,40,23,27,38,40])
table('Membros',['Código','Grupo','Aluno','Nome fictício','Líder','Participação','ID'],[[m['codigo'],G[m['grupo_id']]['codigo'],A[m['aluno_id']]['codigo'],A[m['aluno_id']]['nome'],'Sim' if m['eh_lider'] else 'Não',m['status_participacao'],m['id']] for m in members],[12,12,12,28,12,18,40])
table('Convites',['Código','Grupo','Aluno convidado','Convidado por','Status','Integra a equipe','Cenário','ID'],[[x['codigo'],G[x['grupo_id']]['codigo'],A[x['aluno_id']]['codigo'],A[x['convidado_por_aluno_id']]['codigo'],x['status'],'Não',', '.join(x['cenario_ids']),x['id']] for x in invites],[12,12,20,18,18,20,14,40])
table('Propostas',['Código','Grupo','Tema catálogo','Título','Problema','Objetivo','Resumo','Área principal','Áreas secundárias','Palavras-chave','Domínio','Status','Versão','Revisão humana','Cenários','ID'],[[p['codigo'],G[p['grupo_id']]['codigo'],p['tema_catalogo_codigo'],p['titulo'],p['problema'],p['objetivo'],p['resumo'],AR[p['area_principal_id']]['nome'],join_names(p['areas_secundarias_ids'],AR),'\n'.join(p['palavras_chave']),p['dominio_aplicacao'],p['status'],p['versao'],p['revisao_humana_status'],', '.join(p['cenario_ids']),p['id']] for p in proposals],[12,12,16,48,80,75,110,32,32,32,26,18,12,20,40,40])
table('Detalhes TCC',['Proposta','Metodologia','Tecnologias','Público-alvo','Artefato previsto','Dados de entrada','Avaliação prevista do TCC','Escopo de graduação','Caso base ID'],[[p['codigo'],p['metodologia'],join_names(p['tecnologia_ids'],TEC),p['publico_alvo'],p['artefato_previsto'],p['dados_de_entrada'],p['avaliacao_prevista'],p['escopo_graduacao'],p['caso_base_id']] for p in proposals],[14,100,30,42,48,85,80,80,40])
academic=[]
for c in courses:academic.append(['Curso',c['codigo'],c['nome'],'','',None,c['id']])
for t in classes:academic.append(['Turma',t['codigo'],t['nome'],C[t['curso_id']]['codigo'],t['ano_semestre'],t['turno'],t['id']])
for p in periods:academic.append(['Período',p['codigo'],p['nome'],'',p['status'],f"{p['data_inicio']} a {p['data_fim']}",p['id']])
table('Acadêmico',['Tipo','Código','Nome','Curso relacionado','Situação ou semestre','Turno ou intervalo','ID'],academic,[18,14,48,24,25,35,40])
research=[]
for a in areas:research.append(['Área',a['codigo'],a['nome'],'',a['descricao'],a['id']])
for l in lines:research.append(['Linha de pesquisa',l['codigo'],l['nome'],AR[l['area_id']]['codigo'],l['descricao'],l['id']])
table('Áreas e linhas',['Tipo','Código','Nome','Área relacionada','Descrição','ID'],research,[23,14,55,22,90,40])
table('Tecnologias',['Código','Nome','Categoria','Ativo','ID'],[[t['codigo'],t['nome'],t['categoria'],'Sim',t['id']] for t in technologies],[14,32,32,14,40])
table('Cenários',list(scenario_catalog[0]),[list(x.values()) for x in scenario_catalog],[15,26,14,70,90])
table('Usuários',['Código','Nome fictício','E-mail fictício','Perfil','Ativo','ID'],[[u['codigo'],u['nome'],u['email'],u['perfil'],'Sim' if u['ativo'] else 'Não',u['id']] for u in users],[18,32,45,20,12,40])
(OUT/'_apoio'/'tabelas.json').write_text(json.dumps(tables,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(counts,ensure_ascii=False))
print('JSON gravado. Relações e contagens conferidas. Revisão humana permanece pendente.')
