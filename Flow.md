┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                                             │
│                                    ┌─────────────────────────┐                                              │
│                                    │   **User / Trigger**    │                                              │
│                                    │  (Travel Query Input)   │                                              │
│                                    └────────────┬────────────┘                                              │
│                                         Query   │   ▲  Final Response                                       │
│                                                 ▼   │                                                       │
│                                    ┌─────────────────────────┐                                              │
│                                    │    **Orchestrator**      │                                              │
│                                    │  (Manages workflow,      │                                              │
│                                    │   dispatches agents,     │──────────────────────┐                       │
│                                    │   synthesizes response)  │                      │                       │
│                                    └──┬─────┬─────┬─────┬────┘                      │                       │
│                                       │     │     │     │                            │                       │
│  ┌────────────────────────────────────┼─────┼─────┼─────┼────────────┐    ┌─────────┼──────────────────────┐│
│  │  AGENT SERVICE                     │     │     │     │            │    │  DATA SOURCES                  ││
│  │                                    ▼     │     │     │            │    │                                ││
│  │           ┌──────────────────────────┐   │     │     │            │    │  ┌────────────────────┐        ││
│  │           │    **Agent-1**           │   │     │     │            │    │  │  Open-Meteo API    │        ││
│  │           │ Triage & Classification  │   │     │     │            │    │  │  (Weather Data)    │        ││
│  │           │ • classify_incident()    │   │     │     │            │    │  └─────────┬──────────┘        ││
│  │           │ • extract_keywords()     │   │     │     │            │    │            │                   ││
│  │           │ • search_web()           │   │     │     │            │    │  ┌────────────────────┐        ││
│  │           │ • check_alerts()         │   │     │     │            │    │  │  DuckDuckGo        │        ││
│  │           └──────────┬───────────────┘   │     │     │            │    │  │  (Web Search)      │        ││
│  │                      │                   │     │     │            │    │  └─────────┬──────────┘        ││
│  │              Triage  │                   ▼     │     │            │    │            │                   ││
│  │              Result  │  ┌──────────────────────────┐ │            │    │  ┌────────────────────┐        ││
│  │                      │  │    **Agent-2**           │ │            │    │  │  ChromaDB          │        ││
│  │                      │  │ Weather & Season         │ │  queries   │    │  │  (Vector Store)    │        ││
│  │                      │  │ (MCP Server)             │─┼────────────┼────┼──│  + MiniLM-L6       │        ││
│  │                      │  │ • get_weather()          │ │            │    │  │  (Embeddings)      │        ││
│  │                      │  │ • get_best_season()      │ │            │    │  └─────────┬──────────┘        ││
│  │                      │  │ • get_alerts()           │ │            │    │            │                   ││
│  │                      │  └──────────┬──────────────┘  │            │    │  ┌────────────────────┐        ││
│  │                      │             │                  ▼            │    │  │  knowledge_base.csv│        ││
│  │                      │   Weather   │  ┌──────────────────────┐    │    │  │  (30 Articles)     │        ││
│  │                      │   Data      │  │    **Agent-3**       │    │    │  └─────────┬──────────┘        ││
│  │                      │             │  │ Places & Knowledge   │    │    │            │                   ││
│  │                      │             │  │ (RAG)                │────┼────┼────────────┘                   ││
│  │                      │ ---------------│  │ • search_kb()        │    │    │                                ││
│  │                      │             │  │ • MiniLM-L6 embed    │    │    │  ┌────────────────────┐        ││
│  │                      │             │  │ • Top-5 + scores     │    │    │  │  alerts.json       │        ││
│  │                      │             │  └──────────┬───────────┘    │    │  │  (Alert History)   │        ││
│  │                      │             │             │                │    │  └────────────────────┘        ││
│  │                      │  Recommend- │   KB        │                │    │                                ││
│  │                      │  ations     │   Articles  │                │    │                                ││
│  │                      │             │             │                │    └────────────────────────────────┘│
│  │                      ▼             ▼             ▼                │                                      │
│  │    
│  │                                  │                                │                                      │
│  │                                  │  reads all context             │                                      │
│  │                                  ▼                                │                                      │
│  │           ┌──────────────────────────────────────┐                │                                      │
│  │           │    **Agent-4**                       │                │                                      │
│  │           │ Itinerary Generation                 │                │                                      │
│  │           │ (Creative / LLM Reasoning)           │                │                                      │
│  │           │ • Day-by-day plan                    │                │                                      │
│  │           │ • Budget breakdown                   │                │                                      │
│  │           │ • Weather-aware scheduling           │                │                                      │
│  │           └──────────────────────┬───────────────┘                │                                      │
│  │                                  │                                │                                      │
│  └──────────────────────────────────┼────────────────────────────────┘                                      │
│                                     │  Final Itinerary                                                      │
│                                     ▼                                                                       │
│                        ┌─────────────────────────┐                                                          │
│                        │   **Orchestrator**       │                                                          │
│                        │  Synthesizes & Returns   │                                                          │
│                        └─────────────────────────┘                                                          │
│                                                                                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

═══════════════════════════════════════════════════════════════════════════════════════
INTERACTION PATTERN (Non-Sequential):
═══════════════════════════════════════════════════════════════════════════════════════

  Query: "Plan 3 days in Goa under ₹15K"

  ┌──────────────────────────────────────────────────────────────────────┐
  │                                                                      │
  │  Orchestrator dispatches agents based on query (NOT all, NOT fixed)  │
  │                                                                      │
  │  Path A: Budget query                                                │
  │  ────────────────────                                                │
  │  Agent-1 (classify) ──┬──► Agent-2 (weather) ──► Shared Memory      │
  │                       └──► Agent-3 (places)  ──► Shared Memory      │
  │                                                       │              │
  │                                    Agent-4 reads ◄────┘              │
  │                                                                      │
  │  Path B: "Best time to visit Manali?"                                │
  │  ───────────────────────────────────                                 │
  │  Agent-1 (classify) ──► Agent-2 (weather) ──► Shared Memory         │
  │                                                    │                 │
  │                              Agent-4 reads ◄───────┘                 │
  │         (Agent-3 NOT activated — no place search needed)             │
  │                                                                      │
  │  Path C: "Suggest restaurants in Jaipur"                             │
  │  ──────────────────────────────────────                              │
  │  Agent-1 (classify) ──► Agent-3 (RAG search) ──► Agent-4 (plan)     │
  │         (Agent-2 NOT activated — no weather needed)                  │
  │                                                                      │
  │  ⚡ KEY: Different queries = Different agent activation paths        │
  │     Agents react to findings, not a hardcoded sequence               │
  │                                                                      │
  └──────────────────────────────────────────────────────────────────────┘