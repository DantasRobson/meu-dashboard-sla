# MDM - SLA & Productivity Dashboard

Este projeto é um painel web interativo e inteligente construído em Python com **Dash** e **Plotly** para análise rápida e visualização de dados de SLA (Service Level Agreement) e produtividade de analistas. 

O sistema foi desenhado para ser auto-adaptável: ele lê relatórios locais automaticamente ou aceita novos uploads diretamente pela interface web, mapeia colunas usando inteligência de palavras-chave e permite filtros em tempo real de forma totalmente integrada. Ele também conta com um recurso de personalização onde o usuário pode escolher as cores hexadecimais de destaque de cada gráfico e indicador diretamente no painel.

---

## 💻 Requisitos do Sistema

### Requisitos Mínimos de Hardware
* **Processador:** CPU Dual-Core de 2.0 GHz ou superior.
* **Memória RAM:** 4 GB de RAM (8 GB recomendados para planilhas acima de 100 mil linhas).
* **Armazenamento:** 100 MB de espaço em disco para as dependências e arquivos de cache.

### Requisitos de Software
* **Sistema Operacional:** Windows 10/11, macOS ou Linux.
* **Interpretador de Código:** Python versão **3.9 ou superior** (Testado no Python 3.14).
* **Navegador Web:** Google Chrome, Mozilla Firefox, Microsoft Edge ou Safari atualizados (com suporte a JavaScript e CSS moderno).

---

## 🛠️ Instalação Local

Siga os passos abaixo no terminal do seu sistema operacional dentro do diretório do projeto:

1. **Criar o ambiente virtual (opcional, mas altamente recomendado):**
   ```bash
   python -m venv .venv
   ```

2. **Ativar o ambiente virtual:**
   * **No Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
   * **No Windows (Prompt de Comando):**
     ```cmd
     .venv\Scripts\activate.bat
     ```
   * **No macOS/Linux:**
     ```bash
     source .venv/bin/activate
     ```

3. **Instalar todas as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

---

## 🚀 Como Executar

### Execução Local (Modo de Desenvolvimento)
Com o ambiente virtual ativado, basta executar:
```bash
python mdm.py
```
O servidor web local inicializará e abrirá automaticamente o seu navegador no endereço:
👉 **[http://127.0.0.1:8050](http://127.0.0.1:8050)**

Se o navegador não abrir automaticamente, basta digitar o link acima na barra de endereços do seu navegador.

---

## ☁️ Hospedagem Web (Deploy em Produção)

O dashboard é 100% pronto para a nuvem. O script expõe o servidor interno do Flask através da variável global `server`. Isso permite que servidores WSGI de produção (como o **Gunicorn**) gerenciem a aplicação de forma segura e escalável na web.

### Comando para Deploy em Produção (Linux/Nuvem - ex: Render, Heroku)
Em plataformas PaaS, configure o seu comando de inicialização (Start Command) como:
```bash
gunicorn mdm:server
```
Certifique-se de definir as dependências através do `requirements.txt` na raiz do repositório.

### Comando para Servidor de Produção em Windows
Caso precise rodar em um servidor de produção Windows de forma contínua:
```bash
waitress-serve --port=8050 mdm:server
```

---

## ⚙️ Principais Funcionalidades

1. **Detecção Automática de Arquivos:** Ao iniciar, o script examina sua pasta de `Downloads/MDM`, de `Downloads` geral e a raiz do projeto em busca do arquivo de dados `.csv` ou `.xlsx` mais recente.
2. **Upload Dinâmico de Relatórios:** Você pode arrastar qualquer novo relatório CSV/Excel para dentro da área tracejada no topo superior direito para atualizar instantaneamente todos os gráficos na tela, independente da quantidade de registros.
3. **Mapeamento de Colunas Flexível:** Caso o robô erre na detecção das colunas principais, você pode alterá-las nos dropdowns laterais de **Mapeamento de Colunas**:
   * **Coluna do Analista:** Define qual coluna contém os nomes dos operadores.
   * **Coluna do Status/SLA:** Define qual coluna contém as situações de SLA.
   * **Valores 'Dentro do SLA':** Permite selecionar múltiplos status que são classificados como cumpridos (ex: "Concluído", "Integrado com sucesso").
4. **Paleta de Cores Dinâmica (Hexadecimal):** Na barra lateral, você pode abrir os seletores de cor e definir cores personalizadas em formato hexadecimal (`#RRGGBB`) para:
   * **Dentro do SLA:** Controla a cor do SLA cumprido nos gráficos.
   * **Fora do SLA:** Controla a cor do SLA estourado nos gráficos.
   * **Destaque:** Controla a cor do ponteiro e preenchimento principal do Gauge.
5. **Análises & Exportação:** Gráfico Gauge de desempenho geral, Rosca (Donut) de distribuição de SLA, gráfico de produtividade por analista e duas tabelas completas: uma consolidada (Resumo) e uma detalhada com filtros e ordenação nativa por coluna.
