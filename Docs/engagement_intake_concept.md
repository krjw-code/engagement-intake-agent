# Engagement Intake Agent System
## High-Level Concept Document

**Version:** 0.2  
**Date:** December 2024  
**Scope:** Phase 1 — Opportunity to Risk Assessment

---

## Executive Summary

This POC demonstrates a multi-agent system for professional services engagement intake, built entirely on Microsoft's AI platform. The solution uses **Semantic Kernel** to orchestrate multiple specialised agents deployed in **Azure AI Foundry**, with a **Teams SDK** custom application as the user interface.

Phase 1 covers the journey from initial opportunity capture through to risk assessment decision, incorporating multiple human-in-the-loop approval gates.

---

## Key Architectural Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **Agent count** | 4 agents | Separation of concerns: Opportunity Capture, Sales Entry, Conflicts, Risk |
| **Agent communication** | Via orchestrator only | Central control, auditability, consistent state management |
| **HITL implementation** | Custom proactive messaging | Full control, single codebase, no Power Platform dependency |
| **State persistence** | Cosmos DB | Flexible schema, audit trail, query capability |

---

## Phase 1 Workflow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PHASE 1 SCOPE                                     │
│                         (4 Agents, 3 HITL Gates)                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                        ORCHESTRATOR                                   │  │
│  │                   (Semantic Kernel Process)                           │  │
│  └──────────────────────────────────┬───────────────────────────────────┘  │
│                                     │                                       │
│                                     ▼                                       │
│                          ┌────────────────────┐                            │
│                          │   OPPORTUNITY      │                            │
│                          │   CAPTURE AGENT    │                            │
│                          │                    │                            │
│                          │ • Parse request    │                            │
│                          │ • Validate data    │                            │
│                          │ • Match client     │                            │
│                          │ • Enrich context   │                            │
│                          └─────────┬──────────┘                            │
│                                    │                                        │
│                                    ▼                                        │
│                          ┌────────────────────┐                            │
│                          │   SALES ENTRY      │                            │
│                          │   AGENT            │                            │
│                          │                    │                            │
│                          │ • Strategic fit    │                            │
│                          │ • Capacity check   │                            │
│                          │ • Bid analysis     │                            │
│                          │ • Recommendation   │                            │
│                          └─────────┬──────────┘                            │
│                                    │                                        │
│                          ┌─────────▼──────────┐                            │
│                          │   ╔══════════════╗ │                            │
│                          │   ║  HITL GATE 1 ║ │                            │
│                          │   ║  Bid/No-Bid  ║ │                            │
│                          │   ╚══════╤═══════╝ │                            │
│                          └──────────┼─────────┘                            │
│                                     │                                       │
│                    ┌────────────────┴────────────────┐                     │
│                    ▼                                 ▼                      │
│             ┌────────────┐                   ┌────────────┐                │
│             │  APPROVED  │                   │  DECLINED  │                │
│             │  (Bid)     │                   │  (No-Bid)  │                │
│             └─────┬──────┘                   └────────────┘                │
│                   │                                 ▲                       │
│                   ▼                                 │                       │
│          ┌────────────────────┐                    │                       │
│          │   CONFLICTS        │                    │                       │
│          │   AGENT            │                    │                       │
│          │                    │                    │                       │
│          │ • Search entities  │                    │                       │
│          │ • Map relationships│                    │                       │
│          │ • Check independence│                   │                       │
│          │ • Generate memo    │                    │                       │
│          └─────────┬──────────┘                    │                       │
│                    │                               │                       │
│       ┌────────────┴────────────┐                 │                       │
│       ▼                         ▼                 │                       │
│ ┌───────────┐         ┌─────────────────┐        │                       │
│ │  CLEAR    │         │ CONFLICT FOUND  │        │                       │
│ └─────┬─────┘         └────────┬────────┘        │                       │
│       │                        │                  │                       │
│       │               ┌────────▼────────┐        │                       │
│       │               │ ╔══════════════╗│        │                       │
│       │               │ ║ HITL GATE 2  ║│        │                       │
│       │               │ ║ Resolution   ║│        │                       │
│       │               │ ╚══════╤═══════╝│        │                       │
│       │               └────────┼────────┘        │                       │
│       │                        │                  │                       │
│       │           ┌────────────┴──────────┐      │                       │
│       │           ▼                       ▼      │                       │
│       │    ┌────────────┐          ┌─────────────┐                       │
│       │    │  RESOLVED  │          │  BLOCKED   │───────────────────────┘ │
│       │    └─────┬──────┘          └─────────────┘                        │
│       │          │                                                        │
│       └────┬─────┘                                                        │
│            │                                                              │
│            ▼                                                              │
│   ┌────────────────────┐                                                  │
│   │   RISK             │                                                  │
│   │   AGENT            │                                                  │
│   │                    │                                                  │
│   │ • Calculate score  │                                                  │
│   │ • Detect triggers  │                                                  │
│   │ • Determine route  │                                                  │
│   │ • Generate memo    │                                                  │
│   └─────────┬──────────┘                                                  │
│             │                                                             │
│    ┌────────┴────────┬─────────────────┐                                 │
│    ▼                 ▼                 ▼                                  │
│ ┌───────┐      ┌──────────┐     ┌──────────┐                             │
│ │ LOW   │      │ MEDIUM   │     │  HIGH    │                             │
│ │       │      │          │     │          │                             │
│ │ Auto  │      │ ┌────────┴─┐   │ ┌────────┴──┐                          │
│ │Approve│      │ │HITL GATE │   │ │HITL GATE  │                          │
│ └───┬───┘      │ │3: Risk   │   │ │3+: Risk + │                          │
│     │          │ │Partner   │   │ │QRMP       │                          │
│     │          │ └────┬─────┘   │ └─────┬─────┘                          │
│     │          │      │         │       │                                 │
│     │          └──────┴─────────┴───────┘                                │
│     │                       │                                             │
│     └───────────────────────┴───────────────────┐                        │
│                                                 ▼                         │
│                                    ┌─────────────────────┐               │
│                                    │  PHASE 1 COMPLETE   │               │
│                                    │    → Phase 2        │               │
│                                    └─────────────────────┘               │
│                                                                           │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## Multi-Agent Architecture

### Design Principles

1. **Specialised agents** — Each agent has a focused responsibility and defined tools
2. **Semantic Kernel orchestration** — Central kernel coordinates agent interactions and workflow state
3. **Shared memory** — Agents access common context through kernel's memory/state
4. **Human-in-the-loop native** — Approval gates are first-class workflow steps, not afterthoughts
5. **Event-driven** — Agents respond to workflow events; state persists between interactions

### Agent Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         SEMANTIC KERNEL ORCHESTRATOR                        │
│                     (Workflow State + Agent Coordination)                   │
│                                                                             │
│                    ┌─────────────────────────────────┐                      │
│                    │      PROCESS PLUGIN             │                      │
│                    │  • State machine                │                      │
│                    │  • Agent dispatch               │                      │
│                    │  • HITL gate control            │                      │
│                    │  • Event routing                │                      │
│                    └───────────────┬─────────────────┘                      │
│                                    │                                        │
│         ┌──────────────────────────┼──────────────────────────┐            │
│         │                          │                          │            │
│         ▼                          ▼                          ▼            │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐            │
│  │  OPPORTUNITY    │  │   SALES ENTRY   │  │   CONFLICTS     │            │
│  │  CAPTURE AGENT  │  │   AGENT         │  │   AGENT         │            │
│  │                 │  │                 │  │                 │            │
│  │ • Parse request │  │ • Strategic fit │  │ • Search clients│            │
│  │ • Validate data │  │ • Capacity chk  │  │ • Entity match  │            │
│  │ • Client lookup │  │ • Bid analysis  │  │ • Analyse rel.  │            │
│  │ • Enrich context│  │ • Recommendation│  │ • Generate memo │            │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘            │
│           │                    │                    │                      │
│           │                    │                    │                      │
│           │           ┌────────┴────────┐          │                      │
│           │           │                 │          │                      │
│           │           ▼                 ▼          │                      │
│           │  ┌─────────────────┐                   │                      │
│           │  │   RISK          │                   │                      │
│           │  │   AGENT         │◀──────────────────┘                      │
│           │  │                 │                                          │
│           │  │ • Score risk    │                                          │
│           │  │ • Flag triggers │                                          │
│           │  │ • Route approval│                                          │
│           │  │ • Generate memo │                                          │
│           │  └────────┬────────┘                                          │
│           │           │                                                    │
│           └───────────┴───────────────────────────────────────┐           │
│                                                               │           │
│                    ┌──────────────────────────────────────────▼──┐        │
│                    │           SHARED PLUGINS                     │        │
│                    │  (Agents access via Orchestrator only)       │        │
│                    │                                              │        │
│                    │ • ClientPlugin      - Client lookup/history  │        │
│                    │ • PersonnelPlugin   - Staff lookup/capacity  │        │
│                    │ • NotificationPlugin - Teams proactive msg   │        │
│                    │ • AuditPlugin       - Decision logging       │        │
│                    │ • ApprovalPlugin    - HITL gate management   │        │
│                    └──────────────────────────────────────────────┘        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

Communication Pattern:
━━━━━━━━━━━━━━━━━━━━━
• Agents NEVER communicate directly with each other
• All agent invocations go through the Orchestrator
• Orchestrator maintains single source of truth for workflow state
• Shared plugins provide common capabilities to all agents
```

---

## Agent Specifications

### Agent 1: Opportunity Capture Agent

**Purpose:** Receive and validate new opportunity submissions, enrich with existing client data, prepare structured opportunity record.

| Capability | Description |
|------------|-------------|
| Request parsing | Extract opportunity details from user input |
| Data validation | Check required fields, flag incomplete submissions |
| Client matching | Fuzzy match prospect against existing client database |
| Context enrichment | Pull in relationship history, prior engagements, key contacts |
| Record creation | Create structured opportunity record in Cosmos DB |

**Tools:**
- `parse_opportunity_request` — Structure unstructured input into opportunity schema
- `validate_opportunity_data` — Check completeness against service line requirements
- `match_client` — Fuzzy search existing clients by name/identifiers
- `get_client_context` — Retrieve relationship history, revenue, key contacts
- `create_opportunity_record` — Persist to Cosmos DB

**Output:** Validated opportunity record ready for Sales Entry analysis

**Hands off to:** Sales Entry Agent (via Orchestrator)

---

### Agent 2: Sales Entry Agent

**Purpose:** Analyse opportunity for strategic fit, assess capacity, evaluate competitive position, generate bid/no-bid recommendation.

| Capability | Description |
|------------|-------------|
| Strategic fit | Assess alignment with firm strategy, target sectors, growth areas |
| Capacity check | Evaluate service line pipeline, partner availability, skill match |
| Competitive analysis | Consider incumbent, win probability, pricing pressure |
| Bid analysis | Weigh factors and generate recommendation with reasoning |
| Recommendation | Produce structured bid/no-bid recommendation |

**Tools:**
- `assess_strategic_fit` — Score opportunity against strategic priorities
- `check_service_line_capacity` — Query current pipeline and utilisation
- `get_partner_availability` — Check potential leads' current commitments
- `analyse_competitive_position` — Evaluate win probability factors
- `generate_bid_recommendation` — Produce recommendation with reasoning

**Output:** Bid/No-Bid recommendation with supporting analysis

**Triggers HITL Gate 1:** Bid/No-Bid decision by Pursuit Lead / Service Line Partner

**Hands off to:** Conflicts Agent (via Orchestrator) — if bid approved

---

### Agent 3: Conflicts Agent

**Purpose:** Search for conflicts of interest across client relationships, related entities, and personnel connections.

| Capability | Description |
|------------|-------------|
| Entity search | Search client database for matching/related entities |
| Relationship mapping | Identify connections (parent/subsidiary, JV, key personnel) |
| Independence check | For audit, apply independence rules |
| Conflict analysis | Assess severity, determine if manageable |
| Memo generation | Produce structured conflict memo for review |

**Tools:**
- `search_conflicts_db` — Semantic search over client/entity database
- `get_entity_relationships` — Retrieve corporate structure, related parties
- `get_independence_rules` — Fetch applicable rules by service line
- `check_personnel_connections` — Find staff links to prospect (former employment, etc.)
- `generate_conflict_memo` — Produce structured memo

**Output:** Conflict assessment (Clear / Potential Conflict with memo)

**Triggers HITL Gate 2:** Conflict resolution by Independence Partner / Ethics Partner (conditional — only if conflicts found)

**Hands off to:** Risk Agent (via Orchestrator) — if cleared or resolved

---

### Agent 4: Risk Agent

**Purpose:** Assess engagement risk based on client factors, service complexity, reputational considerations, and regulatory exposure.

| Capability | Description |
|------------|-------------|
| Risk scoring | Calculate risk score from multiple weighted factors |
| Trigger detection | Identify specific risk triggers requiring escalation |
| Policy lookup | Retrieve relevant risk policies and thresholds |
| Approval routing | Determine required approvers based on risk level |
| Memo generation | Produce risk assessment memo |

**Tools:**
- `calculate_risk_score` — Apply scoring model to opportunity data
- `detect_risk_triggers` — Check for specific high-risk indicators (PEP, sanctions, etc.)
- `get_risk_policies` — RAG over risk policy documents
- `determine_approval_route` — Map risk tier to required approvers
- `generate_risk_memo` — Produce structured memo

**Output:** Risk assessment with tier (Low/Medium/High) and approval routing

**Triggers HITL Gate 3:** 
- Low risk → Auto-approve, no human gate
- Medium risk → Risk Partner approval
- High risk → Risk Partner + QRMP approval

**Hands off to:** Phase 1 Complete (via Orchestrator)

---

## Semantic Kernel Architecture

### Kernel Configuration

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           SEMANTIC KERNEL                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        KERNEL SERVICES                               │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                      │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │   │
│  │  │ AI Service   │  │ Memory       │  │ Plugins      │              │   │
│  │  │              │  │              │  │              │              │   │
│  │  │ Azure OpenAI │  │ Cosmos DB /  │  │ Native +     │              │   │
│  │  │ GPT-4o / 5   │  │ Redis        │  │ Semantic     │              │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘              │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         AGENTS (SK Agents)                           │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                      │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │   │
│  │  │ Intake       │  │ Conflicts    │  │ Risk         │              │   │
│  │  │ Agent        │  │ Agent        │  │ Agent        │              │   │
│  │  │              │  │              │  │              │   (Phase 2+) │   │
│  │  │ Instructions │  │ Instructions │  │ Instructions │ ┌──────────┐ │   │
│  │  │ + Tools      │  │ + Tools      │  │ + Tools      │ │ Resource │ │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │ Agent    │ │   │
│  │                                                        └──────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      WORKFLOW ORCHESTRATION                          │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                      │   │
│  │  ┌──────────────────────────────────────────────────────────────┐   │   │
│  │  │                    PROCESS PLUGIN                             │   │   │
│  │  │                                                               │   │   │
│  │  │  • Workflow state machine                                     │   │   │
│  │  │  • Agent handoff logic                                        │   │   │
│  │  │  • HITL gate management                                       │   │   │
│  │  │  • Event handling                                             │   │   │
│  │  │                                                               │   │   │
│  │  └──────────────────────────────────────────────────────────────┘   │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Workflow State Machine

```
States:
  INTAKE
  ├─ DRAFT                    → Initial opportunity capture in progress
  ├─ VALIDATED                → Opportunity Capture Agent complete
  
  SALES_ENTRY
  ├─ ANALYSING                → Sales Entry Agent processing
  ├─ PENDING_BID_DECISION     → Awaiting HITL Gate 1
  ├─ BID_APPROVED             → Approved to pursue
  ├─ BID_DECLINED             → No-bid decision (terminal)
  
  CONFLICTS
  ├─ CONFLICT_CHECK           → Conflicts Agent processing
  ├─ CONFLICT_CLEAR           → No conflicts found
  ├─ PENDING_CONFLICT_REVIEW  → Awaiting HITL Gate 2
  ├─ CONFLICT_RESOLVED        → Conflicts resolved with conditions
  ├─ CONFLICT_BLOCKED         → Unresolvable conflict (terminal)
  
  RISK
  ├─ RISK_ASSESSMENT          → Risk Agent processing
  ├─ RISK_LOW_AUTO            → Low risk, auto-approved
  ├─ PENDING_RISK_APPROVAL    → Awaiting HITL Gate 3 (Medium/High)
  ├─ RISK_APPROVED            → Risk approval granted
  ├─ RISK_DECLINED            → Risk too high (terminal)
  
  COMPLETE
  └─ PHASE1_COMPLETE          → Ready for Phase 2

Transitions (all via Orchestrator):
  
  # Intake → Sales Entry
  DRAFT → VALIDATED                         [Opportunity Capture Agent completes]
  VALIDATED → ANALYSING                     [Orchestrator dispatches Sales Entry Agent]
  
  # Sales Entry → HITL Gate 1
  ANALYSING → PENDING_BID_DECISION          [Sales Entry Agent completes]
  PENDING_BID_DECISION → BID_APPROVED       [Human approves bid]
  PENDING_BID_DECISION → BID_DECLINED       [Human declines bid]
  
  # Bid Approved → Conflicts
  BID_APPROVED → CONFLICT_CHECK             [Orchestrator dispatches Conflicts Agent]
  CONFLICT_CHECK → CONFLICT_CLEAR           [No conflicts found]
  CONFLICT_CHECK → PENDING_CONFLICT_REVIEW  [Conflicts found, needs human review]
  
  # HITL Gate 2 (conditional)
  PENDING_CONFLICT_REVIEW → CONFLICT_RESOLVED  [Human resolves with conditions]
  PENDING_CONFLICT_REVIEW → CONFLICT_BLOCKED   [Human blocks - unresolvable]
  
  # Conflicts Clear → Risk
  CONFLICT_CLEAR → RISK_ASSESSMENT          [Orchestrator dispatches Risk Agent]
  CONFLICT_RESOLVED → RISK_ASSESSMENT       [Orchestrator dispatches Risk Agent]
  
  # Risk Assessment outcomes
  RISK_ASSESSMENT → RISK_LOW_AUTO           [Low risk - auto approve]
  RISK_ASSESSMENT → PENDING_RISK_APPROVAL   [Medium/High risk - needs human]
  
  # HITL Gate 3
  PENDING_RISK_APPROVAL → RISK_APPROVED     [Human approves]
  PENDING_RISK_APPROVAL → RISK_DECLINED     [Human declines]
  
  # Terminal states → Phase 1 Complete
  RISK_LOW_AUTO → PHASE1_COMPLETE           [Orchestrator finalises]
  RISK_APPROVED → PHASE1_COMPLETE           [Orchestrator finalises]
```

### State Persistence (Cosmos DB)

```json
{
  "id": "OPP-2024-00123",
  "partitionKey": "opportunities",
  "state": "PENDING_BID_DECISION",
  "stateHistory": [
    { "state": "DRAFT", "timestamp": "2024-12-24T10:00:00Z", "agent": null },
    { "state": "VALIDATED", "timestamp": "2024-12-24T10:00:15Z", "agent": "OpportunityCaptureAgent" },
    { "state": "ANALYSING", "timestamp": "2024-12-24T10:00:16Z", "agent": "SalesEntryAgent" },
    { "state": "PENDING_BID_DECISION", "timestamp": "2024-12-24T10:00:45Z", "agent": "SalesEntryAgent" }
  ],
  "opportunity": { /* opportunity data */ },
  "agentOutputs": {
    "opportunityCapture": { /* validation results, enrichment */ },
    "salesEntry": { /* bid recommendation, analysis */ }
  },
  "pendingApproval": {
    "gate": "BID_DECISION",
    "assignedTo": ["user-id-1"],
    "sentAt": "2024-12-24T10:00:46Z",
    "messageId": "teams-message-id",
    "expiresAt": "2024-12-25T10:00:46Z"
  },
  "decisions": [],
  "createdAt": "2024-12-24T10:00:00Z",
  "updatedAt": "2024-12-24T10:00:46Z",
  "_etag": "..."
}
```

---

## Microsoft Technology Stack

### Core Platform

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Agent Orchestration** | Semantic Kernel (.NET) | Multi-agent coordination, workflow, plugins |
| **Agent Hosting** | Azure AI Foundry | Agent deployment, model management |
| **LLM** | Azure OpenAI (GPT-4o / GPT-5) | Reasoning, analysis, memo generation |
| **Frontend** | Teams Toolkit + SDK | Custom Teams app, Adaptive Cards |
| **API Layer** | Azure Functions / App Service | REST APIs for Teams → Kernel |

### Data & Integration

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Workflow State** | Cosmos DB | Durable workflow state, opportunity records, audit trail |
| **Vector Search** | Azure AI Search | Semantic search over clients, policies |
| **Structured Data** | Dataverse / SQL | Client master, personnel, rules |
| **Caching** | Redis | Session state, agent memory |
| **Proactive Messaging** | Microsoft Graph + Bot Framework | Teams notifications, Adaptive Cards |

### Security & Operations

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Identity** | Microsoft Entra ID | SSO, RBAC, conditional access |
| **Secrets** | Azure Key Vault | API keys, connection strings |
| **Monitoring** | Azure Monitor + App Insights | Telemetry, agent tracing |
| **Audit** | Cosmos DB + Log Analytics | Decision audit trail |

---

## Teams SDK Frontend

### Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              TEAMS CLIENT                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     TEAMS CUSTOM APP                                 │   │
│  │                  (Teams Toolkit + React)                             │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                      │   │
│  │  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐        │   │
│  │  │ Opportunity    │  │ Workflow       │  │ Approvals      │        │   │
│  │  │ Capture Tab    │  │ Dashboard Tab  │  │ Tab            │        │   │
│  │  └────────────────┘  └────────────────┘  └────────────────┘        │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────┐    │   │
│  │  │                    MESSAGE EXTENSION                        │    │   │
│  │  │           Quick opportunity lookup / status check           │    │   │
│  │  └────────────────────────────────────────────────────────────┘    │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────┐    │   │
│  │  │                    ADAPTIVE CARDS                           │    │   │
│  │  │         HITL Approvals, Status Updates, Notifications       │    │   │
│  │  └────────────────────────────────────────────────────────────┘    │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         API LAYER                                    │   │
│  │                   (Azure Functions / App Service)                    │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                      │   │
│  │  POST /opportunities          → Create new opportunity              │   │
│  │  GET  /opportunities/{id}     → Get opportunity status              │   │
│  │  POST /opportunities/{id}/bid → Submit bid decision                 │   │
│  │  POST /approvals/{id}/respond → Handle HITL response                │   │
│  │  GET  /dashboard              → Get user's pipeline                 │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      SEMANTIC KERNEL                                 │   │
│  │                   (Agent Orchestration)                              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Key User Experiences

| Experience | Implementation | Description |
|------------|----------------|-------------|
| **New Opportunity** | Tab with form | Guided intake with client lookup, service line selection |
| **Pipeline Dashboard** | Tab with list/kanban | View all opportunities by stage, filter by service line |
| **Approval Request** | Adaptive Card in chat | Rich card with context, approve/reject/request info buttons |
| **Status Notification** | Adaptive Card | Proactive updates when workflow progresses |
| **Quick Lookup** | Message Extension | Search opportunities from any Teams conversation |

---

## Human-in-the-Loop Design

### Implementation: Custom Proactive Messaging

HITL gates are implemented using **Teams SDK proactive messaging** from Semantic Kernel, providing full control and a single codebase without Power Platform dependencies.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    HITL PROACTIVE MESSAGING FLOW                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐                                                       │
│  │  Agent          │                                                       │
│  │  completes      │                                                       │
│  │  processing     │                                                       │
│  └────────┬────────┘                                                       │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐    │
│  │  Orchestrator   │─────▶│ ApprovalPlugin  │─────▶│ NotificationPlugin│   │
│  │  triggers HITL  │      │                 │      │                 │    │
│  │  gate           │      │ • Create record │      │ • Build Adaptive│    │
│  └─────────────────┘      │ • Assign approver│     │   Card          │    │
│                           │ • Set expiry    │      │ • Send proactive│    │
│                           └─────────────────┘      │   message       │    │
│                                                    └────────┬────────┘    │
│                                                             │              │
│                                                             ▼              │
│                                                    ┌─────────────────┐    │
│                                                    │  Teams Client   │    │
│                                                    │  (Approver)     │    │
│                                                    │                 │    │
│                                                    │  Adaptive Card: │    │
│                                                    │  • Context      │    │
│                                                    │  • Actions      │    │
│                                                    │  • Deep link    │    │
│                                                    └────────┬────────┘    │
│                                                             │              │
│                    User clicks action button                │              │
│                                                             ▼              │
│  ┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐    │
│  │  Orchestrator   │◀─────│  API Layer      │◀─────│  Card Action    │    │
│  │  resumes        │      │  (Azure Func)   │      │  Callback       │    │
│  │  workflow       │      │                 │      │                 │    │
│  └─────────────────┘      │ • Validate user │      │ • POST /approve │    │
│                           │ • Update state  │      │ • Decision JSON │    │
│                           │ • Trigger next  │      │                 │    │
│                           └─────────────────┘      └─────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Approval Plugin Responsibilities

| Function | Description |
|----------|-------------|
| `CreateApprovalRequest` | Create approval record in Cosmos DB with assignees, expiry |
| `GetApproverForGate` | Determine approver(s) based on gate type, service line, risk tier |
| `RecordDecision` | Persist decision with timestamp, user, notes, conditions |
| `CheckExpiry` | Handle SLA breaches, escalate if needed |
| `GetPendingApprovals` | Query approvals for dashboard/reporting |

### Notification Plugin Responsibilities

| Function | Description |
|----------|-------------|
| `SendApprovalCard` | Build and send Adaptive Card to approver via Teams proactive messaging |
| `SendStatusUpdate` | Notify requestor of workflow progress |
| `SendReminder` | Chase pending approvals approaching SLA |
| `UpdateCard` | Refresh card to show decision recorded (prevent double-submit) |

### Gate 1: Bid/No-Bid Decision

| Attribute | Detail |
|-----------|--------|
| **Trigger** | Sales Entry Agent completes bid recommendation |
| **Approvers** | Pursuit Lead or Service Line Partner (determined by service line) |
| **Decision Options** | Bid / No-Bid / Request More Info |
| **Information Provided** | Opportunity summary, strategic fit score, capacity assessment, recommendation |
| **SLA** | 24 hours |
| **Escalation** | Service Line Lead if not actioned |

### Gate 2: Conflict Resolution

| Attribute | Detail |
|-----------|--------|
| **Trigger** | Conflicts Agent identifies potential conflict |
| **Approvers** | Independence Partner or Ethics Partner |
| **Decision Options** | Clear / Approve with Conditions / Block |
| **Information Provided** | Conflict memo, affected relationships, precedent decisions, independence rules |
| **SLA** | 48 hours |
| **Escalation** | Ethics Committee if not actioned |

### Gate 3: Risk Approval

| Attribute | Detail |
|-----------|--------|
| **Trigger** | Risk Agent scores opportunity as Medium or High |
| **Approvers** | Risk Partner (Medium), Risk Partner + QRMP (High) |
| **Decision Options** | Approve / Approve with Conditions / Decline |
| **Information Provided** | Risk memo, score breakdown, specific triggers, mitigation suggestions |
| **SLA** | 48 hours (Medium), 72 hours (High) |
| **Escalation** | Managing Partner if not actioned |

### Adaptive Card Structure

```json
{
  "type": "AdaptiveCard",
  "version": "1.5",
  "body": [
    {
      "type": "Container",
      "style": "emphasis",
      "items": [
        { "type": "TextBlock", "text": "🔔 Approval Required: Bid Decision", "weight": "bolder", "size": "large" }
      ]
    },
    {
      "type": "FactSet",
      "facts": [
        { "title": "Opportunity", "value": "${opportunityName}" },
        { "title": "Client", "value": "${clientName}" },
        { "title": "Service Line", "value": "${serviceLine}" },
        { "title": "Estimated Value", "value": "${estimatedValue}" },
        { "title": "Recommendation", "value": "${recommendation}" }
      ]
    },
    {
      "type": "TextBlock",
      "text": "${summaryText}",
      "wrap": true
    },
    {
      "type": "ActionSet",
      "actions": [
        { "type": "Action.Submit", "title": "✅ Approve Bid", "style": "positive", "data": { "action": "approve", "opportunityId": "${id}" } },
        { "type": "Action.Submit", "title": "❌ No Bid", "style": "destructive", "data": { "action": "decline", "opportunityId": "${id}" } },
        { "type": "Action.Submit", "title": "ℹ️ Request Info", "data": { "action": "requestInfo", "opportunityId": "${id}" } },
        { "type": "Action.OpenUrl", "title": "View Details", "url": "${deepLink}" }
      ]
    }
  ]
}
```

---

## Phase 1 Deliverables

| # | Deliverable | Description |
|---|-------------|-------------|
| 1 | **Semantic Kernel solution** | .NET solution with kernel config, process plugin, shared plugins |
| 2 | **Agent definitions** | Instructions + tools for 4 agents: Opportunity Capture, Sales Entry, Conflicts, Risk |
| 3 | **Process plugin** | State machine, orchestrator logic, HITL gate management |
| 4 | **Shared plugins** | Client, Personnel, Notification, Approval, Audit plugins |
| 5 | **API layer** | Azure Functions exposing endpoints for Teams |
| 6 | **Teams app** | Tabs, Adaptive Cards for HITL, message extension |
| 7 | **Test data** | Opportunities, clients, personnel, rules, scenarios |
| 8 | **Infrastructure** | Bicep/Terraform for Azure resources |

---

## Success Criteria

| Metric | Target | Measurement |
|--------|--------|-------------|
| End-to-end workflow completion | < 5 minutes (excluding human wait time) | Time from submission to Phase 1 complete |
| Agent handoff accuracy | 100% | Correct next agent invoked via orchestrator |
| HITL card delivery | < 10 seconds | Time from gate trigger to Teams notification |
| Conflict detection recall | > 95% | Known conflicts identified in test scenarios |
| Risk scoring consistency | < 5% variance | Repeated runs on same input |
| State persistence reliability | 100% | No lost state across agent handoffs |
| Proactive message delivery | > 99% | Cards successfully delivered to approvers |

---

## Next Steps

1. ✅ ~~Validate architecture approach~~ — Confirmed
2. Define detailed agent specifications (instructions, tools, prompts)
3. Create test data set (opportunities, clients, rules)
4. Build Semantic Kernel proof-of-concept with one agent
5. Extend to multi-agent workflow
6. Develop Teams app shell
