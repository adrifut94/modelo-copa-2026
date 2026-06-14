# -*- coding: utf-8 -*-
"""
SISTEMA QUANTITATIVO DE PRECIFICAÇÃO - FRONT-END STREAMLIT
Interface Gráfica de Usuário para Computador Local e Hospedagem na Nuvem
"""

import streamlit as st
# Importa o pipeline de cálculo do arquivo vizinho
from seu_codigo_motor_quant import execute_match_arbitrage_pipeline

# Configuração da página da web
st.set_page_config(
    page_title="Quant Engine - WC 2026", 
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.title("⚽ Motor Quantitativo de Precificação - Copa 2026")
st.markdown("Insira os dados dos XI iniciais oficiais (60 minutos antes do jogo) e as odds atuais para escanear anomalias e EV+.")

st.divider()

# Divisão da tela em duas colunas para as equipes
col1, col2 = st.columns(2)

with col1:
    st.header("🏠 Mandante (Equipe A)")
    team_a = st.text_input("Nome da Seleção Mandante", value="Sérvia")
    
    # Área de texto para colar os valores de mercado separados por vírgula
    mvs_a_input = st.text_area(
        "Valores de Mercado dos 11 Titulares (Separados por vírgula em M€)", 
        value="80.0, 10.0, 5.0, 5.0, 4.0, 4.0, 3.0, 3.0, 2.0, 2.0, 2.0"
    )
    
    # Seleção da liga para aplicar os deflatores econômicos do modelo
    dominant_league_a = st.selectbox(
        "Liga Predominante do Elenco Mandante", 
        ["EPL", "TOP4", "SPL_SEC", "AMERICAS", "EMERGING"], 
        index=0,
        key="league_a"
    )

with col2:
    st.header("🚌 Visitante (Equipe B)")
    team_b = st.text_input("Nome da Seleção Visitante", value="Coreia do Sul")
    
    mvs_b_input = st.text_area(
        "Valores de Mercado dos 11 Titulares (Separados por vírgula em M€)", 
        value="15.0, 15.0, 12.0, 12.0, 10.0, 10.0, 10.0, 8.0, 8.0, 7.0, 5.0"
    )
    
    dominant_league_b = st.selectbox(
        "Liga Predominante do Elenco Visitante", 
        ["EPL", "TOP4", "SPL_SEC", "AMERICAS", "EMERGING"], 
        index=1,
        key="league_b"
    )

st.divider()

# Painel de Entrada de Odds do Mercado
st.header("🎲 Odds Oferecidas pelas Casas (Mercado 1X2)")
col_o1, col_ox, col_o2 = st.columns(3)

with col_o1:
    odd_1 = st.number_input("Odd para Vitória do Mandante (1)", value=1.95, min_value=1.01, step=0.01)
with col_ox:
    odd_x = st.number_input("Odd para Empate (X)", value=3.50, min_value=1.01, step=0.01)
with col_o2:
    odd_2 = st.number_input("Odd para Vitória do Visitante (2)", value=4.20, min_value=1.01, step=0.01)

# Filtro de Limiar de Segurança de EV+
ev_threshold = st.slider("Gatilho de EV+ Mínimo para Entrada (Margem de Segurança)", min_value=0.00, max_value=0.15, value=0.04, step=0.01)

st.divider()

# Processamento e pipeline de cálculo
if st.button("🚀 PROCESSAR MATRIZ E ESCANEAR VALOR", type="primary"):
    try:
        # Tratamento e conversão das strings de input em listas numéricas de floats
        squad_a_mv = [float(x.strip()) for x in mvs_a_input.split(",") if x.strip()]
        squad_b_mv = [float(x.strip()) for x in mvs_b_input.split(",") if x.strip()]
        
        # Validação do número de jogadores enviados
        if len(squad_a_mv) != 11 or len(squad_b_mv) != 11:
            st.error(f"❌ Erro de input: O XI Inicial precisa conter exatamente 11 jogadores. Você enviou {len(squad_a_mv)} para o Mandante e {len(squad_b_mv)} para o Visitante.")
        else:
            # Geração automática das listas de ligas baseadas na escolha do usuário
            squad_a_leagues = [dominant_league_a] * 11
            squad_b_leagues = [dominant_league_b] * 11
            odds_1x2 = (odd_1, odd_x, odd_2)
            
            # Dispara o motor analítico
            output = execute_match_arbitrage_pipeline(
                team_a=team_a, team_b=team_b,
                squad_a_mv=squad_a_mv, squad_a_leagues=squad_a_leagues,
                squad_b_mv=squad_b_mv, squad_b_leagues=squad_b_leagues,
                odds_1x2=odds_1x2,
                ev_threshold=ev_threshold
            )
            
            st.success("🎯 Matriz de Poisson Bivariada calculada com sucesso!")
            
            # Bloco de Métricas Resumidas
            m_col1, m_col2, m_col3 = st.columns(3)
            m_col1.metric(f"💰 MV Ajustado {team_a}", f"€{output['mv_adjusted'][0]:.1f}M", f"Gini: {output['gini_indices'][0]:.3f}")
            m_col2.metric(f"💰 MV Ajustado {team_b}", f"€{output['mv_adjusted'][1]:.1f}M", f"Gini: {output['gini_indices'][1]:.3f}")
            m_col3.metric("📊 Overround Embutido", f"{output['odds_overround']:.2%}")
            
            st.subheader("🎯 Grade de Oportunidades Encontradas")
            
            # Loop para renderizar o resultado de cada desfecho comercial
            for res in output["results"]:
                nome_desfecho = f"Vitória de {team_a}" if res['outcome'] == "1" else ("Empate" if res['outcome'] == "X" else f"Vitória de {team_b}")
                
                if res["is_value"]:
                    st.info(
                        f"🚨 **OPORTUNIDADE DE VALOR ENCONTRADA: [{nome_desfecho}]**\n\n"
                        f"* **Odd Disponível:** {res['odd']:.2f} | **Nossa Probabilidade:** {res['p_model']:.2%} (Mercado Justo: {res['p_fair_consensus']:.2%})\n\n"
                        f"* **Margem de EV+:** {res['ev']:+0.2%}\n\n"
                        f"* **Gestão de Banca sugerida:** Investir **{res['recommended_stake']:.2%}** da banca padrão (Kelly Fracionado)."
                    )
                else:
                    st.text(f"Desfecho [{nome_desfecho}] -> Sem valor esperado positivo (EV: {res['ev']:+0.2%})")
                    
    except ValueError:
        st.error("❌ Erro de formatação: Certifique-se de usar apenas números separados por vírgulas nos campos de valor de mercado (Ex: 12.5, 4.2, 0.8).")
