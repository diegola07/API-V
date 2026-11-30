
import requests
import pandas as pd
import streamlit as st
import plotly.express as px

BASE = "https://dadosabertos.camara.leg.br/api/v2"

st.set_page_config(page_title="Dashboard Legislativo", page_icon="🏛️")
st.title("🏛️ Dashboard de Atividade Legislativa")
st.write("Explore os dados abertos da Câmara dos Deputados.")

def consultar(endpoint, params=None):
    headers = {"Accept": "application/json"}
    response = requests.get(
        f"{BASE}/{endpoint}",
        params=params,
        headers=headers,
        timeout=40
    )
    response.raise_for_status()
    return response.json()

def buscar_proposicoes(tema, ano):
    registros = []
    pagina = 1

    while pagina <= 5:
        dados = consultar("proposicoes", {
            "ano": ano,
            "keywords": tema,
            "itens": 100,
            "pagina": pagina,
            "ordem": "ASC",
            "ordenarPor": "id"
        })

        itens = dados.get("dados", [])
        if not itens:
            break

        registros.extend(itens)
        pagina += 1

        if len(itens) < 100:
            break

    return registros

tema = st.text_input("Tema da pesquisa", "saúde")
ano = st.number_input("Ano", 2001, 2026, 2025)

if st.button("Pesquisar proposições"):
    try:
        with st.spinner("Consultando a Câmara..."):
            dados = buscar_proposicoes(tema, int(ano))

        if not dados:
            st.warning("Nenhuma proposição encontrada.")
        else:
            df = pd.DataFrame(dados)
            st.session_state["proposicoes"] = df
            st.success(f"{len(df)} proposições encontradas.")

    except requests.RequestException as e:
        st.error(f"Erro na API: {e}")

if "proposicoes" in st.session_state:
    df = st.session_state["proposicoes"]

    st.subheader("📋 Proposições encontradas")
    colunas = [
        c for c in ["id", "siglaTipo", "numero", "ano", "ementa"]
        if c in df.columns
    ]
    st.dataframe(df[colunas], use_container_width=True)

    st.metric("Total de proposições", len(df))

    st.subheader("📊 Proposições por tipo")

    if "siglaTipo" in df.columns:
        tipos = df["siglaTipo"].value_counts().reset_index()
        tipos.columns = ["Tipo", "Quantidade"]

        fig = px.bar(
            tipos,
            x="Tipo",
            y="Quantidade",
            title="Quantidade de proposições por tipo"
        )
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("🔎 Autores e ranking")

    ranking = []

    for _, prop in df.iterrows():
        try:
            autores = consultar(
                f"proposicoes/{int(prop['id'])}/autores"
            ).get("dados", [])

            for autor in autores:
                nome = autor.get("nome")
                if nome:
                    ranking.append({
                        "Deputado/Autor": nome,
                        "Proposições": 1
                    })

        except (requests.RequestException, ValueError, TypeError):
            continue

    if ranking:
        ranking_df = pd.DataFrame(ranking)
        ranking_df = (
            ranking_df.groupby("Deputado/Autor")["Proposições"]
            .sum()
            .reset_index()
            .sort_values("Proposições", ascending=False)
            .head(15)
        )

        fig = px.bar(
            ranking_df.sort_values("Proposições"),
            x="Proposições",
            y="Deputado/Autor",
            orientation="h",
            title="Ranking de autores das proposições"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Não foi possível obter os autores desta consulta.")

    st.download_button(
        "Baixar proposições CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        "proposicoes.csv",
        "text/csv"
    )

st.caption(
    "A autoria pode incluir coautores e outros tipos de autores. "
    "O ranking não representa exclusivamente o primeiro signatário."
)
