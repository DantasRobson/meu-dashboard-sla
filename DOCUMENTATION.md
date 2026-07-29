# Manual de Documentação Técnica e Operacional
## Projeto: Painel Executivo de Saúde Operacional (Governança de Dados / Master Data)

Este documento descreve detalhadamente a arquitetura técnica, fluxo de dados, lógica de callbacks, estrutura de estilos, guias de implantação e operação do **Painel Executivo de Governança de Dados**.

---

## 📁 1. Arquitetura de Arquivos e Pastas

O repositório do projeto está estruturado da seguinte forma:

```text
├── assets/
│   └── style.css          # Design System e folha de estilos corporativos claros
├── requirements.txt       # Declaração de dependências do Python
├── README.md              # Guia rápido de inicialização local e implantação
├── DOCUMENTATION.md       # Este manual de documentação completa do projeto
└── mdm.py                 # Arquivo fonte principal contendo a aplicação Dash e Flask
```

---

## ⚙️ 2. Arquitetura Técnica e Stack

A aplicação foi desenvolvida sob o paradigma de Single Page Application (SPA) reativa utilizando:

* **Python 3.9+:** Linguagem base de processamento e backend.
* **Dash (Plotly):** Framework web reativo baseado em React.js e Flask, responsável pelo gerenciamento de estados (`dcc.Store`), estrutura de layouts (`html.Div`, `dcc.Graph`) e reatividade.
* **Pandas:** Biblioteca de manipulação de dados em memória. Responsável pelo parsing, limpeza, tipagem, agrupamentos (`groupby`) e filtros por data.
* **Plotly:** Motor de renderização de gráficos interativos com suporte nativo a SVG e WebGL.
* **CSS Grid / Flexbox:** Arquitetura CSS responsiva pura, otimizada para desktops corporativos e tablets.

---

## 📈 3. Fluxo de Dados e Ciclo de Vida da Informação

O ciclo de leitura e exibição das informações segue o diagrama lógico abaixo:

```mermaid
graph TD
    A[Início do App] --> B{Possui Arquivo Local?}
    B -- Sim --> C[obter_dados_arquivo_inicial]
    B -- Não --> D[Exibe Painel Vazio]
    C --> E[Gera Data URI Base64]
    E --> F[Salva no store-raw]
    D --> G[Usuário faz Upload de Planilha]
    G --> F
    F --> H[parse_raw_data]
    H --> I[Aplica delimitador e encoding selecionados]
    I --> J[tratar_dataframe em Pandas]
    J --> K[Salva no store-df]
    K --> L[update_mapping_dropdowns]
    K --> M[update_date_picker_limits]
    K --> N[update_dashboard_content]
    L --> N
    M --> N
    N --> O[Filtra por Data e Filtros Gerais]
    O --> P[Gera KPIs e Gráficos]
    P --> Q[Gera Insights Dinâmicos]
    Q --> R[Renderiza na Interface]
```

### Componentes de Sessão (`dcc.Store`)
Para garantir a privacidade e segurança do usuário (RNF07), nenhum dado é retido no servidor. As informações ficam salvas apenas na sessão do navegador:
1. `store-raw`: Dicionário contendo os dados brutos em formato Data URI Base64 e o nome do arquivo.
2. `store-df`: Lista de dicionários representando o DataFrame processado final em memória.
3. `store-error`: Mensagem de texto descrevendo o erro ocorrido caso o parse falhe.
4. `store-filename`: String com o nome do arquivo atualmente carregado.

---

## 🎛️ 4. Configurações de Mapeamento Dinâmico (6 Dimensões)

Diferente de dashboards rígidos, esta aplicação é capaz de ler qualquer arquivo estruturado em linhas e colunas através do painel de **Mapeamento de Colunas** na barra lateral. São mapeados:

| Dimensão Lógica | Finalidade Operacional | Palavras-Chave de Busca Automatizada |
| :--- | :--- | :--- |
| **Analista** | Lista os responsáveis pela condução do ticket. Alimenta os KPIs e a tabela de produtividade. | `analista`, `criado por`, `responsável`, `executor`, `atendente`, `usuario` |
| **Status** | Situação do ticket (Ex: Concluído, Cancelado, Pendente). Controla os cálculos de SLA. | `status`, `situação`, `situacao`, `sla`, `resultado`, `estado` |
| **Tipo Cadastro** | Categoria do cadastro (Clientes, Fornecedores, etc). Alimenta o gráfico de barras azuis. | `cadastro`, `grupo`, `categoria`, `tema`, `empresa`, `produto` |
| **Área Demandante** | Setor corporativo que realizou o pedido. Alimenta o top 5 de barras laranjas. | `área`, `area`, `demandante`, `setor`, `depto`, `departamento`, `solicitante` |
| **Tipo Solicitação** | Ação requerida (Criação, Atualização, etc). Alimenta as barras roxas. | `tipo`, `natureza`, `ação`, `acao`, `status solicitação` |
| **Data do Chamado** | Campo cronológico. Estabelece os limites dinâmicos do calendário. | `data`, `criado em`, `data criacao`, `abertura`, `emissão`, `date` |

---

## 🔍 5. Lógica de Negócios e Métricas Chave (KPIs)

### KPIs do Nível 1
* **Chamados Recebidos:** Contagem total de registros ativos na seleção (`len(df_filtrado)`).
* **Concluídos:** Tickets categorizados como *"Concluídos"*. Exibe o número absoluto e o percentual em relação ao total.
* **Em Andamento:** Tickets cuja palavra do status corresponda às chaves de andamento (abertos, pendentes, aguardando aprovação).
* **Atendimento no SLA:** Percentual acumulado de registros cuja coluna `Status` corresponda aos valores selecionados pelo usuário em *"Valores Dentro do SLA"*.
* **Colaboradores:** Contagem distinta (`nunique()`) de analistas atuantes nos dados filtrados.

### Insights Dinâmicos Automáticos
Abaixo de cada painel de gráficos, a aplicação analisa os dados em memória e redige automaticamente observações de apoio à tomada de decisão:
* **Insight de Demandas:** Identifica as 3 maiores demandas do período e calcula seu percentual agregado (ex: *"A, B e C representam 83% da demanda da operação"*).
* **Insight de Áreas:** Calcula o percentual somado dos 5 maiores setores solicitantes da empresa.
* **Insight de Saúde:** Avalia o índice global do SLA:
  * `>= 90%`: Texto verde elogiando a eficiência operacional.
  * `>= 70%`: Texto azul orientando acompanhamento.
  * `< 70%`: Alerta em vermelho indicando risco crítico de entregas.
* **Insight de Tipos:** Identifica qual a ação de maior ocorrência (ex: *Criação ou Atualização*) e indica sua porcentagem sobre a volumetria da equipe.

---

## 💻 6. Detalhes das Funções Auxiliares do Código

O arquivo [mdm.py](file:///c:/Users/Robson%20Melo/Downloads/MEUS_PROJETOS/meusprojetospessoais/mdm/mdm.py) possui rotinas auxiliares fundamentais:

* `encontrar_arquivo_dados()`: Vasculha sequencialmente os diretórios `Downloads/MDM`, `Downloads` e a pasta raiz em busca do arquivo `.csv` ou `.xlsx` modificado por último.
* `tratar_dataframe(df)`: Limpa colunas fantasmas geradas pelo Excel (como `Unnamed`) e garante compatibilidade de tipos.
* `obter_dados_arquivo_inicial()`: Chamado na inicialização. Caso encontre um arquivo local compatível, converte-o para base64 alimentando o `store-raw` de forma unificada.
* `categorizar_resultado(status, concluido_list, andamento_list)`: Compara a string de status de cada linha com as palavras catalogadas de conclusão ou andamento, mapeando a métrica para o Donut de Saúde.

---

## 🎛️ 7. Ciclo de Callbacks do Dash

A dinâmica reativa da interface é gerenciada por 8 callbacks:

1. **`update_raw_store`:** Ouve a zona de upload ou o clique do botão "Excluir Dados". Redireciona o arquivo para o `store-raw` ou limpa o estado.
2. **`parse_raw_data`:** Ouve alterações em `store-raw`, delimitadores ou encodings. Tenta decodificar o arquivo binário em CSV/Excel através do Pandas e atualiza o `store-df` ou o `store-error`.
3. **`update_error_alert`:** Ouve o `store-error` e exibe mensagens de erro em vermelho na tela ou oculta o componente caso esteja vazio.
4. **`update_file_summary`:** Ouve o `store-df` e gera dinamicamente a ficha estatística do dataset na barra lateral (Total de linhas, colunas, tipos de dados e nulos por coluna).
5. **`toggle_advanced_panel`:** Ouve o clique do botão de engrenagem e alterna o estilo display (`none`/`block`) do painel avançado.
6. **`toggle_layout`:** Controla a exibição das grids. Se não há dados no `store-df`, oculta as métricas e exibe o estado de alerta vazio.
7. **`update_mapping_dropdowns`:** Ouve a inserção de dados no `store-df`, varre os nomes das colunas e preenche as opções de mapeamento das 6 dimensões.
8. **`update_date_picker_limits`:** Ouve o mapeamento da coluna de data. Converte as datas e atualiza os limites de calendário no DatePickerRange.
9. **`update_filters`:** Mantém os filtros dropdown sincronizados com os dados mapeados.
10. **`update_dashboard_content`:** O callback principal. Recebe os dados, colunas mapeadas, intervalo de data selecionado, filtros, cores e parâmetros de nulos. Filtra e processa as tabelas, calcula os 5 KPIs, plota os gráficos formatados e gera os textos de insights.

---

## 🎨 8. Manual de Estilos e Layout Visual

Os layouts visuais foram projetados para garantir sofisticação e profissionalismo.

* **Cabeçalho:** Fundo gradiente em azul marinho (#0d233a a #0a1829), com borda inferior destacada em azul royal (#1a73e8) e fonte Inter em peso semibold e bold.
* **Cards Executivos:** Borda sutil de 1px cinza (#e2e8f0), cantos arredondados (8px) e sombras com propriedades de difusão de luz natural, proporcionando o efeito de profundidade.
* **Donut de Saúde:** Cores fixadas diretamente na lógica (Verde #2e7d32, Laranja #f57c00, Cinza #94a3b8) para manter fidelidade estrita ao dashboard executivo corporativo tradicional de Governança.
* **Filtros e Inputs:** Altura fixada em 34px com bordas suaves para um alinhamento limpo na barra de ferramentas lateral.

---

## ☁️ 9. Guia de Deploy e Hospedagem em Produção

### Deploy em Servidores Linux / Plataformas PaaS (Render, Heroku)
A aplicação expõe a variável Flask `server` para que servidores WSGI de produção gerenciem as requisições. 

1. Certifique-se de que o arquivo `requirements.txt` esteja na raiz com todas as dependências instaladas.
2. Defina o comando de inicialização (Start Command) do seu container ou servidor como:
   ```bash
   gunicorn mdm:server
   ```

### Deploy em Servidores Windows Server (Produção Contínua)
Para execução contínua em servidores internos Windows da empresa:

1. Instale o pacote `waitress`:
   ```bash
   pip install waitress
   ```
2. Execute o serviço informando o módulo e o port desejado:
   ```bash
   waitress-serve --port=8050 mdm:server
   ```
