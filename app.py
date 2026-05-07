"""
Streamlit UI - Smart Travel Planner
======================================
Chat interface with agent activity visibility panel.
Run: streamlit run app.py
"""

import streamlit as st
import sys
import os
import io
from contextlib import redirect_stdout

# Add project directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from crew import run_travel_crew
from rag_setup import ingest_knowledge_base, get_or_create_collection

# ─── Page Configuration ───
st.set_page_config(
    page_title="Smart Travel Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Custom CSS ───
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E3A5F;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .agent-card {
        background: #f8f9fa;
        border-left: 4px solid #4CAF50;
        padding: 10px 15px;
        margin: 8px 0;
        border-radius: 4px;
        font-size: 0.85rem;
        color: #333; 
    }
    .agent-card.triage { border-left-color: #FF9800; }
    .agent-card.weather { border-left-color: #2196F3; }
    .agent-card.places { border-left-color: #9C27B0; }
    .agent-card.itinerary { border-left-color: #4CAF50; }
    .stChatMessage { max-width: 100%; }
</style>
""", unsafe_allow_html=True)


# ─── Initialize Session State ───
if "messages" not in st.session_state:
    st.session_state.messages = []
if "agent_logs" not in st.session_state:
    st.session_state.agent_logs = []
if "kb_ingested" not in st.session_state:
    st.session_state.kb_ingested = False


# ─── Sidebar: Agent Visibility Panel ───
with st.sidebar:
    st.markdown("### Agent Activity")
    st.markdown("---")

    # Agent status indicators
    agents_info = [
        ("Triage Agent", "Classifies queries, extracts keywords, checks alerts", "triage"),
        ("Weather Agent", "MCP Server: real-time weather, seasons, forecasts", "weather"),
        ("Places Agent", "RAG search on 500-record knowledge base", "places"),
        ("Itinerary Agent", "Builds day-by-day travel plans", "itinerary"),
    ]

    for name, desc, css_class in agents_info:
        st.markdown(f"""
        <div class="agent-card {css_class}">
            <strong>{name}</strong><br>
            <small>{desc}</small>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # Knowledge Base status
    st.markdown("### Knowledge Base")
    collection = get_or_create_collection()
    kb_count = collection.count()

    if kb_count > 0:
        st.success(f"Loaded: {kb_count} records")
        st.session_state.kb_ingested = True
    else:
        st.warning("Not ingested yet")
        if st.button("Ingest Knowledge Base"):
            with st.spinner("Ingesting CSV into ChromaDB..."):
                success = ingest_knowledge_base()
                if success:
                    st.session_state.kb_ingested = True
                    st.rerun()
                else:
                    st.error("Ingestion failed. Check knowledge_base.csv exists.")

    st.markdown("---")

    # Recent Agent Logs
    st.markdown("### Recent Agent Logs")
    if st.session_state.agent_logs:
        for log in st.session_state.agent_logs[-10:]:
            st.text(log)
    else:
        st.caption("No activity yet. Send a query to see agent logs.")

    # Clear chat button
    st.markdown("---")
    if st.button("Clear Chat History"):
        st.session_state.messages = []
        st.session_state.agent_logs = []
        st.rerun()


# ─── Main Chat Area ───
st.markdown('<p class="main-header">Smart Travel Planner</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-header">Multi-agent AI system powered by CrewAI + Mistral Large 3 (Azure) + MCP Server | '
    'Ask about Indian destinations, weather, itineraries, food, and more!</p>',
    unsafe_allow_html=True
)

# Example queries
with st.expander("Example Queries (click to expand)"):
    examples = [
        "Plan a 3-day trip to Goa for friends with budget Rs 5000 per day",
        "What is the best time to visit Ladakh? How is the weather now?",
        "Suggest a weekend itinerary for Jaipur covering forts and food",
        "I want to go trekking in Manali. What are the options and costs?",
        "Best beaches in India for a couple in December",
        "Compare Rishikesh and Gokarna for a solo adventure trip",
    ]
    for ex in examples:
        st.code(ex, language=None)

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
user_input = st.chat_input("Ask about any Indian travel destination...")

if user_input:
    # Add user message to chat
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Process with crew
    with st.chat_message("assistant"):
        with st.spinner("Agents working on your query..."):
            # Capture agent verbose output for logs
            log_capture = io.StringIO()

            try:
                st.session_state.agent_logs.append(f"Query: {user_input[:50]}...")
                st.session_state.agent_logs.append("Triage Agent: Analyzing...")
                st.session_state.agent_logs.append("Weather Agent: Fetching data...")
                st.session_state.agent_logs.append("Places Agent: Searching KB...")
                st.session_state.agent_logs.append("Itinerary Agent: Planning...")

                # Run the crew
                response = run_travel_crew(user_input)

                st.session_state.agent_logs.append("All agents: Complete")

            except Exception as e:
                response = (
                    f"I encountered an error while processing your query:\n\n"
                    f"`{str(e)}`"
                )
                st.session_state.agent_logs.append(f"ERROR: {str(e)[:80]}")

        # Display response
        st.markdown(response)

    # Save assistant message
    st.session_state.messages.append({"role": "assistant", "content": response})
