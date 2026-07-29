#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Dashboard Executivo de Governança de Dados - MDM
- Detecção automática e mapeamento interativo de colunas (6 dimensões)
- Upload dinâmico de novos arquivos CSV/Excel/TXT
- Layout premium claro com visual corporativo (Inter font)
- Filtros avançados por data (DatePickerRange) com seleção dinâmica de coluna
- Gráficos integrados com auto-geração de insights estatísticos em tempo real
- KPIs de Saúde Operacional, Riscos Prioritários e evolução Roadmap no rodapé
- Exposição da instância Flask 'server' para hospedagem web (Gunicorn)
- Reset/Exclusão de dados (RF17) e tratamento manual de importações e nulos
"""

import sys
import base64
import io
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from dash import Dash, dcc, html, Input, Output, State, dash_table
import dash
import webbrowser
from threading import Timer

# Configura terminal para UTF-8 para evitar problemas de caracteres especiais no Windows
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, 'reconfigure'):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


# ============================================================
# Configurações de Palavras-Chave de Detecção Automática
# ============================================================
PALAVRAS_ANALISTA   = ["analista", "criado por", "responsável", "responsavel", "executor", "atendente", "usuario", "user"]
PALAVRAS_STATUS     = ["status", "situação", "situacao", "sla", "resultado", "estado"]
PALAVRAS_CADASTRO   = ["cadastro", "grupo", "categoria", "tema", "empresa", "produto", "grupo tesouraria"]
PALAVRAS_AREA       = ["área", "area", "demandante", "setor", "depto", "departamento", "solicitante", "origem", "conta", "cnpj", "conta concil"]
PALAVRAS_SOLICITACAO = ["tipo de solicitação", "tipo de solicitacao", "tipo", "natureza", "ação", "acao", "status solicitação", "status_solicitacao"]
PALAVRAS_DATA       = ["data", "criado em", "data criacao", "abertura", "emissão", "emissao", "date"]

VALORES_DENTRO      = ["concluído", "concluido", "dentro", "ok", "cumprido", "sim", "dentro do sla", "finalizado", "integrado com sucesso", "sucesso"]
VALORES_ANDAMENTO   = ["pendente", "andamento", "aberto", "aberta", "fila", "aguardando", "processamento", "analise"]


def encontrar_coluna(colunas, palavras_chave):
    """Varre as colunas em busca de palavras-chave, retornando a primeira correspondência."""
    colunas_lower = {col: col.lower() for col in colunas}
    for palavra in palavras_chave:
        for col_original, col_lower in colunas_lower.items():
            if palavra in col_lower:
                return col_original
    return None


def encontrar_arquivo_dados():
    """Tenta encontrar automaticamente o arquivo de dados mais recente."""
    caminhos_busca = [
        Path(r"C:\Users\Robson Melo\Downloads\MDM"),
        Path(r"C:\Users\Robson Melo\Downloads"),
        Path("."),
    ]
    
    padroes = ["*4MDG*.csv", "*4MDG*.xlsx", "*.csv", "*.xlsx", "*.txt"]
    
    for caminho in caminhos_busca:
        if not caminho.exists():
            continue
        for padrao in padroes:
            arquivos = list(caminho.glob(padrao))
            # Filtra arquivos ocultos e temporários do Excel
            arquivos = [f for f in arquivos if f.is_file() and not f.name.startswith("~$")]
            if arquivos:
                # Ordena por data de modificação decrescente
                arquivos.sort(key=lambda x: x.stat().st_mtime, reverse=True)
                return arquivos[0]
    return None


def tratar_dataframe(df):
    """Limpa e padroniza tipos de dados do dataframe para evitar erros no Dash."""
    if df is None:
        return None
    # Remove colunas com nomes vazios ou geradas como 'Unnamed'
    df = df.loc[:, ~df.columns.str.contains('^Unnamed', na=True)]
    return df


def obter_dados_arquivo_inicial():
    """Lê o arquivo inicial localmente e o converte para Data URI (simulando upload)."""
    arquivo = encontrar_arquivo_dados()
    if not arquivo:
        return None
    try:
        with open(arquivo, 'rb') as f:
            dados = f.read()
        ext = arquivo.suffix.lower()
        b64_content = base64.b64encode(dados).decode('utf-8')
        
        # Define mime type correto
        if ext == ".csv":
            mime = "text/csv"
        elif ext == ".txt":
            mime = "text/plain"
        else:
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            
        data_uri = f"data:{mime};base64,{b64_content}"
        return {
            "contents": data_uri,
            "filename": arquivo.name
        }
    except Exception as e:
        print(f"[AVISO] Falha ao codificar arquivo inicial: {e}")
        return None


def hex_to_rgba(hex_str, alpha=0.1):
    """Converte um código hexadecimal para uma string rgba correspondente."""
    hex_str = hex_str.lstrip('#')
    try:
        r, g, b = tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))
        return f"rgba({r}, {g}, {b}, {alpha})"
    except Exception:
        return f"rgba(100, 116, 139, {alpha})"


def format_top_names(index_list):
    """Formata uma lista de strings para exibição de texto amigável (A, B e C)."""
    names = list(index_list)
    if len(names) == 0:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} e {names[1]}"
    return f"{', '.join(names[:-1])} e {names[-1]}"


def categorizar_resultado(status_val, valores_dentro, valores_andamento):
    """Categoriza dinamicamente os valores de status do SLA em Concluídos, Em Andamento e Cancelados."""
    status_lower = str(status_val).lower().strip()
    if any(v in status_lower for v in valores_dentro):
        return "Concluídos"
    elif any(a in status_lower for a in valores_andamento):
        return "Em Andamento"
    return "Cancelados/Outros"


# ============================================================
# Carregamento Inicial do Relatório
# ============================================================
dados_iniciais = obter_dados_arquivo_inicial()
nome_arquivo_inicial = dados_iniciais["filename"] if dados_iniciais else ""


# ============================================================
# Inicialização do Dash
# ============================================================
app = Dash(__name__)
app.title = "Governança de Dados - Painel de Saúde Operacional"

# Expõe o servidor Flask para hospedagem em nuvem (ex: Gunicorn/Render)
server = app.server

app.layout = html.Div([
    # Armazenamento interno de dados e metadados na sessão do usuário
    dcc.Store(id='store-raw', data=dados_iniciais),
    dcc.Store(id='store-df', data=None),
    dcc.Store(id='store-filename', data=nome_arquivo_inicial),
    dcc.Store(id='store-error', data=None),
    
    # Cabeçalho Principal do Dashboard (Azul Marinho)
    html.Div([
        html.Div([
            html.Div([
                html.H1("GOVERNANÇA DE DADOS (MASTER DATA)", style={"color": "#ffffff", "fontSize": "1.75rem", "fontWeight": "800", "margin": "0"}),
                html.P("Painel Executivo de Saúde Operacional", style={"color": "#94a3b8", "fontSize": "0.8rem", "margin": "2px 0 0 0", "fontWeight": "600", "letterSpacing": "0.05em"})
            ], style={"flex": "1"}),
            
            # Período Analisado (Topo Direito)
            html.Div(id='header-period-display', style={"marginRight": "30px", "textAlign": "right"}),
            
            # Área de Ações do Cabeçalho (Limpar + Upload)
            html.Div([
                html.Button("Excluir Dados", id="btn-clear-data", className="btn-clear", n_clicks=0),
                
                dcc.Upload(
                    id='upload-data',
                    children=html.Div([
                        'Arraste ou ',
                        html.A('Selecione Planilha', style={'color': '#1a73e8', 'fontWeight': '600'})
                    ]),
                    style={
                        'width': '200px',
                        'height': '36px',
                        'lineHeight': '36px',
                        'borderWidth': '1px',
                        'borderStyle': 'dashed',
                        'borderRadius': '6px',
                        'textAlign': 'center',
                        'margin': '0'
                    },
                    className="upload-zone",
                    multiple=False
                ),
            ], style={"display": "flex", "alignItems": "center", "gap": "12px"})
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "15px"})
    ], className="executive-header"),
    
    # Contêiner da Página
    html.Div([
        # Alerta de erro de upload/leitura na tela
        html.Div(id='upload-error-alert', style={"display": "none"}, className="alert-card"),
        
        # Alerta se nenhum dado estiver disponível
        html.Div(id='empty-state-alert', style={"display": "none"}, children=[
            html.Div([
                html.H3("Nenhum dado carregado", style={"color": "#0f2d59", "marginBottom": "12px", "fontSize": "1.4rem"}),
                html.P("Não localizamos nenhum arquivo CSV ou Excel compatível em sua pasta de Downloads.", style={"color": "#475569", "fontSize": "1rem", "margin": "0 0 10px 0"}),
                html.P("Por favor, envie seu relatório usando a área de upload no canto superior direito para carregar o painel executivo.", style={"color": "#1a73e8", "fontWeight": "500", "fontSize": "1rem"})
            ], className="exec-card", style={"textAlign": "center", "padding": "50px 30px", "border": "1px dashed #cbd5e1"})
        ]),
        
        # Grid Principal do Dashboard (Oculto se não houver dados)
        html.Div(id='main-dashboard-grid', children=[
            # Barra Lateral de Configurações (Esquerda)
            html.Div([
                # Card de Mapeamento Avançado
                html.Div([
                    html.H3("Mapeamento de Colunas", style={"fontSize": "0.9rem"}),
                    
                    html.Div([
                        html.Label("Coluna do Analista:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-analista', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Coluna do Status:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-status', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Coluna Tipo Cadastro:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-cadastro', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Coluna Área Demandante:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-area', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Coluna Tipo Solicitação:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-solicitacao', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Coluna de Data:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-data', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Valores 'Dentro do SLA':", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='map-valores-dentro', className="dash-dropdown", multi=True),
                    ], style={"marginBottom": "5px"}),
                ], className="config-card"),
                
                # Card do Filtro de Data Dinâmico
                html.Div([
                    html.H3("Filtro por Data", style={"fontSize": "0.9rem"}),
                    html.Label("Filtrar intervalo no período:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block"}),
                    dcc.DatePickerRange(
                        id='filter-data-picker',
                        display_format='DD/MM/YYYY',
                        style={"width": "100%", "marginTop": "6px"}
                    )
                ], className="config-card"),
                
                # Card de Opções Avançadas Colapsável
                html.Div([
                    html.Div("⚙️ Importação Avançada", id="btn-toggle-adv", className="collapsible-trigger", style={"fontSize": "0.82rem", "fontWeight": "600", "textAlign": "center"}),
                    
                    html.Div(id="panel-adv", style={"display": "none", "marginTop": "12px"}, children=[
                        html.Div([
                            html.Label("Delimitador CSV:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                            dcc.Dropdown(
                                id='adv-delim',
                                options=[
                                    {'label': 'Auto Detectar', 'value': 'auto'},
                                    {'label': 'Vírgula ( , )', 'value': ','},
                                    {'label': 'Ponto e Vírgula ( ; )', 'value': ';'},
                                    {'label': 'Tabulação (Tab)', 'value': '\t'}
                                ],
                                value='auto',
                                className="dash-dropdown",
                                clearable=False
                            ),
                        ], style={"marginBottom": "10px"}),
                        
                        html.Div([
                            html.Label("Codificação (Encoding):", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                            dcc.Dropdown(
                                id='adv-enc',
                                options=[
                                    {'label': 'Auto Detectar', 'value': 'auto'},
                                    {'label': 'UTF-8', 'value': 'utf-8'},
                                    {'label': 'ISO-8859-1 (Latin1)', 'value': 'latin-1'},
                                    {'label': 'Windows-1252 (CP1252)', 'value': 'cp1252'}
                                ],
                                value='auto',
                                className="dash-dropdown",
                                clearable=False
                            ),
                        ], style={"marginBottom": "10px"}),
                        
                        html.Div([
                            html.Label("Tratamento de Nulos:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                            dcc.Dropdown(
                                id='adv-nulos',
                                options=[
                                    {'label': 'Descartar Linhas Vazias', 'value': 'drop'},
                                    {'label': 'Manter Vazias', 'value': 'keep'},
                                    {'label': "Substituir por 'NÃO INFORMADO'", 'value': 'fill'}
                                ],
                                value='drop',
                                className="dash-dropdown",
                                clearable=False
                            ),
                        ], style={"marginBottom": "5px"}),
                    ])
                ], className="config-card"),
                
                # Card de Personalização de Cores
                html.Div([
                    html.H3("Cores dos Gráficos (Hex)", style={"fontSize": "0.9rem"}),
                    
                    html.Div([
                        html.Div([
                            html.Label("SLA Ok:", style={"fontSize": "0.72rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                            dcc.Input(type='color', value='#10b981', id='color-dentro', style={'width': '100%', 'height': '28px', 'border': '1px solid #cbd5e1', 'borderRadius': '4px', 'backgroundColor': 'transparent', 'cursor': 'pointer'})
                        ], style={"width": "30%"}),
                        
                        html.Div([
                            html.Label("Fora SLA:", style={"fontSize": "0.72rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                            dcc.Input(type='color', value='#f57c00', id='color-fora', style={'width': '100%', 'height': '28px', 'border': '1px solid #cbd5e1', 'borderRadius': '4px', 'backgroundColor': 'transparent', 'cursor': 'pointer'})
                        ], style={"width": "30%"}),
                        
                        html.Div([
                            html.Label("Destaque:", style={"fontSize": "0.72rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                            dcc.Input(type='color', value='#1a73e8', id='color-destaque', style={'width': '100%', 'height': '28px', 'border': '1px solid #cbd5e1', 'borderRadius': '4px', 'backgroundColor': 'transparent', 'cursor': 'pointer'})
                        ], style={"width": "30%"})
                    ], style={"display": "flex", "justifyContent": "space-between"})
                ], className="config-card"),
                
                # Card de Resumo Técnico das Colunas do Arquivo
                html.Div(id="summary-card", className="config-card", style={"display": "none"}, children=[
                    html.H3("Resumo do Arquivo", style={"fontSize": "0.9rem"}),
                    html.Div([
                        html.P([html.Strong("Arquivo: "), html.Span(id="summary-filename", style={"color": "#1a73e8"})], style={"fontSize": "0.78rem", "margin": "0 0 3px 0"}),
                        html.P([html.Strong("Total Linhas: "), html.Span(id="summary-rows")], style={"fontSize": "0.78rem", "margin": "0 0 3px 0"}),
                        html.P([html.Strong("Total Colunas: "), html.Span(id="summary-cols")], style={"fontSize": "0.78rem", "margin": "0 0 8px 0"}),
                    ]),
                    html.Label("Especificação de Colunas:", style={"fontSize": "0.76rem", "color": "#475569", "display": "block", "marginBottom": "4px", "fontWeight": "600"}),
                    html.Div(id="summary-details", style={"maxHeight": "160px", "overflowY": "auto", "paddingRight": "5px"})
                ]),
                
                # Card de Filtros Gerais (Analista, Status)
                html.Div([
                    html.H3("Filtros Adicionais", style={"fontSize": "0.9rem"}),
                    
                    html.Div([
                        html.Label("Filtro por Analista:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='filter-analista', value='Todos', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div([
                        html.Label("Filtro por Status Original:", style={"fontSize": "0.78rem", "color": "#64748b", "display": "block", "marginBottom": "4px"}),
                        dcc.Dropdown(id='filter-status', value='Todos', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "12px"}),
                    
                    html.Div(id='active-file-indicator', style={"fontSize": "0.72rem", "color": "#64748b", "marginTop": "10px", "paddingTop": "10px", "borderTop": "1px solid #e2e8f0"})
                ], className="config-card")
            ]),
            
            # Conteúdo Central do Dashboard (Direita)
            html.Div([
                
                # --- NÍVEL 1: Linha de KPIs Executivos ---
                html.Div([
                    # KPI 1: Chamados Recebidos
                    html.Div([
                        html.Div("📋", className="kpi-icon-circle", style={"backgroundColor": "#e2e8f0", "color": "#0f2d59"}),
                        html.Div([
                            html.Span("Chamados Recebidos", className="kpi-block-label"),
                            html.Span(id="kpi-total", className="kpi-block-value"),
                            html.Span("Total de solicitações abertas", className="kpi-block-sub")
                        ], className="kpi-meta")
                    ], className="kpi-block"),
                    
                    # KPI 2: Concluídos
                    html.Div([
                        html.Div("✔️", className="kpi-icon-circle", style={"backgroundColor": "#e8f5e9", "color": "#2e7d32"}),
                        html.Div([
                            html.Span("Concluídos", className="kpi-block-label"),
                            html.Span(id="kpi-concluidos", className="kpi-block-value"),
                            html.Span(id="kpi-concluidos-pct", className="kpi-block-sub")
                        ], className="kpi-meta")
                    ], className="kpi-block"),
                    
                    # KPI 3: Em Andamento
                    html.Div([
                        html.Div("🕒", className="kpi-icon-circle", style={"backgroundColor": "#fff3e0", "color": "#f57c00"}),
                        html.Div([
                            html.Span("Em Andamento", className="kpi-block-label"),
                            html.Span(id="kpi-andamento", className="kpi-block-value"),
                            html.Span(id="kpi-andamento-pct", className="kpi-block-sub")
                        ], className="kpi-meta")
                    ], className="kpi-block"),
                    
                    # KPI 4: Fila Correta / SLA
                    html.Div([
                        html.Div("📈", className="kpi-icon-circle", style={"backgroundColor": "#e8f0fe", "color": "#1a73e8"}),
                        html.Div([
                            html.Span("Atendimento no SLA", className="kpi-block-label"),
                            html.Span(id="kpi-sla", className="kpi-block-value"),
                            html.Span(id="kpi-dentro-count", className="kpi-block-sub")
                        ], className="kpi-meta")
                    ], className="kpi-block"),
                    
                    # KPI 5: Colaboradores
                    html.Div([
                        html.Div("👥", className="kpi-icon-circle", style={"backgroundColor": "#f3e5f5", "color": "#6a1b9a"}),
                        html.Div([
                            html.Span("Colaboradores", className="kpi-block-label"),
                            html.Span(id="kpi-analistas", className="kpi-block-value"),
                            html.Span(id="kpi-analistas-sub", className="kpi-block-sub")
                        ], className="kpi-meta")
                    ], className="kpi-block")
                ], className="kpi-container"),
                
                # --- NÍVEL 2: Missão + Distribuição Demandas + Top Áreas ---
                html.Div([
                    # Coluna Esquerda: Sobre a Área (Missão)
                    html.Div([
                        html.Div("🎯 Sobre a Área", className="exec-card-header"),
                        html.Div([
                            html.Strong("Missão", style={"color": "#0f2d59", "fontSize": "0.85rem", "display": "block", "marginBottom": "4px"}),
                            html.P(
                                "Garantir a qualidade, integridade e disponibilidade dos Dados Mestres corporativos, "
                                "assegurando conformidade regulatória, governança e correta integração com o SAP.",
                                style={"fontSize": "0.78rem", "color": "#475569", "margin": "0 0 14px 0", "lineHeight": "1.3"}
                            ),
                            html.Strong("Escopo de Atuação", style={"color": "#0f2d59", "fontSize": "0.85rem", "display": "block", "marginBottom": "8px"}),
                            html.Div([
                                html.P("📁 Cadastro de Clientes", style={"fontSize": "0.76rem", "margin": "0 0 4px 0", "color": "#475569"}),
                                html.P("📁 Cadastro de Fornecedores", style={"fontSize": "0.76rem", "margin": "0 0 4px 0", "color": "#475569"}),
                                html.P("📁 Cadastro de Materiais Produtivos", style={"fontSize": "0.76rem", "margin": "0 0 4px 0", "color": "#475569"}),
                                html.P("📁 Cadastro de Materiais Indiretos", style={"fontSize": "0.76rem", "margin": "0 0 4px 0", "color": "#475569"}),
                                html.P("⚙️ Administração do Portal 4MDG", style={"fontSize": "0.76rem", "margin": "0 0 4px 0", "color": "#475569"}),
                                html.P("🔌 Integrações com o SAP", style={"fontSize": "0.76rem", "margin": "0 0 4px 0", "color": "#475569"}),
                                html.P("🛡️ Qualidade e Segurança de Dados", style={"fontSize": "0.76rem", "margin": "0", "color": "#475569"}),
                            ])
                        ], className="exec-card-content")
                    ], className="exec-card"),
                    
                    # Coluna Centro: Distribuição das Demandas
                    html.Div([
                        html.Div("📈 Distribuição das Demandas por Tipo de Cadastro", className="exec-card-header"),
                        html.Div([
                            dcc.Graph(id="chart-demandas", config={"displayModeBar": False}),
                            html.Div(id="insight-demandas", className="insight-box")
                        ], className="exec-card-content")
                    ], className="exec-card"),
                    
                    # Coluna Direita: Top Áreas Demandantes
                    html.Div([
                        html.Div("🔥 Top 5 Áreas Demandantes", className="exec-card-header"),
                        html.Div([
                            dcc.Graph(id="chart-areas", config={"displayModeBar": False}),
                            html.Div(id="insight-areas", className="insight-box")
                        ], className="exec-card-content")
                    ], className="exec-card")
                ], className="grid-3"),
                
                # --- NÍVEL 3: Saúde Operacional + Tipo Solicitação + Pendências ---
                html.Div([
                    # Coluna Esquerda: Saúde Operacional (Donut)
                    html.Div([
                        html.Div("🏥 Saúde Operacional", className="exec-card-header"),
                        html.Div([
                            dcc.Graph(id="chart-saude", config={"displayModeBar": False}),
                            html.Div(id="insight-saude", className="insight-box")
                        ], className="exec-card-content")
                    ], className="exec-card"),
                    
                    # Coluna Centro: Distribuição por Tipo
                    html.Div([
                        html.Div("🔄 Distribuição das Solicitações por Tipo", className="exec-card-header"),
                        html.Div([
                            dcc.Graph(id="chart-solicitacoes", config={"displayModeBar": False}),
                            html.Div(id="insight-solicitacoes", className="insight-box")
                        ], className="exec-card-content")
                    ], className="exec-card"),
                    
                    # Coluna Direita: Riscos e Pendências Prioritárias
                    html.Div([
                        html.Div("⚠️ Riscos e Pendências Prioritárias", className="exec-card-header"),
                        html.Div([
                            # Risco 1
                            html.Div([
                                html.Div("⚠️", style={"color": "#dc2626", "fontSize": "1.1rem", "fontWeight": "bold", "marginTop": "2px"}),
                                html.Div([
                                    html.Strong("RNC - Versão Não Validada", style={"color": "#b91c1c", "fontSize": "0.8rem", "display": "block"}),
                                    html.Span("Divergência entre a versão validada e a versão em uso. Planejada força tarefa para homologação.", style={"fontSize": "0.72rem", "color": "#475569"})
                                ])
                            ], style={"display": "flex", "gap": "10px", "marginBottom": "12px", "alignItems": "flex-start"}),
                            
                            # Risco 2
                            html.Div([
                                html.Div("⚠️", style={"color": "#f57c00", "fontSize": "1.1rem", "fontWeight": "bold", "marginTop": "2px"}),
                                html.Div([
                                    html.Strong("CNPJ Alfanumérico - Projeto Ecdise", style={"color": "#e65100", "fontSize": "0.8rem", "display": "block"}),
                                    html.Span("Pendência de elaboração de CM para a esteira de CNPJ Alfanumérico, em fase de homologação final.", style={"fontSize": "0.72rem", "color": "#475569"})
                                ])
                            ], style={"display": "flex", "gap": "10px", "marginBottom": "12px", "alignItems": "flex-start"}),
                            
                            # Risco 3
                            html.Div([
                                html.Div("ℹ️", style={"color": "#1a73e8", "fontSize": "1.1rem", "fontWeight": "bold", "marginTop": "2px"}),
                                html.Div([
                                    html.Strong("Evolução de Indicadores", style={"color": "#1a73e8", "fontSize": "0.8rem", "display": "block"}),
                                    html.Span("Meta de evolução do SLA, simplificação de fluxos corporativos e mitigação de cancelamentos.", style={"fontSize": "0.72rem", "color": "#475569"})
                                ])
                            ], style={"display": "flex", "gap": "10px", "alignItems": "flex-start"})
                        ], className="exec-card-content")
                    ], className="exec-card")
                ], className="grid-3"),
                
                # --- NÍVEL 4: Roadmap de Evolução ---
                html.Div([
                    # Curto Prazo
                    html.Div([
                        html.Div([
                            html.Span("📅"),
                            html.Span("Curto Prazo (0 - 30 Dias)")
                        ], className="roadmap-card-header", style={"color": "#2e7d32"}),
                        html.Ul([
                            html.Li("Regularização da RNC (ERU, CM e validação VSC)"),
                            html.Li("CM - Projeto ECDISE (CNPJ Alfanumérico)"),
                            html.Li("Revisão e atualização de POPs e fluxos críticos"),
                            html.Li("Análise de causas dos cancelamentos")
                        ])
                    ], className="roadmap-card", style={"borderLeft": "4px solid #2e7d32"}),
                    
                    # Médio Prazo
                    html.Div([
                        html.Div([
                            html.Span("📊"),
                            html.Span("Médio Prazo (1 - 3 Meses)")
                        ], className="roadmap-card-header", style={"color": "#1565c0"}),
                        html.Ul([
                            html.Li("Implementação de Dashboard Executivo de KPIs e SLA"),
                            html.Li("Catálogo de Serviços da Governança de Dados"),
                            html.Li("Automação de tarefas recorrentes e integrações"),
                            html.Li("Padronização de modelos e validações")
                        ])
                    ], className="roadmap-card", style={"borderLeft": "4px solid #1565c0"}),
                    
                    # Longo Prazo
                    html.Div([
                        html.Div([
                            html.Span("🚀"),
                            html.Span("Longo Prazo (3 - 12 Meses)")
                        ], className="roadmap-card-header", style={"color": "#6a1b9a"}),
                        html.Ul([
                            html.Li("Programa de qualidade e governança de dados (Data Quality)"),
                            html.Li("Estruturação de Data Governance e Data Stewardship"),
                            html.Li("Indicadores preditivos e análises de tendência"),
                            html.Li("Expansão de automações e inteligência operacional")
                        ])
                    ], className="roadmap-card", style={"borderLeft": "4px solid #6a1b9a"}),
                    
                    # Objetivo
                    html.Div([
                        html.Div([
                            html.Span("🎯"),
                            html.Span("Objetivo da Área")
                        ], className="roadmap-card-header", style={"color": "#ffffff"}),
                        html.P(
                            "Elevar a qualidade dos dados mestres, a eficiência operacional e o nível de serviço "
                            "prestado às áreas de negócio, sustentando a tomada de decisão e a conformidade corporativa.",
                            style={"fontSize": "0.76rem", "color": "#cbd5e1", "margin": "0", "lineHeight": "1.3"}
                        )
                    ], className="roadmap-card", style={"backgroundColor": "#0d233a", "color": "#ffffff", "border": "none"})
                ], className="roadmap-container", style={"marginBottom": "24px"}),
                
                # --- NÍVEL 5: Drill-down de Dados (Tabelas Resumo & Detalhe) ---
                html.Div([
                    html.H4("Resumo de Produtividade consolidado", style={"fontSize": "1.05rem", "marginBottom": "12px", "color": "#0f2d59"}),
                    dash_table.DataTable(
                        id="tabela-resumo",
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "backgroundColor": "#ffffff",
                            "color": "#334155",
                            "textAlign": "center",
                            "padding": "10px",
                            "border": "1px solid #e2e8f0",
                            "fontFamily": "Inter",
                            "fontSize": "0.82rem"
                        },
                        style_header={
                            "backgroundColor": "#f8fafc",
                            "color": "#0f2d59",
                            "fontWeight": "600",
                            "border": "1px solid #cbd5e1",
                            "fontFamily": "Inter"
                        },
                        style_data_conditional=[
                            {
                                'if': {'row_index': 'odd'},
                                'backgroundColor': '#f8fafc',
                            }
                        ]
                    )
                ], className="exec-card", style={"padding": "16px"}),
                
                html.Div([
                    html.H4("Visualização dos Chamados (Detalhes)", style={"fontSize": "1.05rem", "marginBottom": "12px", "color": "#0f2d59"}),
                    dash_table.DataTable(
                        id="tabela-detalhe",
                        page_size=10,
                        page_action='native',
                        sort_action='native',
                        filter_action='native',
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "backgroundColor": "#ffffff",
                            "color": "#334155",
                            "textAlign": "left",
                            "padding": "10px",
                            "border": "1px solid #e2e8f0",
                            "fontFamily": "Inter",
                            "fontSize": "0.8rem",
                            "whiteSpace": "normal",
                            "height": "auto",
                            "maxWidth": "250px",
                            "textOverflow": "ellipsis",
                            "overflow": "hidden"
                        },
                        style_header={
                            "backgroundColor": "#f8fafc",
                            "color": "#0f2d59",
                            "fontWeight": "600",
                            "border": "1px solid #cbd5e1",
                            "fontFamily": "Inter"
                        },
                        style_data_conditional=[
                            {
                                'if': {'row_index': 'odd'},
                                'backgroundColor': '#f8fafc',
                            }
                        ]
                    )
                ], className="exec-card", style={"padding": "16px"})
            ])
        ], className="grid-sidebar")
    ], style={"padding": "24px", "maxWidth": "1600px", "margin": "0 auto"})
], style={"minHeight": "100vh"})


# ============================================================
# Callbacks do Dashboard
# ============================================================

@app.callback(
    [Output('store-raw', 'data'),
     Output('upload-data', 'contents'),
     Output('upload-data', 'filename')],
    [Input('upload-data', 'contents'),
     Input('btn-clear-data', 'n_clicks')],
    [State('upload-data', 'filename'),
     State('store-raw', 'data')]
)
def update_raw_store(contents, clear_clicks, filename, current_raw):
    """Controlador que escuta cliques de reset (Limpeza) ou upload do arquivo."""
    ctx = dash.callback_context
    if not ctx.triggered:
        return current_raw, dash.no_update, dash.no_update
        
    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    if triggered_id == 'btn-clear-data':
        if clear_clicks and clear_clicks > 0:
            return None, None, None
            
    elif triggered_id == 'upload-data':
        if contents is not None:
            return {"contents": contents, "filename": filename}, None, None
            
    return current_raw, dash.no_update, dash.no_update


@app.callback(
    [Output('store-df', 'data'),
     Output('store-filename', 'data'),
     Output('store-error', 'data')],
    [Input('store-raw', 'data'),
     Input('adv-delim', 'value'),
     Input('adv-enc', 'value')]
)
def parse_raw_data(raw_data, delim_val, enc_val):
    """Decodifica e processa o arquivo bruto aplicando configurações avançadas."""
    if raw_data is None:
        return None, "", None
        
    contents = raw_data['contents']
    filename = raw_data['filename']
    
    try:
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)
    except Exception as e:
        return None, "", f"Arquivo com formato corrompido: {str(e)}"
        
    d = None if delim_val == 'auto' else delim_val
    encodings = [enc_val] if enc_val != 'auto' else ["utf-8", "latin1", "cp1252"]
    
    df = None
    last_err = ""
    
    try:
        if 'csv' in filename.lower() or 'txt' in filename.lower():
            for enc in encodings:
                try:
                    df = pd.read_csv(
                        io.BytesIO(decoded),
                        sep=d,
                        engine="python",
                        encoding=enc,
                        on_bad_lines="skip"
                    )
                    break
                except Exception as e:
                    last_err = str(e)
                    continue
            if df is None:
                raise Exception(f"Falha de decodificação de colunas. Erro: {last_err}")
        elif 'xls' in filename.lower():
            df = pd.read_excel(io.BytesIO(decoded))
        else:
            return None, "", f"Extensão de arquivo não suportada: {filename}"
            
        df = tratar_dataframe(df)
        if len(df) == 0:
            raise Exception("O arquivo importado está completamente vazio.")
            
        return df.to_dict('records'), filename, None
        
    except Exception as e:
        return None, "", f"Erro ao importar dados: {str(e)}"


@app.callback(
    [Output('upload-error-alert', 'children'),
     Output('upload-error-alert', 'style')],
    [Input('store-error', 'data')]
)
def update_error_alert(error_msg):
    """Exibe mensagem de erro na interface em caso de falha."""
    if error_msg is None or error_msg == "":
        return "", {"display": "none"}
        
    alert_content = [
        html.Span("⚠️", style={"fontSize": "1.3rem", "marginRight": "8px"}),
        html.Div([
            html.Strong("Erro de Validação de Arquivo", style={"fontWeight": "600", "color": "#991b1b", "display": "block", "fontSize": "0.9rem"}),
            html.Span(error_msg, style={"fontSize": "0.82rem"})
        ])
    ]
    return alert_content, {"display": "flex"}


@app.callback(
    [Output('summary-filename', 'children'),
     Output('summary-rows', 'children'),
     Output('summary-cols', 'children'),
     Output('summary-details', 'children'),
     Output('summary-card', 'style')],
    [Input('store-df', 'data')],
    [State('store-filename', 'data')]
)
def update_file_summary(data, filename):
    """Gera o resumo estatístico das colunas do arquivo (RF10)."""
    if data is None or len(data) == 0:
        return "", "", "", [], {"display": "none"}
        
    df = pd.DataFrame(data)
    
    resumo_colunas = []
    for col in df.columns:
        nulls = df[col].isna().sum()
        dtype = str(df[col].dtype)
        if 'object' in dtype:
            dtype = 'Texto'
        elif 'int' in dtype or 'float' in dtype:
            dtype = 'Numérico'
        elif 'bool' in dtype:
            dtype = 'Booleano'
        elif 'datetime' in dtype:
            dtype = 'Data/Hora'
        else:
            dtype = 'Outro'
            
        resumo_colunas.append(
            html.Div([
                html.Span(col, style={"fontWeight": "500", "color": "#0f2d59", "fontSize": "0.76rem", "display": "block", "textOverflow": "ellipsis", "overflow": "hidden", "whiteSpace": "nowrap"}),
                html.Span(f"Tipo: {dtype} | Nulos: {nulls}", style={"fontSize": "0.68rem", "color": "#64748b"})
            ], style={"padding": "5px 0", "borderBottom": "1px solid #e2e8f0"})
        )
        
    return filename, str(len(df)), str(len(df.columns)), resumo_colunas, {"display": "block"}


@app.callback(
    Output("panel-adv", "style"),
    [Input("btn-toggle-adv", "n_clicks")],
    [State("panel-adv", "style")]
)
def toggle_advanced_panel(n_clicks, current_style):
    """Alterna visibilidade das opções avançadas de leitura (RNF02)."""
    if n_clicks is None or n_clicks == 0:
        return {"display": "none"}
    if current_style and current_style.get("display") == "none":
        return {"display": "block"}
    return {"display": "none"}


@app.callback(
    [Output('main-dashboard-grid', 'style'),
     Output('empty-state-alert', 'style')],
    [Input('store-df', 'data')]
)
def toggle_layout(data):
    """Exibe o dashboard ou o aviso dependendo de termos dados carregados."""
    if data is None or len(data) == 0:
        return {"display": "none"}, {"display": "block"}
    return {"display": "grid"}, {"display": "none"}


@app.callback(
    [Output('map-analista', 'options'),
     Output('map-analista', 'value'),
     Output('map-status', 'options'),
     Output('map-status', 'value'),
     Output('map-cadastro', 'options'),
     Output('map-cadastro', 'value'),
     Output('map-area', 'options'),
     Output('map-area', 'value'),
     Output('map-solicitacao', 'options'),
     Output('map-solicitacao', 'value'),
     Output('map-data', 'options'),
     Output('map-data', 'value')],
    [Input('store-df', 'data')]
)
def update_mapping_dropdowns(data):
    """Mapeia automaticamente as 6 dimensões de colunas no carregamento dos dados."""
    if data is None or len(data) == 0:
        return [], None, [], None, [], None, [], None, [], None, [], None
    
    df = pd.DataFrame(data)
    cols = list(df.columns)
    options = [{'label': c, 'value': c} for c in cols]
    
    val_analista = encontrar_coluna(cols, PALAVRAS_ANALISTA)
    val_status = encontrar_coluna(cols, PALAVRAS_STATUS)
    val_cadastro = encontrar_coluna(cols, PALAVRAS_CADASTRO)
    val_area = encontrar_coluna(cols, PALAVRAS_AREA)
    val_solicitacao = encontrar_coluna(cols, PALAVRAS_SOLICITACAO)
    val_data = encontrar_coluna(cols, PALAVRAS_DATA)
    
    # Fallbacks inteligentes se não encontrados
    if val_analista is None and len(cols) > 0:
        val_analista = cols[0]
    if val_status is None and len(cols) > 1:
        val_status = cols[1]
    elif val_status is None and len(cols) > 0:
        val_status = cols[0]
        
    if val_cadastro is None and len(cols) > 2:
        val_cadastro = cols[2]
    elif val_cadastro is None and len(cols) > 0:
        val_cadastro = cols[0]
        
    if val_area is None and len(cols) > 3:
        val_area = cols[3]
    elif val_area is None and len(cols) > 0:
        val_area = cols[0]
        
    if val_solicitacao is None and len(cols) > 4:
        val_solicitacao = cols[4]
    elif val_solicitacao is None and len(cols) > 0:
        val_solicitacao = cols[0]
        
    if val_data is None:
        # Pega a primeira que tiver formato de data ou a primeira do arquivo
        val_data = cols[0]
        
    return (
        options, val_analista, 
        options, val_status, 
        options, val_cadastro, 
        options, val_area, 
        options, val_solicitacao, 
        options, val_data
    )


@app.callback(
    [Output('filter-data-picker', 'min_date_allowed'),
     Output('filter-data-picker', 'max_date_allowed'),
     Output('filter-data-picker', 'start_date'),
     Output('filter-data-picker', 'end_date'),
     Output('filter-data-picker', 'style')],
    [Input('store-df', 'data'),
     Input('map-data', 'value')]
)
def update_date_picker_limits(data, col_data):
    """Calcula dinamicamente os limites de data com base na coluna de data mapeada."""
    if data is None or len(data) == 0 or not col_data:
        return None, None, None, None, {"display": "none"}
        
    df = pd.DataFrame(data)
    if col_data not in df.columns:
        return None, None, None, None, {"display": "none"}
        
    # Converte coluna de data para datetime
    dates = pd.to_datetime(df[col_data], errors='coerce', dayfirst=True).dropna()
    if dates.empty:
        return None, None, None, None, {"display": "none"}
        
    min_d = dates.min().date()
    max_d = dates.max().date()
    
    return min_d, max_d, min_d, max_d, {"width": "100%", "marginTop": "6px"}


@app.callback(
    [Output('filter-analista', 'options'),
     Output('filter-analista', 'value'),
     Output('filter-status', 'options'),
     Output('filter-status', 'value'),
     Output('active-file-indicator', 'children')],
    [Input('store-df', 'data'),
     Input('map-analista', 'value'),
     Input('map-status', 'value')],
    [State('store-filename', 'data'),
     State('filter-analista', 'value'),
     State('filter-status', 'value')]
)
def update_filters(data, col_analista, col_status, filename, current_analista_filter, current_status_filter):
    """Mantém os filtros adicionais sincronizados com o mapeamento selecionado."""
    if data is None or len(data) == 0:
        return [], 'Todos', [], 'Todos', ""
        
    df = pd.DataFrame(data)
    
    analistas_opts = [{'label': 'Todos', 'value': 'Todos'}]
    if col_analista and col_analista in df.columns:
        analistas = sorted(df[col_analista].dropna().astype(str).unique())
        analistas_opts.extend([{'label': a, 'value': a} for a in analistas])
    
    status_opts = [{'label': 'Todos', 'value': 'Todos'}]
    if col_status and col_status in df.columns:
        status_vals = sorted(df[col_status].dropna().astype(str).unique())
        status_opts.extend([{'label': s, 'value': s} for s in status_vals])
        
    val_analista = current_analista_filter if any(o['value'] == current_analista_filter for o in analistas_opts) else 'Todos'
    val_status = current_status_filter if any(o['value'] == current_status_filter for o in status_opts) else 'Todos'
    
    indicador_arquivo = f"Arquivo ativo: {filename}" if filename else "Dados carregados"
    
    return analistas_opts, val_analista, status_opts, val_status, indicador_arquivo


@app.callback(
    Output('header-period-display', 'children'),
    [Input('filter-data-picker', 'start_date'),
     Input('filter-data-picker', 'end_date')]
)
def update_header_period(start_date, end_date):
    """Renderiza no cabeçalho o período analisado selecionado."""
    if start_date and end_date:
        s_dt = pd.to_datetime(start_date).strftime('%d/%m/%Y')
        e_dt = pd.to_datetime(end_date).strftime('%d/%m/%Y')
        return [
            html.Span("Período analisado: ", style={"color": "#94a3b8", "fontSize": "0.72rem", "display": "block", "fontWeight": "600", "letterSpacing": "0.03em"}),
            html.Strong(f"{s_dt} a {e_dt}", style={"fontSize": "0.9rem", "color": "#ffffff"})
        ]
    return html.Span("Sem filtro de data ativo", style={"color": "#94a3b8", "fontSize": "0.78rem"})


@app.callback(
    [Output("kpi-total", "children"),
     Output("kpi-concluidos", "children"),
     Output("kpi-concluidos-pct", "children"),
     Output("kpi-andamento", "children"),
     Output("kpi-andamento-pct", "children"),
     Output("kpi-sla", "children"),
     Output("kpi-dentro-count", "children"),
     Output("kpi-analistas", "children"),
     Output("kpi-analistas-sub", "children"),
     
     Output("chart-demandas", "figure"),
     Output("insight-demandas", "children"),
     
     Output("chart-areas", "figure"),
     Output("insight-areas", "children"),
     
     Output("chart-saude", "figure"),
     Output("insight-saude", "children"),
     
     Output("chart-solicitacoes", "figure"),
     Output("insight-solicitacoes", "children"),
     
     Output("barras-analista", "figure"),
     
     Output("tabela-resumo", "data"),
     Output("tabela-resumo", "columns"),
     Output("tabela-detalhe", "data"),
     Output("tabela-detalhe", "columns")],
    
    [Input("store-df", "data"),
     Input("map-analista", "value"),
     Input("map-status", "value"),
     Input("map-cadastro", "value"),
     Input("map-area", "value"),
     Input("map-solicitacao", "value"),
     Input("map-data", "value"),
     Input("map-valores-dentro", "value"),
     
     Input("filter-data-picker", "start_date"),
     Input("filter-data-picker", "end_date"),
     Input("filter-analista", "value"),
     Input("filter-status", "value"),
     
     Input("color-dentro", "value"),
     Input("color-fora", "value"),
     Input("color-destaque", "value"),
     Input("adv-nulos", "value")]
)
def update_dashboard_content(data, col_analista, col_status, col_cadastro, col_area, col_solicitacao, col_data, valores_dentro_sel, start_date, end_date, filter_analista_val, filter_status_val, color_dentro, color_fora, color_destaque, nulos_val):
    """Calcula todas as métricas executivas, gera gráficos customizados e insights dinâmicos."""
    empty_fig = go.Figure()
    empty_fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"visible": False},
        yaxis={"visible": False},
        annotations=[{"text": "Sem dados", "xref": "paper", "yref": "paper", "showarrow": False, "font": {"size": 14, "color": "#64748b"}}]
    )
    
    # Defaults de cor
    color_dentro = color_dentro or "#10b981"
    color_fora = color_fora or "#f57c00"
    color_destaque = color_destaque or "#1a73e8"
    
    if data is None or len(data) == 0 or not col_analista or not col_status or not col_cadastro or not col_area or not col_solicitacao or not col_data:
        return (
            "0", "0", "0.0% do total", "0", "0.0% do total", "0.0%", "0 chamados no prazo", "0", "0 ativos",
            empty_fig, "", empty_fig, "", empty_fig, "", empty_fig, "", empty_fig, [], [], [], []
        )
        
    df = pd.DataFrame(data)
    
    # 1. Tratamento de nulos
    if nulos_val == 'drop':
        dff = df.dropna(subset=[col_analista, col_status, col_cadastro, col_area, col_solicitacao]).copy()
    elif nulos_val == 'fill':
        dff = df.copy()
        for c in [col_analista, col_status, col_cadastro, col_area, col_solicitacao]:
            dff[c] = dff[c].fillna("NÃO INFORMADO")
    else:
        dff = df.copy()
        for c in [col_analista, col_status, col_cadastro, col_area, col_solicitacao]:
            dff[c] = dff[c].fillna("")
            
    # Remove espaços em branco
    for c in [col_analista, col_status, col_cadastro, col_area, col_solicitacao]:
        dff[c] = dff[c].astype(str).str.strip()
        
    # 2. Filtro de Data
    if start_date and end_date:
        s_dt = pd.to_datetime(start_date)
        e_dt = pd.to_datetime(end_date)
        col_dt = pd.to_datetime(dff[col_data], errors='coerce', dayfirst=True)
        dff = dff[(col_dt >= s_dt) & (col_dt <= e_dt)]
        
    # 3. Filtros interativos adicionais
    if filter_analista_val != "Todos":
        dff = dff[dff[col_analista] == filter_analista_val]
    if filter_status_val != "Todos":
        dff = dff[dff[col_status] == filter_status_val]
        
    total = len(dff)
    
    if total == 0:
        return (
            "0", "0", "0.0% do total", "0", "0.0% do total", "0.0%", "0 chamados no prazo", "0", "0 ativos",
            empty_fig, "Sem dados no período", empty_fig, "Sem dados no período", empty_fig, "Sem dados no período", empty_fig, "Sem dados no período", empty_fig, [], [], [], []
        )
        
    valores_dentro_list = valores_dentro_sel if valores_dentro_sel else []
    
    # SLA Geral calculo
    dff["Resultado_SLA"] = dff[col_status].apply(
        lambda x: "Dentro SLA" if x in valores_dentro_list else "Fora SLA"
    )
    dentro_count = (dff["Resultado_SLA"] == "Dentro SLA").sum()
    sla_geral_pct = round((dentro_count / total) * 100, 1)
    
    # Categorização de Saúde Operacional
    dff["Saude_Status"] = dff[col_status].apply(
        lambda x: categorizar_resultado(x, valores_dentro_list, VALORES_ANDAMENTO)
    )
    
    concluidos = (dff["Saude_Status"] == "Concluídos").sum()
    andamento = (dff["Saude_Status"] == "Em Andamento").sum()
    
    concluidos_pct = round((concluidos / total) * 100, 1)
    andamento_pct = round((andamento / total) * 100, 1)
    
    analistas_count = dff[col_analista].nunique()
    
    # --- GERANDO GRÁFICOS & INSIGHTS ---
    
    # 1. Distribuição das Demandas por Tipo de Cadastro
    cadastro_counts = dff[col_cadastro].value_counts().reset_index()
    cadastro_counts.columns = [col_cadastro, "Quantidade"]
    cadastro_counts = cadastro_counts.head(6)
    cadastro_counts = cadastro_counts.iloc[::-1] # Inverte para barra horizontal
    
    cadastro_counts["Porcentagem"] = (cadastro_counts["Quantidade"] / total * 100).round(1)
    cadastro_counts["Texto_Label"] = cadastro_counts["Quantidade"].astype(str) + " (" + cadastro_counts["Porcentagem"].astype(str) + "%)"
    
    fig_demandas = go.Figure()
    fig_demandas.add_trace(go.Bar(
        y=cadastro_counts[col_cadastro],
        x=cadastro_counts["Quantidade"],
        orientation="h",
        marker_color=color_destaque,
        text=cadastro_counts["Texto_Label"],
        textposition="outside",
        cliponaxis=False
    ))
    fig_demandas.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, showticklabels=False),
        yaxis=dict(tickfont=dict(size=10, color="#475569")),
        margin=dict(t=10, b=10, l=130, r=80),
        height=220
    )
    
    # Insight Demandas
    top_3_dem_pct = (cadastro_counts["Quantidade"].tail(3).sum() / total * 100)
    top_3_names = format_top_names(cadastro_counts[col_cadastro].tail(3).iloc[::-1])
    insight_dem_text = [
        html.Span("ℹ️", className="insight-icon"),
        html.Span([
            html.Strong(top_3_names),
            f" representam aproximadamente ",
            html.Strong(f"{top_3_dem_pct:.1f}%"),
            " de toda a demanda da operação."
        ])
    ]
    
    # 2. Top 5 Áreas Demandantes
    area_counts = dff[col_area].value_counts().reset_index()
    area_counts.columns = [col_area, "Quantidade"]
    area_counts = area_counts.head(5)
    area_counts = area_counts.iloc[::-1]
    
    area_counts["Porcentagem"] = (area_counts["Quantidade"] / total * 100).round(1)
    area_counts["Texto_Label"] = area_counts["Quantidade"].astype(str) + " (" + area_counts["Porcentagem"].astype(str) + "%)"
    
    fig_areas = go.Figure()
    fig_areas.add_trace(go.Bar(
        y=area_counts[col_area],
        x=area_counts["Quantidade"],
        orientation="h",
        marker_color=color_fora,
        text=area_counts["Texto_Label"],
        textposition="outside",
        cliponaxis=False
    ))
    fig_areas.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, showticklabels=False),
        yaxis=dict(tickfont=dict(size=10, color="#475569")),
        margin=dict(t=10, b=10, l=130, r=80),
        height=220
    )
    
    # Insight Top Áreas
    top_5_area_pct = (area_counts["Quantidade"].sum() / total * 100)
    insight_areas_text = [
        html.Span("👥", className="insight-icon"),
        html.Span([
            "As cinco maiores áreas concentram aproximadamente ",
            html.Strong(f"{top_5_area_pct:.1f}%"),
            " das solicitações da operação."
        ])
    ]
    
    # 3. Saúde Operacional (Donut Chart)
    saude_counts = dff["Saude_Status"].value_counts().reset_index()
    saude_counts.columns = ["Status", "Quantidade"]
    
    fig_saude = px.pie(
        saude_counts,
        names="Status",
        values="Quantidade",
        color="Status",
        color_discrete_map={
            "Concluídos": color_dentro,
            "Em Andamento": "#f57c00",
            "Cancelados/Outros": "#94a3b8"
        },
        hole=0.62
    )
    fig_saude.update_traces(
        textposition="inside",
        textinfo="percent",
        marker=dict(line=dict(color='#ffffff', width=1.5))
    )
    fig_saude.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155", family="Inter"),
        showlegend=True,
        legend=dict(
            orientation="v",
            yanchor="middle",
            y=0.5,
            xanchor="left",
            x=1.05,
            font=dict(size=9, color="#475569")
        ),
        margin=dict(t=10, b=10, l=10, r=100),
        height=220
    )
    
    # Insight Saúde
    if concluidos_pct >= 90:
        texto_saude = "Alto índice de conclusão e baixa quantidade de chamados em andamento."
        saude_status_color = "#2e7d32"
    elif concluidos_pct >= 70:
        texto_saude = "Desempenho moderado. Fluxo de conclusões estável na operação."
        saude_status_color = "#1565c0"
    else:
        texto_saude = "Alerta: Alto índice de pendências ou cancelamentos no período."
        saude_status_color = "#c62828"
        
    insight_saude_text = [
        html.Span("📈", className="insight-icon"),
        html.Span(texto_saude, style={"color": saude_status_color})
    ]
    
    # 4. Distribuição por Tipo de Solicitação
    sol_counts = dff[col_solicitacao].value_counts().reset_index()
    sol_counts.columns = [col_solicitacao, "Quantidade"]
    sol_counts = sol_counts.head(5)
    sol_counts = sol_counts.iloc[::-1]
    
    sol_counts["Porcentagem"] = (sol_counts["Quantidade"] / total * 100).round(1)
    sol_counts["Texto_Label"] = sol_counts["Quantidade"].astype(str) + " (" + sol_counts["Porcentagem"].astype(str) + "%)"
    
    fig_solicitacoes = go.Figure()
    fig_solicitacoes.add_trace(go.Bar(
        y=sol_counts[col_solicitacao],
        x=sol_counts["Quantidade"],
        orientation="h",
        marker_color="#8e24aa",
        text=sol_counts["Texto_Label"],
        textposition="outside",
        cliponaxis=False
    ))
    fig_solicitacoes.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, showticklabels=False),
        yaxis=dict(tickfont=dict(size=10, color="#475569")),
        margin=dict(t=10, b=10, l=130, r=80),
        height=220
    )
    
    # Insight Solicitações
    most_frequent_sol = sol_counts[col_solicitacao].iloc[-1]
    most_frequent_sol_pct = sol_counts["Porcentagem"].iloc[-1]
    insight_sol_text = [
        html.Span("🔄", className="insight-icon"),
        html.Span([
            html.Strong(f"{most_frequent_sol_pct:.1f}%"),
            " das solicitações são de ",
            html.Strong(most_frequent_sol),
            ", indicando o foco principal da equipe."
        ])
    ]
    
    # --- GRÁFICO EXTRA: Produtividade por Analista (Horizontal empilhado) ---
    resumo_analista = (
        dff.groupby([col_analista, "Resultado_SLA"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    if "Dentro SLA" not in resumo_analista.columns:
        resumo_analista["Dentro SLA"] = 0
    if "Fora SLA" not in resumo_analista.columns:
        resumo_analista["Fora SLA"] = 0
        
    resumo_analista["Total"] = resumo_analista["Dentro SLA"] + resumo_analista["Fora SLA"]
    resumo_analista = resumo_analista.sort_values("Total", ascending=True)
    
    fig_barras_analistas = go.Figure()
    fig_barras_analistas.add_trace(go.Bar(
        y=resumo_analista[col_analista],
        x=resumo_analista["Dentro SLA"],
        name="Dentro SLA",
        orientation="h",
        marker=dict(
            color=hex_to_rgba(color_dentro, 0.75),
            line=dict(color=color_dentro, width=1)
        ),
        text=resumo_analista["Dentro SLA"],
        textposition="inside",
        insidetextanchor="middle"
    ))
    fig_barras_analistas.add_trace(go.Bar(
        y=resumo_analista[col_analista],
        x=resumo_analista["Fora SLA"],
        name="Fora SLA",
        orientation="h",
        marker=dict(
            color=hex_to_rgba(color_fora, 0.75),
            line=dict(color=color_fora, width=1)
        ),
        text=resumo_analista["Fora SLA"],
        textposition="inside",
        insidetextanchor="middle"
    ))
    
    fig_barras_analistas.update_layout(
        barmode="stack",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155", family="Inter"),
        xaxis=dict(
            gridcolor="#e2e8f0",
            tickfont=dict(color="#64748b"),
            title="Quantidade de Solicitações"
        ),
        yaxis=dict(
            gridcolor="#e2e8f0",
            tickfont=dict(color="#475569")
        ),
        height=200 + len(resumo_analista) * 26,
        margin=dict(t=10, b=40, l=130, r=20),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=10, color="#475569")
        )
    )
    
    # --- TABELAS ---
    
    # Tabela Resumo
    if not resumo_analista.empty:
        resumo_table = resumo_analista.copy()
        resumo_table["% Dentro (SLA)"] = (resumo_table["Dentro SLA"] / resumo_table["Total"] * 100).round(1).astype(str) + "%"
        resumo_table = resumo_table.sort_values("Total", ascending=False)
        dados_resumo = resumo_table.to_dict("records")
        colunas_resumo = [
            {"name": "Analista", "id": col_analista},
            {"name": "Dentro SLA", "id": "Dentro SLA"},
            {"name": "Fora SLA", "id": "Fora SLA"},
            {"name": "Total", "id": "Total"},
            {"name": "% Cumprimento (SLA)", "id": "% Dentro (SLA)"}
        ]
    else:
        dados_resumo = []
        colunas_resumo = []
        
    # Tabela Detalhe
    dados_detalhe = dff.to_dict("records")
    cols_detalhe = [c for c in dff.columns if c not in ["Resultado_SLA", "Saude_Status"]][:10]
    colunas_detalhe = [{"name": c, "id": c} for c in cols_detalhe]
    
    return (
        f"{total:,}".replace(",", "."),
        f"{concluidos:,}".replace(",", "."),
        f"{concluidos_pct}% do total",
        f"{andamento:,}".replace(",", "."),
        f"{andamento_pct}% do total",
        f"{sla_geral_pct}%",
        f"{dentro_count:,} atendidos no SLA".replace(",", "."),
        f"{analistas_count}",
        f"{analistas_count} analista(s) ativo(s)",
        
        fig_demandas,
        insight_dem_text,
        
        fig_areas,
        insight_areas_text,
        
        fig_saude,
        insight_saude_text,
        
        fig_solicitacoes,
        insight_sol_text,
        
        fig_barras_analistas,
        
        dados_resumo,
        colunas_resumo,
        dados_detalhe,
        colunas_detalhe
    )


# ============================================================
# Inicialização e Execução do Servidor
# ============================================================

def abrir_navegador():
    webbrowser.open_new("http://127.0.0.1:8050")


if __name__ == "__main__":
    # Inicia temporizador para abrir o navegador após a subida do servidor
    Timer(1.5, abrir_navegador).start()
    
    print("\n========================================================")
    print("Iniciando MDM SLA & Productivity Dashboard...")
    print("Acesse no navegador: http://127.0.0.1:8050")
    print("Pressione CTRL+C no terminal para encerrar.")
    print("========================================================\n")
    
    app.run(debug=False, port=8050)