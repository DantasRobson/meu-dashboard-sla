# Governança de Dados - Painel Executivo de Saúde Operacional

Este projeto é um dashboard web de alta performance construído em Python com **Dash** e **Plotly** para monitoramento de SLA, análise de volumetria de demandas e controle de produtividade de analistas. 

O painel foi projetado seguindo as melhores práticas visuais e analíticas de governança corporativa de dados (Master Data), contando com um visual claro premium, insights estatísticos automatizados e filtros dinâmicos de período de chamados.

---

## 🚀 Como Executar Localmente

### 1. Preparação do Ambiente
Siga os comandos abaixo no seu terminal dentro da pasta do projeto:

* **Criar o ambiente virtual (opcional):**
  ```bash
  python -m venv .venv
  ```
* **Ativar o ambiente virtual:**
  * **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
  * **Windows (CMD):** `.venv\Scripts\activate.bat`
  * **macOS/Linux:** `source .venv/bin/activate`

* **Instalar as dependências:**
  ```bash
  pip install -r requirements.txt
  ```

### 2. Inicialização
Com o ambiente ativado, execute o script principal:
```bash
python mdm.py
```
O painel inicializará e abrirá automaticamente no navegador em:
👉 **[http://127.0.0.1:8050](http://127.0.0.1:8050)**

---

## ⚙️ Principais Funcionalidades

1. **Upload Dinâmico de Relatórios:** Suporta o envio dinâmico de planilhas CSV, Excel (`.xlsx`, `.xls`) ou arquivos de texto `.txt`.
2. **Mapeamento de 6 Dimensões:** Permite associar colunas de qualquer relatório carregado com as métricas essenciais do painel (*Analista*, *Status*, *Tipo de Cadastro*, *Área Demandante*, *Tipo de Solicitação* e *Data do Chamado*).
3. **Filtro Avançado de Datas:** Selecione a coluna cronológica de sua preferência e restrinja as análises a períodos específicos via calendário dinâmico.
4. **Insights Automáticos:** A aplicação avalia os dados e redige observações técnicas sob cada gráfico (ex: percentual concentrado nos top 5 demandantes).
5. **Painel de Riscos e Roadmap:** Acompanhamento de pendências críticas e marcos de evolução no rodapé.
6. **Exclusão de Dados (Reset):** Opção rápida de apagar a sessão atual do navegador para limpeza em conformidade com segurança de dados.

---

## 📖 Documentação Completa do Projeto

Para informações detalhadas sobre a arquitetura técnica, fluxo de dados reativo, diagramas de funcionamento, guia detalhado de deploy na nuvem e servidores de produção (Gunicorn / Waitress), consulte o manual completo em:

👉 **[DOCUMENTATION.md (Manual Técnico)](file:///c:/Users/Robson%20Melo/Downloads/MEUS_PROJETOS/meusprojetospessoais/mdm/DOCUMENTATION.md)**
