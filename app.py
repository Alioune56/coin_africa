import streamlit as st
import pandas as pd
import plotly.express as px
import os
import requests
from bs4 import BeautifulSoup
import time

# ============================================================
# CONFIGURATION
# ============================================================
st.set_page_config(page_title="CoinAfrique", layout="wide", page_icon="🐾")

# ============================================================
# CATEGORIES
# ============================================================
CATEGORIES = {
    "Chiens":                    "https://sn.coinafrique.com/categorie/chiens",
    "Moutons":                   "https://sn.coinafrique.com/categorie/moutons",
    "Poules / Lapins / Pigeons": "https://sn.coinafrique.com/categorie/poules-lapins-et-pigeons",
    "Autres Animaux":            "https://sn.coinafrique.com/categorie/autres-animaux",
}

NOMS_FICHIERS = {
    "Chiens":                    "chiens.csv",
    "Moutons":                   "moutons.csv",
    "Poules / Lapins / Pigeons": "poules_lapins_pigeons.csv",
    "Autres Animaux":            "autres_animaux.csv",
}

# ============================================================
# SCRAPING — meme logique que le notebook
# ============================================================
def scrape_category(base_url, nb_pages):
    df = pd.DataFrame()

    for i in range(1, nb_pages + 1):
        url = f"{base_url}?page={i}"
        res = requests.get(url)
        soup = BeautifulSoup(res.content, "html.parser")
        containers = soup.find_all('div', 'col s6 m4 l3')

        data = []
        for container in containers:
            try:
                name       = container.find('p', 'ad__card-description').text
                price      = container.find('p', 'ad__card-price').text.strip('CFA')
                adress     = container.find('p', 'ad__card-location').text.replace('location_on', '')
                image_link = container.find('img')['src']
                data.append({'Nom': name, 'Prix': price, 'Adresse': adress, 'Lien_image': image_link})
            except:
                pass

        DF = pd.DataFrame(data)
        df = pd.concat([DF, df], axis=0).reset_index(drop=True)
        time.sleep(0.5)

    return df

# ============================================================
# NETTOYAGE PRIX — meme logique que le notebook
# ============================================================
def nettoyer_prix(df):
    df = df.copy()
    if "Prix" in df.columns:
        df["Prix"] = df["Prix"].astype(str).str.replace(" ", "", regex=False)
        df["Prix"] = pd.to_numeric(df["Prix"], errors="coerce")
        df = df.dropna(subset=["Prix"])
        df["Prix"] = df["Prix"].astype(int)
    return df

# ============================================================
# CHARGEMENT DES CSV
# ============================================================
@st.cache_data
def load_csv_files(dossier="Data"):
    if not os.path.exists(dossier):
        return {}
    data_dict = {}
    for fichier in os.listdir(dossier):
        if fichier.endswith(".csv"):
            df = pd.read_csv(os.path.join(dossier, fichier))
            data_dict[fichier] = df
    return data_dict

# ============================================================
# MENU
# ============================================================
st.sidebar.title("🐾 CoinAfrique")
st.sidebar.markdown("---")
menu = st.sidebar.radio("Navigation", ["📊 Dashboard", "🔍 Scraping Live", "⬇️ Télécharger CSV", "📝 Formulaire"])

st.title("📊 CoinAfrique — Animaux au Sénégal")
st.markdown("---")

# ============================================================
# PAGE 1 : DASHBOARD
# ============================================================
if menu == "📊 Dashboard":

    st.subheader("📊 Dashboard")
    data_files = load_csv_files()

    if not data_files:
        st.warning("⚠️ Aucun fichier CSV dans Data/. Lance d'abord un scraping.")

    else:
        # Choisir le fichier
        fichier = st.selectbox(
            "Choisir une catégorie",
            list(data_files.keys()),
            format_func=lambda x: x.replace(".csv", "").replace("_", " ").title()
        )

        # Charger et nettoyer
        df = nettoyer_prix(data_files[fichier])

        # Filtrer outliers (95e percentile)
        seuil     = df["Prix"].quantile(0.95)
        df_filtre = df[df["Prix"] <= seuil].copy()

        # KPIs
        col1, col2, col3 = st.columns(3)
        col1.metric("📋 Annonces", f"{len(df):,}")
        col2.metric("📈 Prix moyen", f"{int(df['Prix'].mean()):,} FCFA")
        col3.metric("🏆 Prix max", f"{int(df['Prix'].max()):,} FCFA")

        st.markdown("---")

        # Graphiques
        col_g1, col_g2 = st.columns(2)

        with col_g1:
            fig = px.histogram(df_filtre, x="Prix", nbins=25, title="Distribution des Prix",
                               color_discrete_sequence=["#63b3ed"], template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)

        with col_g2:
            fig = px.box(df_filtre, y="Prix", points="outliers", title="Boxplot des Prix",
                         color_discrete_sequence=["#b794f4"], template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)

        # Annonce la plus chere
        if "Nom" in df.columns:
            prix_max    = df["Prix"].max()
            produit_max = df[df["Prix"] == prix_max].iloc[0]["Nom"]
            st.info(f"💎 Annonce la plus chère : **{produit_max}** — {prix_max:,} FCFA")

        # Top 10 villes
        if "Adresse" in df.columns:
            st.markdown("---")
            df["Ville"]  = df["Adresse"].astype(str).str.split(",").str[0].str.strip()
            top_villes   = df["Ville"].value_counts().head(10).reset_index()
            top_villes.columns = ["Ville", "Nombre"]
            fig = px.bar(top_villes, x="Nombre", y="Ville", orientation="h",
                         title="Top 10 Villes", color="Nombre",
                         color_continuous_scale=["#2b6cb0", "#63b3ed", "#b794f4"],
                         template="plotly_dark")
            fig.update_layout(yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig, use_container_width=True)


# ============================================================
# PAGE 2 : SCRAPING LIVE
# ============================================================
elif menu == "🔍 Scraping Live":

    st.subheader("🔍 Scraping en direct")
    st.info("Choisis une catégorie et le nombre de pages, puis clique sur Lancer.")

    col_a, col_b = st.columns(2)
    with col_a:
        categorie = st.selectbox("Catégorie", list(CATEGORIES.keys()))
    with col_b:
        nb_pages = st.number_input("Nombre de pages", min_value=1, max_value=20, value=2, step=1)

    if st.button("🚀 Lancer le Scraping"):
        with st.spinner("Scraping en cours..."):
            df_scraped = scrape_category(CATEGORIES[categorie], nb_pages)

        if df_scraped.empty:
            st.warning("⚠️ Aucune donnée récupérée.")
        else:
            os.makedirs("Data", exist_ok=True)
            nom_fichier = NOMS_FICHIERS[categorie]
            df_scraped.to_csv(os.path.join("Data", nom_fichier), index=False)

            st.success(f"✅ {len(df_scraped)} annonces sauvegardées dans Data/{nom_fichier}")
            st.dataframe(df_scraped, use_container_width=True)

            st.download_button(
                label="⬇️ Télécharger le CSV",
                data=df_scraped.to_csv(index=False).encode("utf-8"),
                file_name=nom_fichier,
                mime="text/csv"
            )
            st.cache_data.clear()


# ============================================================
# PAGE 3 : TELECHARGER CSV
# ============================================================
elif menu == "⬇️ Télécharger CSV":

    st.subheader("⬇️ Téléchargement des fichiers CSV")

    # Upload Web Scraper brut
    st.markdown("#### 📤 Importer un fichier Web Scraper (brut)")
    uploaded = st.file_uploader("Charger un CSV depuis Web Scraper", type=["csv"])

    if uploaded is not None:
        df_brut = pd.read_csv(uploaded)
        st.success(f"✅ {len(df_brut)} lignes chargées.")
        st.dataframe(df_brut, use_container_width=True)
        st.download_button(
            label="⬇️ Télécharger ce fichier",
            data=df_brut.to_csv(index=False).encode("utf-8"),
            file_name=uploaded.name,
            mime="text/csv"
        )

    st.markdown("---")

    # Fichiers dans Data/
    st.markdown("#### 📁 Fichiers dans Data/")
    data_files = load_csv_files()

    if not data_files:
        st.warning("⚠️ Aucun fichier CSV dans Data/.")
    else:
        for nom, df in data_files.items():
            label = nom.replace(".csv", "").replace("_", " ").title()
            with st.expander(f"📄 {label} — {len(df)} lignes"):
                st.dataframe(df, use_container_width=True)
                st.download_button(
                    label=f"⬇️ Télécharger {nom}",
                    data=df.to_csv(index=False).encode("utf-8"),
                    file_name=nom,
                    mime="text/csv",
                    key=f"dl_{nom}"
                )


# ============================================================
# PAGE 4 : FORMULAIRE
# ============================================================
elif menu == "📝 Formulaire":

    st.subheader("📝 Formulaire d'évaluation")

    LIEN = "https://ee.kobotoolbox.org/single/MxeBwfhQ"

    st.markdown(
        f'<a href="{LIEN}" target="_blank">'
        f'<button style="background:#2b6cb0;color:white;border:none;border-radius:8px;'
        f'padding:12px 28px;font-size:1rem;cursor:pointer;font-weight:600;">'
        f'📝 Ouvrir le formulaire</button></a>',
        unsafe_allow_html=True
    )

    st.markdown("---")

    st.markdown(
        f'<iframe src="{LIEN}" width="100%" height="700" frameborder="0"></iframe>',
        unsafe_allow_html=True
    )