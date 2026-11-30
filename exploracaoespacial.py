
import os
import requests
import pandas as pd
import streamlit as st
import plotly.express as px
import folium
from streamlit_folium import st_folium
from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Exploração Espacial",
    page_icon="🚀",
    layout="wide"
)

st.title("🚀 Dashboard de Exploração Espacial")
st.write("Explore dados científicos disponibilizados pela NASA.")

NASA_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY")

def get_json(url, params=None):
    response = requests.get(url, params=params, timeout=45)
    response.raise_for_status()
    return response.json()


tab1, tab2, tab3, tab4 = st.tabs([
    "🌌 APOD",
    "☄️ Asteroides",
    "🪐 Exoplanetas",
    "🌍 Eventos naturais"
])

with tab1:
    st.header("Imagem astronômica do dia")

    try:
        apod = get_json(
            "https://science.nasa.gov/wp-json/wp/v2/apod-basic",
            {"api_key": NASA_KEY}
        )

        if isinstance(apod, list):
            apod = apod[0] if apod else {}

        st.subheader(apod.get("title", "Imagem do dia"))
        st.write(apod.get("date", ""))

        image_url = apod.get("hdurl") or apod.get("url")

        if image_url and apod.get("media_type") == "image":
            st.image(image_url, use_container_width=True)
        elif image_url:
            st.markdown(f"[Abrir conteúdo astronômico]({image_url})")

        st.write(apod.get("explanation", "Sem descrição disponível."))

    except (requests.RequestException, ValueError, IndexError) as e:
        st.error(f"Erro ao consultar APOD: {e}")


with tab2:
    st.header("Asteroides próximos da Terra")

    inicio = st.date_input(
        "Data inicial",
        value=date.today() - timedelta(days=3)
    )
    fim = st.date_input("Data final", value=date.today())

    if st.button("Consultar asteroides"):
        if (fim - inicio).days > 7:
            st.warning("Escolha um intervalo de até 7 dias.")
        elif fim < inicio:
            st.warning("A data final deve ser posterior à inicial.")
        else:
            try:
                dados = get_json(
                    "https://api.nasa.gov/neo/rest/v1/feed",
                    {
                        "start_date": inicio.isoformat(),
                        "end_date": fim.isoformat(),
                        "api_key": NASA_KEY
                    }
                )

                asteroides = []

                for dia, lista in dados.get(
                    "near_earth_objects", {}
                ).items():
                    for item in lista:
                        distancia = float(
                            item["close_approach_data"][0][
                                "miss_distance"
                            ]["kilometers"]
                        )

                        velocidade = float(
                            item["close_approach_data"][0][
                                "relative_velocity"
                            ]["kilometers_per_hour"]
                        )

                        asteroides.append({
                            "Nome": item["name"],
                            "Data": dia,
                            "Distância (km)": distancia,
                            "Velocidade (km/h)": velocidade,
                            "Perigoso": item[
                                "is_potentially_hazardous_asteroid"
                            ]
                        })

                df = pd.DataFrame(asteroides)
                st.session_state["asteroids"] = df

            except (requests.RequestException, KeyError, IndexError, ValueError) as e:
                st.error(f"Erro na consulta de asteroides: {e}")

    if "asteroids" in st.session_state:
        df = st.session_state["asteroids"]

        st.metric("Asteroides encontrados", len(df))
        st.dataframe(df, use_container_width=True)

        if not df.empty:
            fig = px.scatter(
                df,
                x="Distância (km)",
                y="Velocidade (km/h)",
                color="Perigoso",
                hover_name="Nome",
                title="Distância versus velocidade dos asteroides"
            )
            st.plotly_chart(fig, use_container_width=True)


with tab3:
    st.header("Exoplanetas confirmados")

    if st.button("Carregar exoplanetas"):
        try:
            query = """
            select pl_name, discoverymethod
            from ps
            where default_flag = 1
            """

            response = requests.get(
                "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
                params={"query": query, "format": "json"},
                timeout=60
            )
            response.raise_for_status()

            df = pd.DataFrame(response.json())
            st.session_state["exoplanets"] = df

        except (requests.RequestException, ValueError) as e:
            st.error(f"Erro no arquivo de exoplanetas: {e}")

    if "exoplanets" in st.session_state:
        df = st.session_state["exoplanets"]

        st.metric("Registros encontrados", len(df))
        st.dataframe(df.head(100), use_container_width=True)

        if "discoverymethod" in df.columns:
            methods = (
                df["discoverymethod"]
                .fillna("Não informado")
                .value_counts()
                .head(15)
                .reset_index()
            )

            methods.columns = ["Método", "Quantidade"]

            fig = px.bar(
                methods,
                x="Quantidade",
                y="Método",
                orientation="h",
                title="Exoplanetas por método de descoberta"
            )

            st.plotly_chart(fig, use_container_width=True)


with tab4:
    st.header("Eventos naturais das últimas 48 horas")

    if st.button("🌍 Consultar eventos"):
        try:
            eventos = get_json(
                "https://eonet.gsfc.nasa.gov/api/v3/events",
                {"status": "open", "days": 2}
            )

            pontos = []

            for evento in eventos.get("events", []):
                for geometria in evento.get("geometry", []):
                    coordenadas = geometria.get("coordinates", [])

                    if geometria.get("type") != "Point":
                        continue

                    if len(coordenadas) < 2:
                        continue

                    pontos.append({
                        "Evento": evento.get("title"),
                        "Categoria": ", ".join(
                            c.get("title", "")
                            for c in evento.get("categories", [])
                        ),
                        "Longitude": coordenadas[0],
                        "Latitude": coordenadas[1],
                        "Data": geometria.get("date")
                    })

            st.session_state["events"] = pd.DataFrame(pontos)

        except (requests.RequestException, ValueError) as e:
            st.error(f"Erro na consulta EONET: {e}")

    if "events" in st.session_state:
        df = st.session_state["events"]

        st.metric("Eventos encontrados", len(df))

        if not df.empty:
            mapa = folium.Map(
                location=[0, 0],
                zoom_start=2
            )

            for _, evento in df.iterrows():
                folium.Marker(
                    [evento["Latitude"], evento["Longitude"]],
                    popup=(
                        f"{evento['Evento']}<br>"
                        f"{evento['Categoria']}"
                    ),
                    tooltip=evento["Evento"]
                ).add_to(mapa)

            st_folium(mapa, width=900, height=500)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("Nenhum evento encontrado no período.")
