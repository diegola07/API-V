
import os
import time
import requests
import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Rastreador de Voos", page_icon="✈️")
st.title("✈️ Rastreador de Voos - OpenSky")
st.write("Visualização de aeronaves sobre o território brasileiro.")

BASE = "https://opensky-network.org/api"

def headers_opensky():
    token = os.getenv("OPENSKY_TOKEN")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}

def consultar_voos():
    params = {
        "lamin": -33.75,
        "lomin": -73.99,
        "lamax": 5.27,
        "lomax": -34.79
    }

    response = requests.get(
        f"{BASE}/states/all",
        params=params,
        headers=headers_opensky(),
        timeout=60
    )
    response.raise_for_status()

    data = response.json()
    columns = [
        "icao24", "callsign", "origin_country", "time_position",
        "last_contact", "longitude", "latitude", "baro_altitude",
        "on_ground", "velocity", "true_track", "vertical_rate",
        "sensors", "geo_altitude", "squawk", "spi",
        "position_source", "category"
    ]

    return pd.DataFrame(data.get("states") or [], columns=columns)

if st.button("🔄 Consultar aeronaves"):
    try:
        with st.spinner("Buscando aeronaves..."):
            df = consultar_voos()
        st.session_state["flights"] = df
        st.success(f"{len(df)} aeronaves encontradas.")
    except requests.RequestException as e:
        st.error(f"Erro na OpenSky: {e}")

if "flights" in st.session_state:
    df = st.session_state["flights"].copy()

    if df.empty:
        st.info("Nenhuma aeronave retornada nesta consulta.")
    else:
        df["callsign"] = df["callsign"].fillna("").str.strip()
        df["altitude_km"] = pd.to_numeric(
            df["baro_altitude"], errors="coerce"
        ) / 1000

        filtro = st.selectbox(
            "Situação",
            ["Todas", "Em voo", "No solo"]
        )

        if filtro == "Em voo":
            visual = df[df["on_ground"] == False]
        elif filtro == "No solo":
            visual = df[df["on_ground"] == True]
        else:
            visual = df

        st.metric("Aeronaves no resultado", len(visual))

        st.subheader("🗺️ Mapa de aeronaves")

        mapa = folium.Map(
            location=[-14.2, -51.9],
            zoom_start=4,
            tiles="OpenStreetMap"
        )

        for _, row in visual.iterrows():
            lat = row["latitude"]
            lon = row["longitude"]

            if pd.isna(lat) or pd.isna(lon):
                continue

            nome = row["callsign"] or row["icao24"]

            folium.Marker(
                location=[lat, lon],
                tooltip=nome,
                popup=(
                    f"ICAO24: {row['icao24']}<br>"
                    f"País: {row['origin_country']}<br>"
                    f"Altitude: {row['altitude_km']:.2f} km"
                    if pd.notna(row["altitude_km"])
                    else f"ICAO24: {row['icao24']}"
                ),
                icon=folium.Icon(color="blue", icon="plane")
            ).add_to(mapa)

        st_folium(mapa, width=900, height=500)

        st.subheader("🔎 Pesquisar trajetória por ICAO24")

        icao = st.text_input(
            "Código ICAO24",
            placeholder="Exemplo: 3c6444"
        ).strip().lower()

        if st.button("Consultar trajetória"):
            if len(icao) != 6:
                st.warning("Informe um ICAO24 válido com 6 caracteres.")
            else:
                try:
                    agora = int(time.time())

                    response = requests.get(
                        f"{BASE}/tracks/all",
                        params={"icao24": icao, "time": agora},
                        headers=headers_opensky(),
                        timeout=30
                    )
                    response.raise_for_status()
                    track = response.json()

                    pontos = track.get("path", [])

                    if not pontos:
                        st.warning("Trajetória não disponível.")
                    else:
                        rota = folium.Map(
                            location=[
                                pontos[0][2],
                                pontos[0][3]
                            ],
                            zoom_start=6
                        )

                        coordenadas = [
                            [p[2], p[3]]
                            for p in pontos
                            if p[2] is not None and p[3] is not None
                        ]

                        if coordenadas:
                            folium.PolyLine(
                                coordenadas,
                                color="red",
                                weight=4
                            ).add_to(rota)

                            folium.Marker(
                                coordenadas[0],
                                tooltip="Início"
                            ).add_to(rota)

                            folium.Marker(
                                coordenadas[-1],
                                tooltip="Última posição"
                            ).add_to(rota)

                            st_folium(rota, width=900, height=450)

                except requests.RequestException as e:
                    st.error(f"Erro ao consultar trajetória: {e}")

        st.subheader("📋 Dados das aeronaves")
        st.dataframe(visual, use_container_width=True)

st.caption(
    "A API não fornece categoria comercial/helicóptero diretamente "
    neste resultado. A visualização utiliza posições ADS-B disponíveis."
)
