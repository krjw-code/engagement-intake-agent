# Engagement Intake System — Phase 1 Deployment Guide

## Overview

This guide covers end-to-end deployment of the Engagement Intake Agent System to Azure.

### What We're Deploying

| Component | Azure Service | Purpose |
|-----------|--------------|---------|
| AI Models | Azure OpenAI | GPT-4o for agent reasoning |
| Workflow State | Cosmos DB | Opportunity records, agent outputs, audit trail |
| Master Data | Azure SQL | Clients, personnel, conflict rules, risk triggers |
| Application | Azure Functions | Host the orchestrator + agents |
| Configuration | Key Vault | Secrets management |

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              AZURE                                           │
│                                                                              │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐        │
│  │  Azure OpenAI   │     │   Azure SQL     │     │   Cosmos DB     │        │
│  │    (GPT-4o)     │     │  (Master Data)  │     │ (Workflow State)│        │
│  └────────┬────────┘     └────────┬────────┘     └────────┬────────┘        │
│           │                       │                       │                  │
│           └───────────────────────┼───────────────────────┘                  │
│                                   │                                          │
│                          ┌────────▼────────┐                                │
│                          │ Azure Functions │                                │
│                          │  (Python 3.11)  │                                │
│                          │                 │                                │
│                          │  • Orchestrator │                                │
│                          │  • 4 Agents     │                                │
│                          │  • Plugins      │                                │
│                          └────────┬────────┘                                │
│                                   │                                          │
│                          ┌────────▼────────┐                                │
│                          │    Key Vault    │                                │
│                          │    (Secrets)    │                                │
│                          └─────────────────┘                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

### Required Tools

```bash
# Azure CLI
# macOS
brew install azure-cli

# Windows (PowerShell as Admin)
winget install Microsoft.AzureCLI

# Linux
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Verify installation
az --version
```

```bash
# Python 3.11+
python --version  # Should be 3.11 or higher

# Azure Functions Core Tools
# macOS
brew tap azure/functions
brew install azure-functions-core-tools@4

# Windows
winget install Microsoft.Azure.FunctionsCoreTools

# Linux
curl https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor > microsoft.gpg
sudo mv microsoft.gpg /etc/apt/trusted.gpg.d/microsoft.gpg
sudo sh -c 'echo "deb [arch=amd64] https://packages.microsoft.com/repos/microsoft-ubuntu-$(lsb_release -cs)-prod $(lsb_release -cs) main" > /etc/apt/sources.list.d/dotnetdev.list'
sudo apt-get update
sudo apt-get install azure-functions-core-tools-4

# Verify
func --version
```

### Azure Subscription

```bash
# Login to Azure
az login

# Set subscription (if you have multiple)
az account list --output table
az account set --subscription "Your Subscription Name"

# Verify
az account show
```

---

## Part 1: Create Azure Resources

### 1.1 Set Variables

```bash
# Configuration - EDIT THESE
RESOURCE_GROUP="rg-engagement-intake"
LOCATION="uksouth"                    # Change to your preferred region
SQL_SERVER_NAME="sql-engagement-intake-$(openssl rand -hex 4)"
SQL_ADMIN_USER="sqladmin"
SQL_ADMIN_PASSWORD="$(openssl rand -base64 16)!"  # Save this!
COSMOS_ACCOUNT="cosmos-engagement-intake-$(openssl rand -hex 4)"
OPENAI_NAME="oai-engagement-intake-$(openssl rand -hex 4)"
KEYVAULT_NAME="kv-engagement-$(openssl rand -hex 4)"
FUNC_APP_NAME="func-engagement-intake-$(openssl rand -hex 4)"
STORAGE_ACCOUNT="stengagement$(openssl rand -hex 4)"

# Save these for later
echo "SQL_SERVER_NAME=$SQL_SERVER_NAME"
echo "SQL_ADMIN_PASSWORD=$SQL_ADMIN_PASSWORD"
echo "COSMOS_ACCOUNT=$COSMOS_ACCOUNT"
echo "OPENAI_NAME=$OPENAI_NAME"
echo "KEYVAULT_NAME=$KEYVAULT_NAME"
echo "FUNC_APP_NAME=$FUNC_APP_NAME"
echo "STORAGE_ACCOUNT=$STORAGE_ACCOUNT"
```

### 1.2 Create Resource Group

```bash
az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION
```

### 1.3 Create Azure OpenAI

```bash
# Create OpenAI resource
az cognitiveservices account create \
  --name $OPENAI_NAME \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --kind OpenAI \
  --sku S0 \
  --custom-domain $OPENAI_NAME

# Deploy GPT-4o model
az cognitiveservices account deployment create \
  --name $OPENAI_NAME \
  --resource-group $RESOURCE_GROUP \
  --deployment-name "gpt-4o" \
  --model-name "gpt-4o" \
  --model-version "2024-05-13" \
  --model-format OpenAI \
  --sku-capacity 10 \
  --sku-name "Standard"

# Get endpoint and key
OPENAI_ENDPOINT=$(az cognitiveservices account show \
  --name $OPENAI_NAME \
  --resource-group $RESOURCE_GROUP \
  --query "properties.endpoint" -o tsv)

OPENAI_KEY=$(az cognitiveservices account keys list \
  --name $OPENAI_NAME \
  --resource-group $RESOURCE_GROUP \
  --query "key1" -o tsv)

echo "OPENAI_ENDPOINT=$OPENAI_ENDPOINT"
echo "OPENAI_KEY=$OPENAI_KEY"
```

### 1.4 Create Cosmos DB

```bash
# Create Cosmos DB account
az cosmosdb create \
  --name $COSMOS_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --locations regionName=$LOCATION \
  --default-consistency-level Session \
  --kind GlobalDocumentDB

# Create database
az cosmosdb sql database create \
  --account-name $COSMOS_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --name "engagement-intake"

# Create opportunities container
az cosmosdb sql container create \
  --account-name $COSMOS_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --database-name "engagement-intake" \
  --name "opportunities" \
  --partition-key-path "/partitionKey" \
  --throughput 400

# Create workflow-events container
az cosmosdb sql container create \
  --account-name $COSMOS_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --database-name "engagement-intake" \
  --name "workflow-events" \
  --partition-key-path "/opportunityId" \
  --throughput 400

# Get connection string
COSMOS_CONNECTION=$(az cosmosdb keys list \
  --name $COSMOS_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --type connection-strings \
  --query "connectionStrings[0].connectionString" -o tsv)

echo "COSMOS_CONNECTION=$COSMOS_CONNECTION"
```

### 1.5 Create Azure SQL Database

```bash
# Create SQL Server
az sql server create \
  --name $SQL_SERVER_NAME \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --admin-user $SQL_ADMIN_USER \
  --admin-password "$SQL_ADMIN_PASSWORD"

# Configure firewall - allow Azure services
az sql server firewall-rule create \
  --resource-group $RESOURCE_GROUP \
  --server $SQL_SERVER_NAME \
  --name "AllowAzureServices" \
  --start-ip-address 0.0.0.0 \
  --end-ip-address 0.0.0.0

# Allow your current IP (for local development)
MY_IP=$(curl -s ifconfig.me)
az sql server firewall-rule create \
  --resource-group $RESOURCE_GROUP \
  --server $SQL_SERVER_NAME \
  --name "AllowMyIP" \
  --start-ip-address $MY_IP \
  --end-ip-address $MY_IP

# Create database
az sql db create \
  --resource-group $RESOURCE_GROUP \
  --server $SQL_SERVER_NAME \
  --name "EngagementIntakeDB" \
  --service-objective Basic

# Get connection string
SQL_CONNECTION="Server=tcp:${SQL_SERVER_NAME}.database.windows.net,1433;Database=EngagementIntakeDB;User ID=${SQL_ADMIN_USER};Password=${SQL_ADMIN_PASSWORD};Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;"

echo "SQL_CONNECTION=$SQL_CONNECTION"
```

### 1.6 Create Key Vault

```bash
# Create Key Vault
az keyvault create \
  --name $KEYVAULT_NAME \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --enable-rbac-authorization false

# Store secrets
az keyvault secret set \
  --vault-name $KEYVAULT_NAME \
  --name "OpenAI-Endpoint" \
  --value "$OPENAI_ENDPOINT"

az keyvault secret set \
  --vault-name $KEYVAULT_NAME \
  --name "OpenAI-Key" \
  --value "$OPENAI_KEY"

az keyvault secret set \
  --vault-name $KEYVAULT_NAME \
  --name "Cosmos-Connection" \
  --value "$COSMOS_CONNECTION"

az keyvault secret set \
  --vault-name $KEYVAULT_NAME \
  --name "SQL-Connection" \
  --value "$SQL_CONNECTION"
```

### 1.7 Create Storage Account (for Functions)

```bash
az storage account create \
  --name $STORAGE_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku Standard_LRS
```

### 1.8 Create Function App

```bash
# Create Function App
az functionapp create \
  --resource-group $RESOURCE_GROUP \
  --consumption-plan-location $LOCATION \
  --runtime python \
  --runtime-version 3.11 \
  --functions-version 4 \
  --name $FUNC_APP_NAME \
  --storage-account $STORAGE_ACCOUNT \
  --os-type Linux

# Enable system-assigned managed identity
az functionapp identity assign \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP

# Get the identity principal ID
FUNC_IDENTITY=$(az functionapp identity show \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --query "principalId" -o tsv)

# Grant Key Vault access to Function App
az keyvault set-policy \
  --name $KEYVAULT_NAME \
  --object-id $FUNC_IDENTITY \
  --secret-permissions get list

# Configure app settings (Key Vault references)
az functionapp config appsettings set \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --settings \
    "AZURE_OPENAI_ENDPOINT=@Microsoft.KeyVault(VaultName=$KEYVAULT_NAME;SecretName=OpenAI-Endpoint)" \
    "AZURE_OPENAI_API_KEY=@Microsoft.KeyVault(VaultName=$KEYVAULT_NAME;SecretName=OpenAI-Key)" \
    "AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o" \
    "COSMOS_CONNECTION_STRING=@Microsoft.KeyVault(VaultName=$KEYVAULT_NAME;SecretName=Cosmos-Connection)" \
    "SQL_CONNECTION_STRING=@Microsoft.KeyVault(VaultName=$KEYVAULT_NAME;SecretName=SQL-Connection)"
```

---

## Part 2: Deploy Database Schema

### 2.1 Connect to Azure SQL

```bash
# Install sqlcmd (if not installed)
# macOS
brew install microsoft/mssql-release/mssql-tools

# Or use Azure Data Studio / SSMS

# Connect
sqlcmd -S ${SQL_SERVER_NAME}.database.windows.net -d EngagementIntakeDB -U $SQL_ADMIN_USER -P "$SQL_ADMIN_PASSWORD"
```

### 2.2 Create Schema

Run the following SQL in Azure Data Studio, SSMS, or via sqlcmd:

```sql
-- =====================================================
-- Engagement Intake System - Master Data Schema
-- =====================================================

-- Clients table
CREATE TABLE Clients (
    client_id           NVARCHAR(20) PRIMARY KEY,
    client_name         NVARCHAR(200) NOT NULL,
    client_type         NVARCHAR(50) NOT NULL,
    sector              NVARCHAR(100),
    relationship_tier   NVARCHAR(20),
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
    updated_at          DATETIME2 DEFAULT GETUTCDATE()
);

CREATE INDEX IX_Clients_Name ON Clients(client_name);
CREATE INDEX IX_Clients_Sector ON Clients(sector);

-- Personnel table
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
    teams_user_id       NVARCHAR(100),
    created_at          DATETIME2 DEFAULT GETUTCDATE()
);

CREATE INDEX IX_Personnel_ServiceLine ON Personnel(service_line);

-- Service Lines table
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

-- Entity Relationships table
CREATE TABLE EntityRelationships (
    relationship_id     NVARCHAR(20) PRIMARY KEY,
    entity_1_name       NVARCHAR(200) NOT NULL,
    entity_1_id         NVARCHAR(20),
    entity_1_type       NVARCHAR(50),
    relationship_type   NVARCHAR(50) NOT NULL,
    entity_2_name       NVARCHAR(200) NOT NULL,
    entity_2_id         NVARCHAR(20),
    entity_2_type       NVARCHAR(50),
    is_active           BIT DEFAULT 1,
    notes               NVARCHAR(500),
    created_at          DATETIME2 DEFAULT GETUTCDATE()
);

CREATE INDEX IX_EntityRel_Entity1 ON EntityRelationships(entity_1_name);
CREATE INDEX IX_EntityRel_Entity2 ON EntityRelationships(entity_2_name);

-- Conflict Rules table
CREATE TABLE ConflictRules (
    rule_id             NVARCHAR(20) PRIMARY KEY,
    rule_name           NVARCHAR(100) NOT NULL,
    service_line        NVARCHAR(50),
    trigger_condition   NVARCHAR(500) NOT NULL,
    severity            NVARCHAR(20) NOT NULL,
    action_required     NVARCHAR(500),
    can_be_waived       BIT DEFAULT 0,
    waiver_approver     NVARCHAR(50),
    description         NVARCHAR(MAX),
    is_active           BIT DEFAULT 1
);

-- Risk Triggers table
CREATE TABLE RiskTriggers (
    trigger_id          NVARCHAR(20) PRIMARY KEY,
    trigger_name        NVARCHAR(100) NOT NULL,
    category            NVARCHAR(50) NOT NULL,
    detection_criteria  NVARCHAR(500) NOT NULL,
    risk_points         INT NOT NULL,
    auto_escalate       BIT DEFAULT 0,
    escalate_to         NVARCHAR(100),
    description         NVARCHAR(MAX),
    is_active           BIT DEFAULT 1
);

-- Risk Thresholds table
CREATE TABLE RiskThresholds (
    tier                NVARCHAR(20) PRIMARY KEY,
    min_score           INT NOT NULL,
    max_score           INT NOT NULL,
    approval_required   NVARCHAR(50),
    approvers           NVARCHAR(200),
    sla_hours           INT,
    description         NVARCHAR(200)
);

PRINT 'Schema created successfully';
GO
```

### 2.3 Load Test Data

```sql
-- =====================================================
-- Test Data
-- =====================================================

-- Clients
INSERT INTO Clients (client_id, client_name, client_type, sector, relationship_tier, annual_revenue_gbp, client_since, status, services_provided, is_audit_client, is_listed, risk_rating, kyc_status, notes)
VALUES
('CLI-001', 'Sterling Logistics Plc', 'Corporate', 'Transport & Logistics', 'Platinum', 850000, '2018-04-01', 'Active', 'Tax Advisory; Transaction Services', 0, 1, 'Standard', 'Cleared', 'Long-standing relationship, IPO planned'),
('CLI-002', 'Pemberton Family Office', 'Private', 'Private Client', 'Gold', 120000, '2020-01-15', 'Active', 'Private Client Tax', 0, 0, 'Standard', 'Cleared', 'UHNW family, 3rd generation'),
('CLI-003', 'Northern Manufacturing Group', 'Corporate', 'Manufacturing', 'Gold', 420000, '2019-07-01', 'Active', 'Consulting; Tax Advisory', 0, 0, 'Standard', 'Cleared', 'Supply chain work ongoing'),
('CLI-004', 'Riverside Developments Plc', 'Corporate', 'Real Estate', 'Silver', 180000, '2021-03-15', 'Active', 'Transaction Services', 0, 1, 'Standard', 'Cleared', 'Currently advising on asset sale'),
('CLI-005', 'Pacific Maritime Ltd', 'Corporate', 'Shipping', 'Silver', 95000, '2022-06-01', 'Active', 'Consulting', 0, 0, 'Standard', 'Cleared', 'Operational improvement project'),
('CLI-006', 'Precision Components Ltd', 'Corporate', 'Manufacturing', 'Bronze', 45000, '2023-02-01', 'Active', 'Tax Advisory', 0, 0, 'Standard', 'Cleared', 'SME client, supplier to CLI-003'),
('CLI-007', 'Meridian Asset Management', 'Corporate', 'Financial Services', 'Gold', 280000, '2019-11-01', 'Active', 'Tax Advisory', 0, 1, 'Enhanced', 'Cleared', 'Subsidiary of Meridian Bank'),
('CLI-010', 'Global Retail Partners LLP', 'Corporate', 'Retail', 'Gold', 520000, '2017-05-01', 'Active', 'Assurance; Tax Advisory', 1, 0, 'Standard', 'Cleared', 'Audit client - independence restrictions');

-- Personnel
INSERT INTO Personnel (person_id, name, email, role, grade, service_line, specialisms, is_partner, can_approve_bid, can_approve_conflict, can_approve_risk, is_qrmp, current_utilisation_pct, available_hours_next_90d, location)
VALUES
('PER-001', 'Emma Richardson', 'emma.richardson@firm.com', 'Partner', 'Partner', 'Tax', 'Corporate Tax; M&A Tax', 1, 1, 0, 0, 0, 85, 120, 'London'),
('PER-002', 'James Crawford', 'james.crawford@firm.com', 'Partner', 'Partner', 'Advisory', 'Deals; Transaction Services', 1, 1, 0, 1, 0, 92, 60, 'London'),
('PER-003', 'Sarah Chen', 'sarah.chen@firm.com', 'Partner', 'Partner', 'Consulting', 'Strategy; Operations; Digital', 1, 1, 0, 0, 0, 78, 180, 'Manchester'),
('PER-004', 'Michael Thompson', 'michael.thompson@firm.com', 'Partner', 'Partner', 'Assurance', 'External Audit; Internal Audit', 1, 1, 1, 0, 0, 88, 90, 'London'),
('PER-005', 'Rachel Morgan', 'rachel.morgan@firm.com', 'Partner', 'Partner', 'Tax', 'International Tax; Private Client', 1, 1, 0, 1, 0, 70, 200, 'Edinburgh'),
('PER-006', 'David Williams', 'david.williams@firm.com', 'Partner', 'Partner', 'Advisory', 'Forensics; Disputes', 1, 1, 1, 1, 1, 65, 240, 'London'),
('PER-011', 'Jennifer Adams', 'jennifer.adams@firm.com', 'Independence Officer', 'Director', 'Risk', 'Independence; Ethics', 0, 0, 1, 0, 0, 75, 200, 'London'),
('PER-012', 'Robert Hughes', 'robert.hughes@firm.com', 'Risk Partner', 'Partner', 'Risk', 'Risk Management; Compliance', 1, 0, 1, 1, 1, 60, 280, 'London');

-- Service Lines
INSERT INTO ServiceLines (service_line_id, service_line_name, engagement_types, independence_restricted, default_approver_id, min_value_for_partner_approval, typical_margin_pct, strategic_priority, capacity_status)
VALUES
('SL-001', 'Assurance', 'External Audit; Internal Audit; Controls Assurance', 1, 'PER-004', 100000, 35, 'Core', 'At Capacity'),
('SL-002', 'Tax', 'Tax Advisory; Transfer Pricing; Private Client; International Tax', 0, 'PER-001', 75000, 45, 'Core', 'Available'),
('SL-003', 'Consulting', 'Strategy; Operations; Technology; Digital; People', 0, 'PER-003', 150000, 40, 'Growth', 'Available'),
('SL-004', 'Advisory', 'Transaction Services; Deals; Forensics; Restructuring', 0, 'PER-002', 100000, 38, 'Growth', 'Constrained');

-- Entity Relationships
INSERT INTO EntityRelationships (relationship_id, entity_1_name, entity_1_type, relationship_type, entity_2_name, entity_2_id, entity_2_type, notes)
VALUES
('REL-001', 'Meridian Bank Plc', 'Prospect', 'Parent of', 'Meridian Asset Management', 'CLI-007', 'Client', 'Bank is parent company'),
('REL-002', 'Meridian Bank Plc', 'Prospect', 'Parent of', 'Meridian Insurance Ltd', NULL, 'Third Party', 'Insurance subsidiary'),
('REL-003', 'Blackwood Properties Ltd', 'Prospect', 'Buyer in transaction with', 'Riverside Developments Plc', 'CLI-004', 'Client', 'We advise Riverside as vendor'),
('REL-004', 'Northern Manufacturing Group', 'Client', 'Supplied by', 'Precision Components Ltd', 'CLI-006', 'Client', 'Key supplier relationship'),
('REL-005', 'Atlantic Shipping Co', 'Prospect', 'JV Partner with', 'Pacific Maritime Ltd', 'CLI-005', 'Client', '50/50 joint venture'),
('REL-006', 'Pemberton Family Office', 'Client', 'Controls', 'Pemberton Trust', NULL, 'Related Party', 'Family trust structure');

-- Conflict Rules
INSERT INTO ConflictRules (rule_id, rule_name, service_line, trigger_condition, severity, action_required, can_be_waived, waiver_approver, description)
VALUES
('CR-001', 'Direct Adverse Party', NULL, 'Prospect is adverse to existing client in active matter', 'High', 'Block unless consent obtained from both parties', 1, 'Independence Partner', 'Cannot act against current client without explicit consent'),
('CR-002', 'Audit Independence - Tax Services', 'Assurance', 'Prospect is audit client and request is for tax services', 'High', 'Pre-approval required; may be prohibited depending on service type', 0, NULL, 'Tax services to audit clients restricted under ethical standards'),
('CR-003', 'Audit Independence - Consulting Services', 'Assurance', 'Prospect is audit client and request is for consulting', 'High', 'Generally prohibited; narrow exceptions only', 0, NULL, 'Management functions and decision-making prohibited for audit clients'),
('CR-004', 'Related Entity Conflict', NULL, 'Prospect is related to existing client (parent/subsidiary/JV)', 'Medium', 'Assess nature of relationship; may require disclosure or consent', 1, 'Engagement Partner', 'Related entities may create indirect conflicts'),
('CR-005', 'Counterparty to Active Transaction', 'Advisory', 'Prospect is counterparty in transaction where we advise other side', 'High', 'Block - cannot act for both sides', 0, NULL, 'Fundamental conflict in transaction advisory');

-- Risk Triggers
INSERT INTO RiskTriggers (trigger_id, trigger_name, category, detection_criteria, risk_points, auto_escalate, escalate_to, description)
VALUES
('RT-001', 'PEP Connection', 'Client', 'Client or key principal is Politically Exposed Person', 25, 1, 'Risk Partner + QRMP', 'Enhanced due diligence and senior approval required'),
('RT-002', 'Sanctions Risk', 'Client', 'Client or related party in sanctioned jurisdiction or on watchlist', 50, 1, 'Risk Partner + QRMP', 'May require blocking engagement'),
('RT-003', 'High-Risk Jurisdiction', 'Client', 'Client domiciled in or significant operations in high-risk jurisdiction', 15, 1, 'Risk Partner', 'Enhanced AML checks required'),
('RT-004', 'High-Risk Sector', 'Client', 'Client in designated high-risk sector (crypto, gambling, arms, etc.)', 20, 1, 'Risk Partner', 'Sector-specific due diligence required'),
('RT-005', 'Reputational Risk', 'Client', 'Client subject to significant negative media or regulatory action', 20, 1, 'Risk Partner', 'Reputational assessment required'),
('RT-006', 'New Client - High Value', 'Commercial', 'New client with engagement value > £500k', 10, 0, 'Risk Partner', 'Additional scrutiny for large new relationships'),
('RT-007', 'Sovereign/Government', 'Client', 'Client is sovereign entity or government body', 15, 1, 'Risk Partner', 'Political risk and payment risk assessment');

-- Risk Thresholds
INSERT INTO RiskThresholds (tier, min_score, max_score, approval_required, approvers, sla_hours, description)
VALUES
('Low', 0, 19, 'Auto-approve', 'None', 0, 'Proceed without additional approval'),
('Medium', 20, 39, 'Risk Partner', 'Risk Partner', 48, 'Single approver required'),
('High', 40, 100, 'Risk Partner + QRMP', 'Risk Partner; QRMP', 72, 'Dual approval required');

PRINT 'Test data loaded successfully';
GO
```

---

## Part 3: Update Application for Azure SQL

### 3.1 Add SQL Service

Create a new file `src/services/sql_service.py`:

```python
import pyodbc
from typing import Optional
from src.models.client import Client, EntityRelationship
from src.services.client_service import IClientService


class SqlClientService(IClientService):
    """Production implementation using Azure SQL."""
    
    def __init__(self, connection_string: str):
        self._connection_string = connection_string
    
    def _get_connection(self):
        return pyodbc.connect(self._connection_string)
    
    async def search_clients_by_name(self, search_term: str) -> list[Client]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT client_id, client_name, client_type, sector, relationship_tier,
                       annual_revenue_gbp, client_since, status, services_provided,
                       is_audit_client, is_listed, risk_rating, kyc_status, notes
                FROM Clients
                WHERE client_name LIKE ?
            """, f"%{search_term}%")
            
            clients = []
            for row in cursor.fetchall():
                clients.append(Client(
                    client_id=row.client_id,
                    client_name=row.client_name,
                    client_type=row.client_type,
                    sector=row.sector,
                    relationship_tier=row.relationship_tier,
                    annual_revenue_gbp=float(row.annual_revenue_gbp or 0),
                    client_since=row.client_since,
                    status=row.status,
                    services_provided=row.services_provided,
                    is_audit_client=bool(row.is_audit_client),
                    is_listed=bool(row.is_listed),
                    risk_rating=row.risk_rating,
                    kyc_status=row.kyc_status,
                    notes=row.notes
                ))
            return clients
    
    async def get_client_by_id(self, client_id: str) -> Optional[Client]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT client_id, client_name, client_type, sector, relationship_tier,
                       annual_revenue_gbp, client_since, status, services_provided,
                       is_audit_client, is_listed, risk_rating, kyc_status, notes
                FROM Clients
                WHERE client_id = ?
            """, client_id)
            
            row = cursor.fetchone()
            if not row:
                return None
            
            return Client(
                client_id=row.client_id,
                client_name=row.client_name,
                client_type=row.client_type,
                sector=row.sector,
                relationship_tier=row.relationship_tier,
                annual_revenue_gbp=float(row.annual_revenue_gbp or 0),
                client_since=row.client_since,
                status=row.status,
                services_provided=row.services_provided,
                is_audit_client=bool(row.is_audit_client),
                is_listed=bool(row.is_listed),
                risk_rating=row.risk_rating,
                kyc_status=row.kyc_status,
                notes=row.notes
            )
    
    async def get_entity_relationships(self, entity_name: str) -> list[EntityRelationship]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT relationship_id, entity_1_name, entity_1_id, entity_1_type,
                       relationship_type, entity_2_name, entity_2_id, entity_2_type, notes
                FROM EntityRelationships
                WHERE entity_1_name LIKE ? OR entity_2_name LIKE ?
            """, f"%{entity_name}%", f"%{entity_name}%")
            
            relationships = []
            for row in cursor.fetchall():
                relationships.append(EntityRelationship(
                    relationship_id=row.relationship_id,
                    entity_1_name=row.entity_1_name,
                    entity_1_id=row.entity_1_id,
                    entity_1_type=row.entity_1_type,
                    relationship_type=row.relationship_type,
                    entity_2_name=row.entity_2_name,
                    entity_2_id=row.entity_2_id,
                    entity_2_type=row.entity_2_type,
                    notes=row.notes
                ))
            return relationships
```

### 3.2 Update requirements.txt

```
semantic-kernel>=1.0.0
azure-identity>=1.15.0
azure-cosmos>=4.5.0
python-dotenv>=1.0.0
pydantic>=2.0.0
pyodbc>=5.0.0
azure-functions>=1.17.0
```

---

## Part 4: Create Azure Function

### 4.1 Project Structure

```
engagement-intake-func/
├── function_app.py
├── host.json
├── requirements.txt
└── src/
    ├── (copy all from engagement-intake-agents/src/)
```

### 4.2 function_app.py

```python
import os
import json
import logging
import azure.functions as func

from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion

from src.services.sql_service import SqlClientService
from src.services.cosmos_service import CosmosWorkflowRepository
from src.plugins import ClientPlugin
from src.orchestrator import Orchestrator

app = func.FunctionApp()

# Initialize once (cold start)
kernel = None
orchestrator = None


def get_orchestrator():
    global kernel, orchestrator
    
    if orchestrator is None:
        # Create kernel
        kernel = Kernel()
        kernel.add_service(AzureChatCompletion(
            deployment_name=os.environ["AZURE_OPENAI_DEPLOYMENT_NAME"],
            endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version="2024-02-15-preview",
            service_id="chat"
        ))
        
        # Add plugins
        client_service = SqlClientService(os.environ["SQL_CONNECTION_STRING"])
        kernel.add_plugin(ClientPlugin(client_service), "ClientPlugin")
        
        # Create orchestrator with Cosmos DB
        repository = CosmosWorkflowRepository(os.environ["COSMOS_CONNECTION_STRING"])
        orchestrator = Orchestrator(kernel=kernel, repository=repository)
    
    return orchestrator


@app.route(route="opportunities", methods=["POST"])
async def create_opportunity(req: func.HttpRequest) -> func.HttpResponse:
    """Start a new opportunity workflow."""
    try:
        body = req.get_json()
        opportunity_input = body.get("input", "")
        
        if not opportunity_input:
            return func.HttpResponse(
                json.dumps({"error": "Missing 'input' field"}),
                status_code=400,
                mimetype="application/json"
            )
        
        orch = get_orchestrator()
        result = await orch.start_workflow(opportunity_input)
        
        return func.HttpResponse(
            json.dumps(result, default=str),
            status_code=201,
            mimetype="application/json"
        )
    except Exception as e:
        logging.error(f"Error: {e}")
        return func.HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


@app.route(route="opportunities/{id}", methods=["GET"])
async def get_opportunity(req: func.HttpRequest) -> func.HttpResponse:
    """Get opportunity status."""
    try:
        opp_id = req.route_params.get("id")
        orch = get_orchestrator()
        result = await orch._repository.get_opportunity(opp_id)
        
        if not result:
            return func.HttpResponse(
                json.dumps({"error": "Not found"}),
                status_code=404,
                mimetype="application/json"
            )
        
        return func.HttpResponse(
            json.dumps(result, default=str),
            mimetype="application/json"
        )
    except Exception as e:
        return func.HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


@app.route(route="opportunities/{id}/decision", methods=["POST"])
async def submit_decision(req: func.HttpRequest) -> func.HttpResponse:
    """Submit HITL decision."""
    try:
        opp_id = req.route_params.get("id")
        body = req.get_json()
        
        orch = get_orchestrator()
        result = await orch.resume_workflow(opp_id, body)
        
        return func.HttpResponse(
            json.dumps(result, default=str),
            mimetype="application/json"
        )
    except Exception as e:
        return func.HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )
```

### 4.3 host.json

```json
{
  "version": "2.0",
  "logging": {
    "applicationInsights": {
      "samplingSettings": {
        "isEnabled": true,
        "excludedTypes": "Request"
      }
    }
  },
  "extensionBundle": {
    "id": "Microsoft.Azure.Functions.ExtensionBundle",
    "version": "[4.*, 5.0.0)"
  }
}
```

---

## Part 5: Deploy to Azure

### 5.1 Local Testing First

```bash
# Navigate to function directory
cd engagement-intake-func

# Create local.settings.json
cat > local.settings.json << EOF
{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "AZURE_OPENAI_ENDPOINT": "$OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY": "$OPENAI_KEY",
    "AZURE_OPENAI_DEPLOYMENT_NAME": "gpt-4o",
    "COSMOS_CONNECTION_STRING": "$COSMOS_CONNECTION",
    "SQL_CONNECTION_STRING": "$SQL_CONNECTION"
  }
}
EOF

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run locally
func start
```

### 5.2 Test Locally

```bash
# Create opportunity
curl -X POST http://localhost:7071/api/opportunities \
  -H "Content-Type: application/json" \
  -d '{
    "input": "Prospect Name: Test Corp\nService Line: Tax\nEngagement Type: Advisory\nDescription: Test engagement\nEstimated Value: £100,000\nKey Contact: John Smith"
  }'

# Get opportunity (use ID from response)
curl http://localhost:7071/api/opportunities/OPP-XXXXXXXX

# Submit decision
curl -X POST http://localhost:7071/api/opportunities/OPP-XXXXXXXX/decision \
  -H "Content-Type: application/json" \
  -d '{"decision": "BID", "decidedBy": "Test User"}'
```

### 5.3 Deploy to Azure

```bash
# Deploy function app
func azure functionapp publish $FUNC_APP_NAME

# Verify deployment
az functionapp function list \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP
```

### 5.4 Test in Azure

```bash
# Get function URL
FUNC_URL=$(az functionapp function show \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --function-name create_opportunity \
  --query "invokeUrlTemplate" -o tsv)

# Test
curl -X POST "${FUNC_URL}opportunities" \
  -H "Content-Type: application/json" \
  -d '{
    "input": "Prospect Name: Azure Test Corp\nService Line: Consulting\nEngagement Type: Strategy\nDescription: Digital transformation\nEstimated Value: £250,000\nKey Contact: Jane Doe"
  }'
```

---

## Part 6: Verification Checklist

### Azure Resources

```bash
# List all resources
az resource list --resource-group $RESOURCE_GROUP --output table
```

Expected:
- [ ] Azure OpenAI with gpt-4o deployment
- [ ] Cosmos DB with engagement-intake database
- [ ] Azure SQL with EngagementIntakeDB
- [ ] Key Vault with secrets
- [ ] Function App
- [ ] Storage Account

### Database Verification

```bash
# Check Cosmos DB containers
az cosmosdb sql container list \
  --account-name $COSMOS_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --database-name "engagement-intake" \
  --output table
```

### Function App Health

```bash
# Check function app status
az functionapp show \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP \
  --query "state" -o tsv
```

---

## Costs Estimate (UK South)

| Resource | SKU | Est. Monthly Cost |
|----------|-----|-------------------|
| Azure OpenAI | S0 + GPT-4o usage | £50-200 (usage-based) |
| Cosmos DB | 400 RU/s x 2 containers | £20 |
| Azure SQL | Basic | £4 |
| Function App | Consumption | £0-10 (usage-based) |
| Key Vault | Standard | £0.03/10k ops |
| Storage | LRS | £1-2 |
| **Total** | | **~£75-240/month** |

---

## Troubleshooting

### Function App Logs

```bash
# Stream live logs
az webapp log tail \
  --name $FUNC_APP_NAME \
  --resource-group $RESOURCE_GROUP
```

### Key Vault Access Issues

```bash
# Verify Function App has access
az keyvault show \
  --name $KEYVAULT_NAME \
  --query "properties.accessPolicies"
```

### SQL Connection Issues

```bash
# Test connection from local
sqlcmd -S ${SQL_SERVER_NAME}.database.windows.net \
  -d EngagementIntakeDB \
  -U $SQL_ADMIN_USER \
  -P "$SQL_ADMIN_PASSWORD" \
  -Q "SELECT 1"
```

---

## Next Steps (Phase 2)

1. **Teams Integration** - Add Bot Framework for HITL approvals
2. **Power Automate** - Notification flows
3. **Application Insights** - Monitoring and alerting
4. **API Management** - Rate limiting and authentication
5. **CI/CD** - GitHub Actions for automated deployment
