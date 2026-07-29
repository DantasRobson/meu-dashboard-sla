#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Dashboard interativo de SLA e Produtividade - MDM
- Detecção automática e mapeamento interativo de colunas
- Upload dinâmico de novos arquivos CSV/Excel
- Layout premium escuro com glassmorphism (Inter font)
- Exposição da instância Flask 'server' para hospedagem web (Gunicorn)
- Personalização de cores em tempo real via seletores hexadecimais na interface
- KPIs dinâmicos, Gauge, Donut e Gráficos de barra empilhada
"""

import sys
import base64
import io
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from dash import Dash, dcc, html, Input, Output, State, dash_table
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
PALAVRAS_ANALISTA = ["analista", "criado por", "responsável", "responsavel", "executor", "atendente", "usuario", "user"]
PALAVRAS_STATUS   = ["status", "situação", "situacao", "sla", "resultado", "estado", "solicitação", "solicitacao"]
VALORES_DENTRO    = ["concluído", "concluido", "dentro", "ok", "cumprido", "sim", "dentro do sla", "finalizado", "integrado com sucesso", "sucesso"]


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
    
    padroes = ["*4MDG*.csv", "*4MDG*.xlsx", "*.csv", "*.xlsx"]
    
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
    
    # Trata colunas do tipo datetime convertendo para string
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].dt.strftime('%d/%m/%Y %H:%M')
    return df


def ler_arquivo(caminho):
    """Lê um arquivo local (CSV ou Excel) tratando codificações."""
    caminho = Path(caminho)
    extensao = caminho.suffix.lower()
    print(f"Lendo arquivo local: {caminho.name}")

    if extensao in [".xlsx", ".xls"]:
        df = pd.read_excel(caminho)
    else:
        for enc in ["utf-8", "latin1", "cp1252"]:
            try:
                df = pd.read_csv(
                    caminho,
                    sep=None,
                    engine="python",
                    encoding=enc,
                    on_bad_lines="skip"
                )
                return tratar_dataframe(df)
            except Exception:
                continue
        raise Exception(f"Não foi possível ler o arquivo CSV {caminho.name}. Verifique a codificação.")
    
    return tratar_dataframe(df)


def parse_contents(contents, filename):
    """Processa o upload dinâmico de arquivos via interface Dash."""
    content_type, content_string = contents.split(',')
    decoded = base64.b64decode(content_string)
    try:
        if 'csv' in filename.lower():
            for enc in ["utf-8", "latin1", "cp1252"]:
                try:
                    df = pd.read_csv(
                        io.BytesIO(decoded),
                        sep=None,
                        engine="python",
                        encoding=enc,
                        on_bad_lines="skip"
                    )
                    return tratar_dataframe(df)
                except Exception:
                    continue
            raise Exception("Erro ao decodificar arquivo CSV.")
        elif 'xls' in filename.lower():
            df = pd.read_excel(io.BytesIO(decoded))
            return tratar_dataframe(df)
    except Exception as e:
        print(f"Erro no processamento do upload: {e}")
        return None
    return None


def hex_to_rgba(hex_str, alpha=0.1):
    """Converte um código hexadecimal para uma string rgba correspondente."""
    hex_str = hex_str.lstrip('#')
    try:
        r, g, b = tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))
        return f"rgba({r}, {g}, {b}, {alpha})"
    except Exception:
        return f"rgba(100, 116, 139, {alpha})"


# ============================================================
# Carregamento Inicial do Relatório
# ============================================================
arquivo_inicial = encontrar_arquivo_dados()
df_inicial = None
nome_arquivo_inicial = ""

if arquivo_inicial:
    try:
        df_inicial = ler_arquivo(arquivo_inicial)
        nome_arquivo_inicial = arquivo_inicial.name
        print(f"[CARGA INICIAL OK] Carregado {len(df_inicial)} linhas de {nome_arquivo_inicial}")
    except Exception as e:
        print(f"[AVISO] Falha ao ler arquivo inicial encontrado: {e}")


# ============================================================
# Inicialização do Dash
# ============================================================
app = Dash(__name__)
app.title = "MDM SLA & Productivity Dashboard"

# Expõe o servidor Flask para hospedagem em nuvem (ex: Gunicorn/Render)
server = app.server

app.layout = html.Div([
    # Armazenamento interno de dados e metadados
    dcc.Store(id='store-df', data=df_inicial.to_dict('records') if df_inicial is not None else None),
    dcc.Store(id='store-filename', data=nome_arquivo_inicial),
    
    # Contêiner Principal
    html.Div([
        # Cabeçalho do Dashboard
        html.Div([
            html.Div([
                html.H1("MDM SLA & Productivity", className="gradient-text", style={"margin": "0", "fontSize": "2.2rem"}),
                html.P("Painel inteligente de acompanhamento de SLA e desempenho dos analistas", style={"color": "#94a3b8", "margin": "4px 0 0 0", "fontSize": "0.95rem"})
            ], style={"flex": "1"}),
            
            # Área de Upload de arquivo
            html.Div([
                dcc.Upload(
                    id='upload-data',
                    children=html.Div([
                        'Arraste ou ',
                        html.A('Selecione uma planilha (CSV/Excel)', style={'color': '#38bdf8', 'fontWeight': '600'})
                    ]),
                    style={
                        'width': '100%',
                        'height': '55px',
                        'lineHeight': '55px',
                        'borderWidth': '1px',
                        'borderStyle': 'dashed',
                        'borderRadius': '10px',
                        'textAlign': 'center',
                        'margin': '0'
                    },
                    className="upload-zone",
                    multiple=False
                ),
            ], style={"width": "360px"})
        ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "marginBottom": "24px", "flexWrap": "wrap", "gap": "20px"}, className="glass-card"),
        
        # Alerta se nenhum dado estiver disponível
        html.Div(id='empty-state-alert', style={"display": "none"}, children=[
            html.Div([
                html.H3("Nenhum dado carregado", style={"color": "#f8fafc", "marginBottom": "12px", "fontSize": "1.4rem"}),
                html.P("Não localizamos nenhum arquivo CSV ou Excel compatível em sua pasta de Downloads.", style={"color": "#cbd5e1", "fontSize": "1rem", "margin": "0 0 10px 0"}),
                html.P("Por favor, arraste ou selecione seu relatório de SLA na área de upload acima.", style={"color": "#38bdf8", "fontWeight": "500", "fontSize": "1rem"})
            ], className="glass-card", style={"textAlign": "center", "padding": "50px 30px"})
        ]),
        
        # Grid Principal do Dashboard (Oculto se não houver dados)
        html.Div(id='main-dashboard-grid', children=[
            # Barra Lateral (Mapeamento, Cores & Filtros)
            html.Div([
                # Card de Mapeamento
                html.Div([
                    html.H3("Mapeamento de Colunas", style={"fontSize": "1.05rem", "borderBottom": "1px solid rgba(255,255,255,0.08)", "paddingBottom": "8px", "marginBottom": "15px"}),
                    
                    html.Div([
                        html.Label("Coluna do Analista:", style={"fontSize": "0.8rem", "color": "#94a3b8", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id='map-analista', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "16px"}),
                    
                    html.Div([
                        html.Label("Coluna do Status/SLA:", style={"fontSize": "0.8rem", "color": "#94a3b8", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id='map-status', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "16px"}),
                    
                    html.Div([
                        html.Label("Valores 'Dentro do SLA':", style={"fontSize": "0.8rem", "color": "#94a3b8", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id='map-valores-dentro', className="dash-dropdown", multi=True),
                    ], style={"marginBottom": "10px"}),
                    
                    html.P("Mapeamento automático realizado. Modifique acima caso esteja incorreto.", style={"fontSize": "0.72rem", "color": "#64748b", "margin": "10px 0 0 0", "fontStyle": "italic"})
                ], className="glass-card"),
                
                # Card de Personalização de Cores
                html.Div([
                    html.H3("Cores Customizadas (Hex)", style={"fontSize": "1.05rem", "borderBottom": "1px solid rgba(255,255,255,0.08)", "paddingBottom": "8px", "marginBottom": "15px"}),
                    
                    html.Div([
                        html.Div([
                            html.Label("Dentro SLA:", style={"fontSize": "0.75rem", "color": "#94a3b8", "display": "block", "marginBottom": "4px"}),
                            dcc.Input(type='color', value='#10b981', id='color-dentro', style={'width': '100%', 'height': '34px', 'border': '1px solid rgba(255,255,255,0.1)', 'borderRadius': '6px', 'backgroundColor': 'transparent', 'cursor': 'pointer'})
                        ], style={"width": "30%"}),
                        
                        html.Div([
                            html.Label("Fora SLA:", style={"fontSize": "0.75rem", "color": "#94a3b8", "display": "block", "marginBottom": "4px"}),
                            dcc.Input(type='color', value='#ef4444', id='color-fora', style={'width': '100%', 'height': '34px', 'border': '1px solid rgba(255,255,255,0.1)', 'borderRadius': '6px', 'backgroundColor': 'transparent', 'cursor': 'pointer'})
                        ], style={"width": "30%"}),
                        
                        html.Div([
                            html.Label("Destaque/Gauge:", style={"fontSize": "0.75rem", "color": "#94a3b8", "display": "block", "marginBottom": "4px"}),
                            dcc.Input(type='color', value='#38bdf8', id='color-destaque', style={'width': '100%', 'height': '34px', 'border': '1px solid rgba(255,255,255,0.1)', 'borderRadius': '6px', 'backgroundColor': 'transparent', 'cursor': 'pointer'})
                        ], style={"width": "30%"})
                    ], style={"display": "flex", "justifyContent": "space-between"})
                ], className="glass-card"),
                
                # Card de Filtros Interativos
                html.Div([
                    html.H3("Filtros Gerais", style={"fontSize": "1.05rem", "borderBottom": "1px solid rgba(255,255,255,0.08)", "paddingBottom": "8px", "marginBottom": "15px"}),
                    
                    html.Div([
                        html.Label("Filtro por Analista:", style={"fontSize": "0.8rem", "color": "#94a3b8", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id='filter-analista', value='Todos', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "16px"}),
                    
                    html.Div([
                        html.Label("Filtro por Status Original:", style={"fontSize": "0.8rem", "color": "#94a3b8", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id='filter-status', value='Todos', className="dash-dropdown", clearable=False),
                    ], style={"marginBottom": "15px"}),
                    
                    html.Div(id='active-file-indicator', style={"fontSize": "0.75rem", "color": "#94a3b8", "marginTop": "12px", "paddingTop": "12px", "borderTop": "1px solid rgba(255,255,255,0.05)"})
                ], className="glass-card")
            ]),
            
            # Conteúdo do Dashboard (Métricas e Gráficos)
            html.Div([
                # KPIs Cards
                html.Div([
                    html.Div([
                        html.Span("Total Chamados", className="kpi-label"),
                        html.Span(id="kpi-total", className="kpi-value")
                    ], className="kpi-card"),
                    
                    html.Div(id="kpi-card-sla", children=[
                        html.Span("SLA Cumprido", className="kpi-label"),
                        html.Span(id="kpi-sla", className="kpi-value")
                    ], className="kpi-card"),
                    
                    html.Div([
                        html.Span("Dentro do SLA", className="kpi-label"),
                        html.Span(id="kpi-dentro", className="kpi-value", style={"color": "#10b981"})
                    ], className="kpi-card"),
                    
                    html.Div([
                        html.Span("Fora do SLA", className="kpi-label"),
                        html.Span(id="kpi-fora", className="kpi-value", style={"color": "#ef4444"})
                    ], className="kpi-card"),
                ], className="grid-4", style={"marginBottom": "24px"}),
                
                # Linha de Gráficos 1 (Gauge + Donut)
                html.Div([
                    html.Div([
                        html.H4("SLA Geral (%)", style={"fontSize": "1rem", "marginBottom": "8px", "textAlign": "center", "color": "#cbd5e1"}),
                        dcc.Graph(id="gauge-sla", config={"displayModeBar": False})
                    ], className="glass-card"),
                    
                    html.Div([
                        html.H4("Distribuição do SLA", style={"fontSize": "1rem", "marginBottom": "8px", "textAlign": "center", "color": "#cbd5e1"}),
                        dcc.Graph(id="donut-sla", config={"displayModeBar": False})
                    ], className="glass-card")
                ], className="grid-2"),
                
                # Linha de Gráficos 2 (Barras por Analista)
                html.Div([
                    html.H4("Produtividade e SLA por Analista", style={"fontSize": "1.05rem", "marginBottom": "12px", "color": "#cbd5e1"}),
                    dcc.Graph(id="barras-analista", config={"displayModeBar": False})
                ], className="glass-card"),
                
                # Tabela de Resumo por Analista
                html.Div([
                    html.H4("Resumo de Produtividade", style={"fontSize": "1.05rem", "marginBottom": "12px", "color": "#cbd5e1"}),
                    dash_table.DataTable(
                        id="tabela-resumo",
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "backgroundColor": "rgba(30, 41, 59, 0.25)",
                            "color": "#cbd5e1",
                            "textAlign": "center",
                            "padding": "10px",
                            "border": "1px solid rgba(255, 255, 255, 0.05)",
                            "fontFamily": "Inter",
                            "fontSize": "0.85rem"
                        },
                        style_header={
                            "backgroundColor": "rgba(15, 23, 42, 0.7)",
                            "color": "#f8fafc",
                            "fontWeight": "600",
                            "border": "1px solid rgba(255, 255, 255, 0.08)",
                            "fontFamily": "Inter"
                        },
                        style_data_conditional=[
                            {
                                'if': {'row_index': 'odd'},
                                'backgroundColor': 'rgba(30, 41, 59, 0.12)',
                            }
                        ]
                    )
                ], className="glass-card"),
                
                # Tabela de Detalhes dos Dados
                html.Div([
                    html.H4("Visualização dos Chamados (Detalhes)", style={"fontSize": "1.05rem", "marginBottom": "12px", "color": "#cbd5e1"}),
                    dash_table.DataTable(
                        id="tabela-detalhe",
                        page_size=10,
                        page_action='native',
                        sort_action='native',
                        filter_action='native',
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "backgroundColor": "rgba(30, 41, 59, 0.25)",
                            "color": "#cbd5e1",
                            "textAlign": "left",
                            "padding": "10px",
                            "border": "1px solid rgba(255, 255, 255, 0.05)",
                            "fontFamily": "Inter",
                            "fontSize": "0.82rem",
                            "whiteSpace": "normal",
                            "height": "auto",
                            "maxWidth": "250px",
                            "textOverflow": "ellipsis",
                            "overflow": "hidden"
                        },
                        style_header={
                            "backgroundColor": "rgba(15, 23, 42, 0.7)",
                            "color": "#f8fafc",
                            "fontWeight": "600",
                            "border": "1px solid rgba(255, 255, 255, 0.08)",
                            "fontFamily": "Inter"
                        },
                        style_data_conditional=[
                            {
                                'if': {'row_index': 'odd'},
                                'backgroundColor': 'rgba(30, 41, 59, 0.12)',
                            }
                        ]
                    )
                ], className="glass-card")
            ])
        ], className="grid-sidebar")
    ], style={"padding": "24px", "maxWidth": "1500px", "margin": "0 auto"})
], style={"minHeight": "100vh"})


# ============================================================
# Callbacks do Dashboard
# ============================================================

@app.callback(
    [Output('store-df', 'data'),
     Output('store-filename', 'data')],
    [Input('upload-data', 'contents')],
    [State('upload-data', 'filename'),
     State('store-df', 'data'),
     State('store-filename', 'data')]
)
def handle_upload(contents, filename, current_data, current_filename):
    """Executado quando o usuário realiza upload de uma planilha."""
    if contents is None:
        return current_data, current_filename
    
    df = parse_contents(contents, filename)
    if df is not None:
        return df.to_dict('records'), filename
    return current_data, current_filename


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
     Output('map-status', 'value')],
    [Input('store-df', 'data')]
)
def update_mapping_dropdowns(data):
    """Mapeia automaticamente as colunas principais no carregamento dos dados."""
    if data is None or len(data) == 0:
        return [], None, [], None
    
    df = pd.DataFrame(data)
    cols = list(df.columns)
    options = [{'label': c, 'value': c} for c in cols]
    
    val_analista = encontrar_coluna(cols, PALAVRAS_ANALISTA)
    val_status = encontrar_coluna(cols, PALAVRAS_STATUS)
    
    # Fallbacks inteligentes
    if val_analista is None and len(cols) > 0:
        val_analista = cols[0]
    if val_status is None and len(cols) > 1:
        val_status = cols[1]
    elif val_status is None and len(cols) > 0:
        val_status = cols[0]
        
    return options, val_analista, options, val_status


@app.callback(
    [Output('map-valores-dentro', 'options'),
     Output('map-valores-dentro', 'value')],
    [Input('store-df', 'data'),
     Input('map-status', 'value')]
)
def update_sla_values(data, col_status):
    """Determina e pré-seleciona os valores válidos representativos de 'Dentro do SLA'."""
    if data is None or len(data) == 0 or not col_status:
        return [], []
    
    df = pd.DataFrame(data)
    if col_status not in df.columns:
        return [], []
        
    valores_unicos = sorted(df[col_status].dropna().astype(str).unique())
    options = [{'label': v, 'value': v} for v in valores_unicos]
    
    # Pré-seleção inteligente com base em palavras-chave
    valores_dentro_detectados = [
        v for v in valores_unicos
        if any(kd in v.lower() for kd in VALORES_DENTRO)
    ]
    
    # Caso nenhum valor dê correspondência, pré-seleciona o primeiro
    if not valores_dentro_detectados and valores_unicos:
        valores_dentro_detectados = [valores_unicos[0]]
        
    return options, valores_dentro_detectados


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
    """Mantém os filtros atualizados conforme o mapeamento das colunas."""
    if data is None or len(data) == 0:
        return [], 'Todos', [], 'Todos', ""
        
    df = pd.DataFrame(data)
    
    # Filtro Analistas
    analistas_opts = [{'label': 'Todos', 'value': 'Todos'}]
    if col_analista and col_analista in df.columns:
        analistas = sorted(df[col_analista].dropna().astype(str).unique())
        analistas_opts.extend([{'label': a, 'value': a} for a in analistas])
    
    # Filtro Status original
    status_opts = [{'label': 'Todos', 'value': 'Todos'}]
    if col_status and col_status in df.columns:
        status_vals = sorted(df[col_status].dropna().astype(str).unique())
        status_opts.extend([{'label': s, 'value': s} for s in status_vals])
        
    # Preserva o filtro atual se ele ainda existir nas opções
    val_analista = current_analista_filter if any(o['value'] == current_analista_filter for o in analistas_opts) else 'Todos'
    val_status = current_status_filter if any(o['value'] == current_status_filter for o in status_opts) else 'Todos'
    
    indicador_arquivo = f"Arquivo ativo: {filename}" if filename else "Dados carregados"
    
    return analistas_opts, val_analista, status_opts, val_status, indicador_arquivo


@app.callback(
    [Output("kpi-total", "children"),
     Output("kpi-sla", "children"),
     Output("kpi-dentro", "children"),
     Output("kpi-fora", "children"),
     Output("kpi-card-sla", "style"),
     Output("gauge-sla", "figure"),
     Output("donut-sla", "figure"),
     Output("barras-analista", "figure"),
     Output("tabela-resumo", "data"),
     Output("tabela-resumo", "columns"),
     Output("tabela-detalhe", "data"),
     Output("tabela-detalhe", "columns")],
    [Input("store-df", "data"),
     Input("map-analista", "value"),
     Input("map-status", "value"),
     Input("map-valores-dentro", "value"),
     Input("filter-analista", "value"),
     Input("filter-status", "value"),
     Input("color-dentro", "value"),
     Input("color-fora", "value"),
     Input("color-destaque", "value")]
)
def update_dashboard_content(data, col_analista, col_status, valores_dentro_sel, filter_analista_val, filter_status_val, color_dentro, color_fora, color_destaque):
    """Recalcula e atualiza todas as métricas, gráficos e tabelas do painel com suporte a cores hexadecimais."""
    empty_fig = go.Figure()
    empty_fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"visible": False},
        yaxis={"visible": False},
        annotations=[{"text": "Sem dados", "xref": "paper", "yref": "paper", "showarrow": False, "font": {"size": 15, "color": "#94a3b8"}}]
    )
    
    # Fallbacks de cor caso vazias
    color_dentro = color_dentro or "#10b981"
    color_fora = color_fora or "#ef4444"
    color_destaque = color_destaque or "#38bdf8"
    
    if data is None or len(data) == 0 or not col_analista or not col_status:
        return "0", "0.0%", "0", "0", {}, empty_fig, empty_fig, empty_fig, [], [], [], []
        
    df = pd.DataFrame(data)
    
    # 1. Filtra registros não nulos das colunas mapeadas
    dff = df.dropna(subset=[col_analista, col_status]).copy()
    dff[col_analista] = dff[col_analista].astype(str).str.strip()
    dff[col_status] = dff[col_status].astype(str).str.strip()
    
    # Define o resultado com base no mapeamento dinâmico feito na UI
    valores_dentro_list = valores_dentro_sel if valores_dentro_sel else []
    dff["Resultado_SLA"] = dff[col_status].apply(
        lambda x: "Dentro SLA" if x in valores_dentro_list else "Fora SLA"
    )
    
    # 2. Aplica filtros selecionados na UI
    if filter_analista_val != "Todos":
        dff = dff[dff[col_analista] == filter_analista_val]
    if filter_status_val != "Todos":
        dff = dff[dff[col_status] == filter_status_val]
        
    total = len(dff)
    dentro = (dff["Resultado_SLA"] == "Dentro SLA").sum()
    fora = total - dentro
    sla_geral = round((dentro / total) * 100, 1) if total > 0 else 0
    
    # Cor do SLA dinâmico para o contorno do card KPI de SLA
    if sla_geral >= 90:
        sla_card_style = {"border": f"1px solid {hex_to_rgba(color_dentro, 0.4)}", "boxShadow": f"0 0 15px {hex_to_rgba(color_dentro, 0.12)}"}
    elif sla_geral >= 70:
        sla_card_style = {"border": "1px solid rgba(234, 179, 8, 0.4)", "boxShadow": "0 0 15px rgba(234, 179, 8, 0.12)"}
    else:
        sla_card_style = {"border": f"1px solid {hex_to_rgba(color_fora, 0.4)}", "boxShadow": f"0 0 15px {hex_to_rgba(color_fora, 0.12)}"}
        
    # --- GRÁFICOS ---
    
    # 1. Gauge
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=sla_geral,
        number={'suffix': '%', 'font': {'size': 38, 'color': '#f8fafc', 'family': 'Inter'}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": "#475569", "tickwidth": 1, "tickfont": {"color": "#94a3b8"}},
            "bar": {"color": color_destaque, "thickness": 0.25},
            "bgcolor": "rgba(15, 23, 42, 0.4)",
            "borderwidth": 1,
            "bordercolor": "rgba(255, 255, 255, 0.08)",
            "steps": [
                {"range": [0, 70], "color": hex_to_rgba(color_fora, 0.08)},
                {"range": [70, 90], "color": "rgba(234, 179, 8, 0.08)"},
                {"range": [90, 100], "color": hex_to_rgba(color_dentro, 0.08)}
            ],
            "threshold": {
                "line": {"color": color_dentro, "width": 2},
                "thickness": 0.8,
                "value": 90
            }
        }
    ))
    fig_gauge.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#94a3b8", family="Inter"),
        margin=dict(t=30, b=10, l=30, r=30),
        height=180
    )
    
    # 2. Donut Chart
    if total > 0:
        contagem = dff["Resultado_SLA"].value_counts().reset_index()
        contagem.columns = ["Resultado", "Quantidade"]
        fig_donut = px.pie(
            contagem,
            names="Resultado",
            values="Quantidade",
            color="Resultado",
            color_discrete_map={"Dentro SLA": color_dentro, "Fora SLA": color_fora},
            hole=0.55
        )
        fig_donut.update_traces(
            textposition="inside", 
            textinfo="percent+value",
            marker=dict(line=dict(color='#0f172a', width=2))
        )
    else:
        fig_donut = empty_fig
        
    fig_donut.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#cbd5e1", family="Inter"),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.15,
            xanchor="center",
            x=0.5,
            font=dict(size=10, color="#94a3b8")
        ),
        margin=dict(t=10, b=40, l=10, r=10),
        height=180
    )
    
    # 3. Stacked Horizontal Bars (Produtividade por Analista)
    if total > 0:
        resumo = (
            dff.groupby([col_analista, "Resultado_SLA"])
            .size()
            .unstack(fill_value=0)
            .reset_index()
        )
        if "Dentro SLA" not in resumo.columns:
            resumo["Dentro SLA"] = 0
        if "Fora SLA" not in resumo.columns:
            resumo["Fora SLA"] = 0
            
        resumo["Total"] = resumo["Dentro SLA"] + resumo["Fora SLA"]
        resumo = resumo.sort_values("Total", ascending=True)
        
        fig_barras = go.Figure()
        fig_barras.add_trace(go.Bar(
            y=resumo[col_analista],
            x=resumo["Dentro SLA"],
            name="Dentro SLA",
            orientation="h",
            marker=dict(
                color=hex_to_rgba(color_dentro, 0.75),
                line=dict(color=color_dentro, width=1)
            ),
            text=resumo["Dentro SLA"],
            textposition="inside",
            insidetextanchor="middle"
        ))
        fig_barras.add_trace(go.Bar(
            y=resumo[col_analista],
            x=resumo["Fora SLA"],
            name="Fora SLA",
            orientation="h",
            marker=dict(
                color=hex_to_rgba(color_fora, 0.75),
                line=dict(color=color_fora, width=1)
            ),
            text=resumo["Fora SLA"],
            textposition="inside",
            insidetextanchor="middle"
        ))
        
        fig_barras.update_layout(
            barmode="stack",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#cbd5e1", family="Inter"),
            xaxis=dict(
                gridcolor="rgba(255, 255, 255, 0.04)",
                tickfont=dict(color="#94a3b8"),
                title="Quantidade de Solicitações"
            ),
            yaxis=dict(
                gridcolor="rgba(255, 255, 255, 0.04)",
                tickfont=dict(color="#94a3b8")
            ),
            height=250 + len(resumo) * 26,
            margin=dict(t=10, b=40, l=130, r=20),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                font=dict(size=10, color="#94a3b8")
            )
        )
    else:
        fig_barras = empty_fig
        resumo = pd.DataFrame(columns=[col_analista, "Dentro SLA", "Fora SLA", "Total"])
        
    # --- TABELAS ---
    
    # 1. Tabela Resumo
    if not resumo.empty:
        resumo_table = resumo.copy()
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
        
    # 2. Tabela Detalhe (limita às 10 colunas iniciais)
    dados_detalhe = dff.to_dict("records")
    cols_detalhe = [c for c in dff.columns if c not in ["Resultado_SLA"]][:10]
    colunas_detalhe = [{"name": c, "id": c} for c in cols_detalhe]
    
    return (
        str(total),
        f"{sla_geral}%",
        str(dentro),
        str(fora),
        sla_card_style,
        fig_gauge,
        fig_donut,
        fig_barras,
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