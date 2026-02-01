# Engagement Intake Agent System

A multi-agent system for professional services engagement intake, built on Microsoft's AI platform using **Semantic Kernel** to orchestrate specialized AI agents deployed as **Azure Functions**.

## Overview

This POC demonstrates an automated workflow for processing new business opportunities through:
- **Opportunity Capture Agent** - Parse and validate opportunity submissions
- **Sales Entry Agent** - Assess strategic fit and generate bid recommendations
- **Conflicts Agent** - Check for conflicts of interest
- **Risk Agent** - Evaluate and score engagement risk

The system includes human-in-the-loop (HITL) approval gates for bid decisions, conflict resolution, and risk approval.

## Architecture

```
                    Azure Functions (Python 3.11)
                           │
                    ┌──────┴──────┐
                    │ Orchestrator │
                    └──────┬──────┘
           ┌───────────────┼───────────────┐
           │               │               │
    ┌──────┴──────┐ ┌──────┴──────┐ ┌──────┴──────┐
    │  Capture    │ │   Sales     │ │  Conflicts  │
    │   Agent     │ │   Agent     │ │   Agent     │
    └─────────────┘ └─────────────┘ └─────────────┘
                           │
                    ┌──────┴──────┐
                    │    Risk     │
                    │    Agent    │
                    └─────────────┘
                           │
           ┌───────────────┼───────────────┐
           │               │               │
      Azure OpenAI    Cosmos DB       Azure SQL
        (GPT-4o)      (Workflow)    (Master Data)
```

## Quick Start

### Prerequisites

- Python 3.11+
- Azure CLI
- Azure Functions Core Tools v4
- Azure subscription with access to:
  - Azure OpenAI Service
  - Azure Cosmos DB
  - Azure SQL Database (optional, for production)

### Local Development

1. Clone the repository:
```bash
cd Engagement-intake-agent/engagement-intake-func
```

2. Create a virtual environment:
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create `local.settings.json` from template:
```bash
cp local.settings.template.json local.settings.json
# Edit local.settings.json with your Azure credentials
```

5. Run locally:
```bash
func start
```

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/opportunities` | Create new opportunity |
| GET | `/api/opportunities/{id}` | Get opportunity status |
| POST | `/api/opportunities/{id}/decision` | Submit HITL decision |
| GET | `/api/health` | Health check |

### Example Request

```bash
curl -X POST http://localhost:7071/api/opportunities \
  -H "Content-Type: application/json" \
  -d '{
    "input": "Prospect Name: Acme Corp\nService Line: Consulting\nEngagement Type: Strategy\nDescription: Digital transformation project\nEstimated Value: £250,000\nKey Contact: John Smith"
  }'
```

## Project Structure

```
Engagement-intake-agent/
├── engagement-intake-func/     # Main Azure Functions implementation
│   ├── function_app.py         # HTTP triggers
│   ├── src/
│   │   ├── orchestrator.py     # Workflow state machine
│   │   ├── agents/             # AI agent definitions
│   │   ├── models/             # Data models
│   │   ├── plugins/            # Semantic Kernel plugins
│   │   └── services/           # Cosmos DB, Client services
│   ├── requirements.txt
│   ├── local.settings.template.json
│   └── deployment_guide.md
├── Docs/                       # Additional documentation
│   ├── engagement_intake_concept.md
│   ├── database_design.md
│   └── deployment_guide.md
├── cosmosdbsetup.ps1           # Cosmos DB setup script
└── README.md
```

## Workflow States

The orchestrator manages the following workflow states:

1. **DRAFT** → **VALIDATED** (Opportunity Capture Agent)
2. **ANALYSING** → **PENDING_BID_DECISION** (Sales Entry Agent)
3. **BID_APPROVED** → **CONFLICT_CHECK** (Conflicts Agent)
4. **RISK_ASSESSMENT** → **PHASE1_COMPLETE** (Risk Agent)

HITL gates pause the workflow for human approval at key decision points.

## Configuration

Required environment variables:

| Variable | Description |
|----------|-------------|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint URL |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI API key |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Model deployment name (e.g., gpt-4o) |
| `COSMOS_CONNECTION_STRING` | Cosmos DB connection string (optional) |

## Deployment

See [deployment_guide.md](engagement-intake-func/deployment_guide.md) for detailed Azure deployment instructions including:
- Azure resource provisioning
- Database schema setup
- Key Vault configuration
- Function App deployment

## Technology Stack

- **Orchestration**: Semantic Kernel (Python)
- **Hosting**: Azure Functions
- **AI Models**: Azure OpenAI (GPT-4o)
- **Workflow State**: Azure Cosmos DB
- **Master Data**: Azure SQL Database

## License

MIT
