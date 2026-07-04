import streamlit as st

st.set_page_config(
    page_title="FusionQuery",
    layout="wide",
    initial_sidebar_state="collapsed"
)

from ui.data_sources import render_data_sources
from ui.workspace import render_workspace
from ui.monitoring import render_monitoring



def load_css():
    with open("styles/main.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


load_css()

st.markdown(
    """
    <div class="topbar">
        <div class="topbar-brand">
            <svg class="topbar-logo-svg" width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
              <!-- Outer rounded square -->
              <rect width="32" height="32" rx="8" fill="#8B5CF6" opacity="0.12"/>
              <!-- F mark: vertical bar -->
              <rect x="9" y="8" width="3" height="16" rx="1.5" fill="#8B5CF6"/>
              <!-- F mark: top horizontal bar -->
              <rect x="9" y="8" width="12" height="3" rx="1.5" fill="#8B5CF6"/>
              <!-- F mark: mid horizontal bar (shorter) -->
              <rect x="9" y="14.5" width="9" height="2.5" rx="1.25" fill="#A78BFA"/>
            </svg>
            <div class="topbar-text">
                <div class="topbar-title">FusionQuery</div>
                <div class="topbar-sub">Intelligent Query Engine</div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2, tab3 = st.tabs(["Data Sources", "Query Workspace", "Monitoring"])

with tab1:
    render_data_sources()

with tab2:
    render_workspace()

with tab3:
    render_monitoring()

st.markdown(
    """
    <div class="fq-footer">
        <span class="fq-footer-name">FusionQuery</span>
        <span class="fq-footer-sep">·</span>
        <span class="fq-footer-tag">Unified Text2SQL + RAG Platform</span>
    </div>
    """,
    unsafe_allow_html=True,
)
