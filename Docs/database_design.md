# Engagement Intake System — Database Design

## Overview

The system uses two database layers:

| Database | Technology | Purpose |
|----------|------------|---------|
| **Operational Database** | Azure SQL / Dataverse | Master data: clients, personnel, rules, reference data |
| **Orchestration Database** | Cosmos DB | Workflow state, opportunity records, agent outputs, approvals, audit trail |

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DATA ARCHITECTURE                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    OPERATIONAL DATABASE                              │   │
│  │                    (Azure SQL / Dataverse)                           │   │
│  │                                                                      │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │   │
│  │  │ Clients  │ │Personnel │ │ Service  │ │ Conflict │ │  Risk    │  │   │
│  │  │          │ │          │ │  Lines   │ │  Rules   │ │ Triggers │  │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘  │   │
│  │                                                                      │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐                            │   │
│  │  │ Entity   │ │  Risk    │ │ Sectors  │                            │   │
│  │  │Relations │ │Thresholds│ │          │                            │   │
│  │  └──────────┘ └──────────┘ └──────────┘                            │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    │ Read by Agents                         │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                  ORCHESTRATION DATABASE                              │   │
│  │                       (Cosmos DB)                                    │   │
│  │                                                                      │   │
│  │  ┌───────────────────────────────────────────────────────────────┐  │   │
│  │  │                    opportunities                               │  │   │
│  │  │              (Main container - partitioned by state)           │  │   │
│  │  │                                                                │  │   │
│  │  │  • Opportunity data                                            │  │   │
│  │  │  • Workflow state + history                                    │  │   │
│  │  │  • Agent outputs (embedded)                                    │  │   │
│  │  │  • Pending approvals                                           │  │   │
│  │  │  • Decisions + audit trail                                     │  │   │
│  │  └───────────────────────────────────────────────────────────────┘  │   │
│  │                                                                      │   │
│  │  ┌───────────────────────────────────────────────────────────────┐  │   │
│  │  │                    workflow-events                             │  │   │
│  │  │           (Event log - partitioned by opportunityId)           │  │   │
│  │  └───────────────────────────────────────────────────────────────┘  │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Part 1: Operational Database (Azure SQL)

### Table: Clients

Master data for existing clients.

```sql
CREATE TABLE Clients (
    client_id           NVARCHAR(20) PRIMARY KEY,
    client_name         NVARCHAR(200) NOT NULL,
    client_type         NVARCHAR(50) NOT NULL,  -- Corporate, Private, Public Sector
    sector              NVARCHAR(100),
    relationship_tier   NVARCHAR(20),           -- Platinum, Gold, Silver, Bronze
    relationship_partner_id NVARCHAR(20),
    annual_revenue_gbp  DECIMAL(18,2),
    client_since        DATE,
    status              NVARCHAR(20) DEFAULT 'Active',
    services_provided   NVARCHAR(500),
    is_audit_client     BIT DEFAULT 0,
    is_listed           BIT DEFAULT 0,
    risk_rating         NVARCHAR(20) DEFAULT 'Standard',
    kyc_status          NVARCHAR(20),
    kyc_expiry          DATE,
    pep_flag            BIT DEFAULT 0,
    sanctions_flag      BIT DEFAULT 0,
    notes               NVARCHAR(MAX),
    created_at          DATETIME2 DEFAULT GETUTCDATE(),
    updated_at          DATETIME2 DEFAULT GETUTCDATE(),
    
    INDEX IX_Clients_Name NONCLUSTERED (client_name),
    INDEX IX_Clients_Sector NONCLUSTERED (sector),
    INDEX IX_Clients_Partner NONCLUSTERED (relationship_partner_id)
);
```

### Table: Personnel

Staff directory with roles and approval permissions.

```sql
CREATE TABLE Personnel (
    person_id           NVARCHAR(20) PRIMARY KEY,
    name                NVARCHAR(100) NOT NULL,
    email               NVARCHAR(200) NOT NULL UNIQUE,
    role                NVARCHAR(50) NOT NULL,
    grade               NVARCHAR(50) NOT NULL,
    service_line        NVARCHAR(50),
    specialisms         NVARCHAR(500),
    is_partner          BIT DEFAULT 0,
    can_approve_bid     BIT DEFAULT 0,
    can_approve_conflict BIT DEFAULT 0,
    can_approve_risk    BIT DEFAULT 0,
    is_qrmp             BIT DEFAULT 0,
    current_utilisation_pct INT,
    available_hours_next_90d INT,
    location            NVARCHAR(50),
    delegate_id         NVARCHAR(20),
    teams_user_id       NVARCHAR(100),         -- For proactive messaging
    entra_object_id     NVARCHAR(100),         -- Azure AD object ID
    created_at          DATETIME2 DEFAULT GETUTCDATE(),
    updated_at          DATETIME2 DEFAULT GETUTCDATE(),
    
    INDEX IX_Personnel_ServiceLine NONCLUSTERED (service_line),
    INDEX IX_Personnel_Approvers NONCLUSTERED (can_approve_bid, can_approve_conflict, can_approve_risk)
);
```

### Table: ServiceLines

Service line configuration.

```sql
CREATE TABLE ServiceLines (
    service_line_id     NVARCHAR(20) PRIMARY KEY,
    service_line_name   NVARCHAR(50) NOT NULL,
    engagement_types    NVARCHAR(500),
    independence_restricted BIT DEFAULT 0,
    default_approver_id NVARCHAR(20),
    min_value_for_partner_approval DECIMAL(18,2),
    typical_margin_pct  DECIMAL(5,2),
    strategic_priority  NVARCHAR(20),
    capacity_status     NVARCHAR(20)
);
```

### Table: ConflictRules

Rules engine for conflict detection.

```sql
CREATE TABLE ConflictRules (
    rule_id             NVARCHAR(20) PRIMARY KEY,
    rule_name           NVARCHAR(100) NOT NULL,
    service_line        NVARCHAR(50),           -- NULL = applies to all
    trigger_condition   NVARCHAR(500) NOT NULL,
    severity            NVARCHAR(20) NOT NULL,  -- High, Medium, Low
    action_required     NVARCHAR(500),
    can_be_waived       BIT DEFAULT 0,
    waiver_approver     NVARCHAR(50),
    description         NVARCHAR(MAX),
    is_active           BIT DEFAULT 1,
    created_at          DATETIME2 DEFAULT GETUTCDATE()
);
```

### Table: RiskTriggers

Risk scoring triggers.

```sql
CREATE TABLE RiskTriggers (
    trigger_id          NVARCHAR(20) PRIMARY KEY,
    trigger_name        NVARCHAR(100) NOT NULL,
    category            NVARCHAR(50) NOT NULL,  -- Client, Commercial, Operational
    detection_criteria  NVARCHAR(500) NOT NULL,
    risk_points         INT NOT NULL,
    auto_escalate       BIT DEFAULT 0,
    escalate_to         NVARCHAR(100),
    description         NVARCHAR(MAX),
    is_active           BIT DEFAULT 1
);
```

### Table: RiskThresholds

Risk tier definitions.

```sql
CREATE TABLE RiskThresholds (
    tier                NVARCHAR(20) PRIMARY KEY,
    min_score           INT NOT NULL,
    max_score           INT NOT NULL,
    approval_required   NVARCHAR(50),
    approvers           NVARCHAR(200),
    sla_hours           INT,
    description         NVARCHAR(200)
);
```

### Table: EntityRelationships

Relationships between entities (for conflict detection).

```sql
CREATE TABLE EntityRelationships (
    relationship_id     NVARCHAR(20) PRIMARY KEY,
    entity_1_name       NVARCHAR(200) NOT NULL,
    entity_1_id         NVARCHAR(20),           -- FK to Clients if exists
    entity_1_type       NVARCHAR(50),
    relationship_type   NVARCHAR(50) NOT NULL,  -- Parent of, Subsidiary of, JV Partner, Supplier, etc.
    entity_2_name       NVARCHAR(200) NOT NULL,
    entity_2_id         NVARCHAR(20),           -- FK to Clients if exists
    entity_2_type       NVARCHAR(50),
    is_active           BIT DEFAULT 1,
    notes               NVARCHAR(500),
    created_at          DATETIME2 DEFAULT GETUTCDATE(),
    
    INDEX IX_EntityRel_Entity1 NONCLUSTERED (entity_1_name),
    INDEX IX_EntityRel_Entity2 NONCLUSTERED (entity_2_name)
);
```

### Table: Sectors

Reference data for sectors with risk classifications.

```sql
CREATE TABLE Sectors (
    sector_id           NVARCHAR(20) PRIMARY KEY,
    sector_name         NVARCHAR(100) NOT NULL,
    is_high_risk        BIT DEFAULT 0,
    risk_notes          NVARCHAR(500),
    strategic_focus     BIT DEFAULT 0
);
```

---

## Part 2: Orchestration Database (Cosmos DB)

### Container: opportunities

**Partition Key:** `/partitionKey` (composite: state category + month)

This is the main container holding the full opportunity lifecycle.

#### Document Structure

```json
{
  "id": "OPP-2024-00123",
  "partitionKey": "ACTIVE_2024-12",
  
  // === OPPORTUNITY DATA ===
  "opportunity": {
    "prospectName": "Nexus Retail Ltd",
    "prospectType": "New",
    "serviceLine": "Tax",
    "engagementType": "Tax Advisory",
    "description": "Corporate tax restructuring advisory for UK retail chain",
    "estimatedValueGbp": 150000,
    "startDate": "2025-03-01",
    "durationMonths": 6,
    "keyContact": {
      "name": "Jane Smith",
      "title": "CFO",
      "email": "jane.smith@nexusretail.com"
    },
    "source": "Referral",
    "competitorIncumbent": "None",
    "urgency": "Standard",
    "partiesInvolved": ["Nexus Retail Ltd"],
    "requestorId": "PER-001",
    "requestorName": "Emma Richardson",
    "submittedAt": "2024-12-24T10:00:00Z"
  },
  
  // === WORKFLOW STATE ===
  "workflow": {
    "currentState": "PENDING_BID_DECISION",
    "previousState": "ANALYSING",
    "stateCategory": "ACTIVE",
    "enteredStateAt": "2024-12-24T10:00:45Z",
    "stateHistory": [
      {
        "state": "DRAFT",
        "enteredAt": "2024-12-24T10:00:00Z",
        "exitedAt": "2024-12-24T10:00:15Z",
        "agent": null,
        "trigger": "UserSubmission"
      },
      {
        "state": "VALIDATED",
        "enteredAt": "2024-12-24T10:00:15Z",
        "exitedAt": "2024-12-24T10:00:16Z",
        "agent": "OpportunityCaptureAgent",
        "trigger": "AgentComplete"
      },
      {
        "state": "ANALYSING",
        "enteredAt": "2024-12-24T10:00:16Z",
        "exitedAt": "2024-12-24T10:00:45Z",
        "agent": "SalesEntryAgent",
        "trigger": "OrchestratorDispatch"
      },
      {
        "state": "PENDING_BID_DECISION",
        "enteredAt": "2024-12-24T10:00:45Z",
        "exitedAt": null,
        "agent": "SalesEntryAgent",
        "trigger": "HITLGateTriggered"
      }
    ]
  },
  
  // === AGENT OUTPUTS ===
  "agentOutputs": {
    "opportunityCapture": {
      "completedAt": "2024-12-24T10:00:15Z",
      "agentVersion": "1.0.0",
      "validation": {
        "isValid": true,
        "missingFields": [],
        "warnings": []
      },
      "clientMatch": {
        "matchFound": false,
        "existingClientId": null,
        "confidence": null
      },
      "enrichment": {
        "sectorClassification": "Retail",
        "estimatedComplexity": "Standard"
      }
    },
    "salesEntry": {
      "completedAt": "2024-12-24T10:00:45Z",
      "agentVersion": "1.0.0",
      "strategicFitScore": 78,
      "strategicFitFactors": {
        "sectorAlignment": 80,
        "serviceLineGrowth": 85,
        "relationshipPotential": 70,
        "marginExpectation": 75
      },
      "capacityAssessment": {
        "hasCapacity": true,
        "utilizationImpact": "Low",
        "suggestedLead": "PER-001",
        "suggestedTeam": ["PER-008"]
      },
      "competitiveAssessment": {
        "winProbability": 70,
        "competitorThreat": "Low",
        "differentiators": ["Sector expertise", "Local presence"]
      },
      "recommendation": {
        "decision": "BID",
        "confidence": 85,
        "reasoning": "Strong strategic fit, available capacity, high win probability. Recommend pursuing.",
        "conditions": []
      }
    },
    "conflicts": null,
    "risk": null
  },
  
  // === PENDING APPROVAL ===
  "pendingApproval": {
    "gate": "BID_DECISION",
    "gateNumber": 1,
    "assignedTo": [
      {
        "personId": "PER-001",
        "name": "Emma Richardson",
        "email": "emma.richardson@firm.com",
        "teamsUserId": "teams-user-id-001"
      }
    ],
    "requestedAt": "2024-12-24T10:00:46Z",
    "expiresAt": "2024-12-25T10:00:46Z",
    "slaHours": 24,
    "reminderSentAt": null,
    "messageIds": {
      "teamsMessageId": "msg-123456",
      "conversationId": "conv-789"
    },
    "status": "PENDING"
  },
  
  // === DECISIONS (Audit Trail) ===
  "decisions": [],
  
  // === METADATA ===
  "createdAt": "2024-12-24T10:00:00Z",
  "updatedAt": "2024-12-24T10:00:46Z",
  "createdBy": "PER-001",
  "version": 4,
  "_etag": "\"00000000-0000-0000-0000-000000000000\""
}
```

#### After Workflow Completion (Example with Conflict)

```json
{
  "id": "OPP-2024-00130",
  "partitionKey": "COMPLETED_2024-12",
  
  "opportunity": {
    "prospectName": "Blackwood Properties Ltd",
    "serviceLine": "Advisory",
    "engagementType": "Transaction Services",
    "description": "Buy-side due diligence for shopping centre acquisition",
    "estimatedValueGbp": 275000
    // ... other fields
  },
  
  "workflow": {
    "currentState": "CONFLICT_BLOCKED",
    "previousState": "PENDING_CONFLICT_REVIEW",
    "stateCategory": "TERMINATED",
    "enteredStateAt": "2024-12-24T14:30:00Z",
    "stateHistory": [
      // ... full history
    ],
    "terminationReason": "Unresolvable conflict - acting for counterparty"
  },
  
  "agentOutputs": {
    "opportunityCapture": { /* ... */ },
    "salesEntry": { /* ... */ },
    "conflicts": {
      "completedAt": "2024-12-24T12:15:00Z",
      "agentVersion": "1.0.0",
      "searchesPerformed": [
        {
          "searchTerm": "Blackwood Properties Ltd",
          "matchesFound": 0
        },
        {
          "searchTerm": "Riverside Developments Plc",
          "matchesFound": 1,
          "matches": [
            {
              "clientId": "CLI-004",
              "clientName": "Riverside Developments Plc",
              "relationshipType": "Current Client",
              "activeMatters": ["Active vendor advisory on same transaction"],
              "relevance": "DIRECT_CONFLICT"
            }
          ]
        }
      ],
      "conflictsIdentified": [
        {
          "conflictId": "CONF-001",
          "ruleTriggered": "CR-005",
          "ruleName": "Counterparty to Active Transaction",
          "severity": "High",
          "parties": ["Blackwood Properties Ltd", "Riverside Developments Plc"],
          "description": "We are currently advising Riverside Developments Plc as vendor in the same transaction. Cannot act for buyer.",
          "canBeWaived": false
        }
      ],
      "recommendation": {
        "decision": "BLOCK",
        "reasoning": "Direct conflict under CR-005. We are advising the vendor (Riverside) in this transaction. Acting for buyer would be fundamentally conflicted. Cannot proceed."
      },
      "memo": {
        "generatedAt": "2024-12-24T12:15:00Z",
        "content": "/* Full memo content */"
      }
    },
    "risk": null
  },
  
  "pendingApproval": null,
  
  "decisions": [
    {
      "decisionId": "DEC-001",
      "gate": "BID_DECISION",
      "decidedBy": {
        "personId": "PER-002",
        "name": "James Crawford"
      },
      "decision": "APPROVE",
      "decidedAt": "2024-12-24T11:30:00Z",
      "conditions": [],
      "notes": "Strong opportunity, proceed to conflicts check"
    },
    {
      "decisionId": "DEC-002",
      "gate": "CONFLICT_RESOLUTION",
      "decidedBy": {
        "personId": "PER-011",
        "name": "Jennifer Adams"
      },
      "decision": "BLOCK",
      "decidedAt": "2024-12-24T14:30:00Z",
      "conditions": [],
      "notes": "Cannot proceed - we are advising vendor in this transaction. Fundamental conflict that cannot be waived."
    }
  ],
  
  "createdAt": "2024-12-24T10:00:00Z",
  "updatedAt": "2024-12-24T14:30:00Z",
  "completedAt": "2024-12-24T14:30:00Z"
}
```

### Container: workflow-events

**Partition Key:** `/opportunityId`

Append-only event log for detailed auditing and replay.

```json
{
  "id": "evt-uuid-001",
  "opportunityId": "OPP-2024-00123",
  "eventType": "StateTransition",
  "eventData": {
    "fromState": "ANALYSING",
    "toState": "PENDING_BID_DECISION",
    "trigger": "HITLGateTriggered",
    "agent": "SalesEntryAgent"
  },
  "timestamp": "2024-12-24T10:00:45Z",
  "correlationId": "corr-123",
  "userId": null,
  "agentId": "SalesEntryAgent"
}
```

#### Event Types

| Event Type | Description |
|------------|-------------|
| `OpportunityCreated` | New opportunity submitted |
| `StateTransition` | Workflow state changed |
| `AgentInvoked` | Agent started processing |
| `AgentCompleted` | Agent finished processing |
| `ApprovalRequested` | HITL gate triggered, approval sent |
| `ApprovalReceived` | Human decision recorded |
| `ReminderSent` | SLA reminder sent |
| `Escalated` | Approval escalated due to timeout |
| `WorkflowCompleted` | Reached terminal state |
| `WorkflowTerminated` | Blocked or declined |

---

## Cosmos DB Configuration

### Database Settings

```json
{
  "databaseId": "engagement-intake",
  "containers": [
    {
      "containerId": "opportunities",
      "partitionKey": "/partitionKey",
      "throughput": 400,
      "indexingPolicy": {
        "includedPaths": [
          { "path": "/opportunity/prospectName/?" },
          { "path": "/opportunity/serviceLine/?" },
          { "path": "/workflow/currentState/?" },
          { "path": "/workflow/stateCategory/?" },
          { "path": "/pendingApproval/assignedTo/[]/personId/?" },
          { "path": "/createdAt/?" },
          { "path": "/updatedAt/?" }
        ],
        "excludedPaths": [
          { "path": "/agentOutputs/*" },
          { "path": "/decisions/*/memo/*" }
        ]
      },
      "defaultTtl": -1,
      "conflictResolutionPolicy": {
        "mode": "LastWriterWins",
        "conflictResolutionPath": "/_ts"
      }
    },
    {
      "containerId": "workflow-events",
      "partitionKey": "/opportunityId",
      "throughput": 400,
      "indexingPolicy": {
        "includedPaths": [
          { "path": "/eventType/?" },
          { "path": "/timestamp/?" }
        ]
      },
      "defaultTtl": 7776000
    }
  ]
}
```

### Partition Key Strategy

**opportunities container:**
- Format: `{StateCategory}_{YYYY-MM}`
- Examples: `ACTIVE_2024-12`, `COMPLETED_2024-12`, `TERMINATED_2024-12`
- Rationale: Most queries are for active opportunities; completed ones are archived

**workflow-events container:**
- Format: `{opportunityId}`
- Rationale: Events always queried by opportunity

---

## Common Queries

### Get Active Opportunities for Dashboard

```sql
SELECT * FROM c 
WHERE c.workflow.stateCategory = 'ACTIVE'
ORDER BY c.updatedAt DESC
```

### Get Pending Approvals for User

```sql
SELECT * FROM c 
WHERE c.pendingApproval != null
AND ARRAY_CONTAINS(c.pendingApproval.assignedTo, {"personId": @personId}, true)
AND c.pendingApproval.status = 'PENDING'
```

### Get Opportunities by State

```sql
SELECT * FROM c 
WHERE c.workflow.currentState = @state
AND c.partitionKey LIKE 'ACTIVE_%'
```

### Get Workflow Events for Audit

```sql
SELECT * FROM c 
WHERE c.opportunityId = @opportunityId
ORDER BY c.timestamp ASC
```

---

## Data Access Patterns

### From Semantic Kernel Plugins

| Plugin | Database | Tables/Containers | Access Pattern |
|--------|----------|-------------------|----------------|
| **ClientPlugin** | SQL | Clients, EntityRelationships | Read |
| **PersonnelPlugin** | SQL | Personnel, ServiceLines | Read |
| **ConflictRulesPlugin** | SQL | ConflictRules | Read |
| **RiskRulesPlugin** | SQL | RiskTriggers, RiskThresholds | Read |
| **WorkflowPlugin** | Cosmos DB | opportunities | Read/Write |
| **AuditPlugin** | Cosmos DB | workflow-events | Write (append) |
| **ApprovalPlugin** | Cosmos DB | opportunities | Read/Write |

### Concurrency Control

- Cosmos DB uses ETags for optimistic concurrency
- All writes to `opportunities` must include `_etag` check
- Retry with exponential backoff on conflict (409)

```csharp
// Example: Update opportunity state
var response = await container.ReplaceItemAsync(
    opportunity,
    opportunity.Id,
    new PartitionKey(opportunity.PartitionKey),
    new ItemRequestOptions { IfMatchEtag = opportunity.ETag }
);
```

---

## Next Steps

1. Create Azure SQL database with schema
2. Create Cosmos DB account with containers
3. Load test data into SQL tables
4. Implement repository pattern in .NET for data access
5. Create Semantic Kernel plugins wrapping data access
