import streamlit as st

st.set_page_config(page_title="Oranjia · Supply chain 2026", page_icon="🍊", layout="wide")

pages = {
    "": [st.Page("vues/accueil.py", title="Vue d'ensemble", icon="🏠", default=True)],
    "Aval": [
        st.Page("vues/ventes.py", title="Ventes", icon="💰"),
        st.Page("vues/service.py", title="Service client", icon="✅"),
        st.Page("vues/transport.py", title="Transport", icon="🚚"),
        st.Page("vues/paiements.py", title="Paiements clients", icon="🧾"),
    ],
    "Amont et usine": [
        st.Page("vues/approvisionnement.py", title="Achats et import", icon="🚢"),
        st.Page("vues/production.py", title="Production", icon="🏭"),
        st.Page("vues/stocks.py", title="Stocks", icon="📦"),
    ],
    "Outils": [st.Page("vues/explorateur.py", title="Explorateur libre", icon="🔎")],
}
st.navigation(pages).run()
