# Variables
$COSMOS_ACCOUNT = "engagement-intake"
$RESOURCE_GROUP = "rg-engagemntintakeagent"
$DATABASE = "engagementdb"

# Create database
az cosmosdb sql database create `
    --account-name $COSMOS_ACCOUNT `
    --resource-group $RESOURCE_GROUP `
    --name $DATABASE

# Create opportunities container
az cosmosdb sql container create `
    --account-name $COSMOS_ACCOUNT `
    --resource-group $RESOURCE_GROUP `
    --database-name $DATABASE `
    --name "opportunities" `
    --partition-key-path "/id"

# Create clients container
az cosmosdb sql container create `
    --account-name $COSMOS_ACCOUNT `
    --resource-group $RESOURCE_GROUP `
    --database-name $DATABASE `
    --name "clients" `
    --partition-key-path "/id"

# Get Cosmos DB key using Azure CLI:
# $cosmosDB_Key = $(az cosmosdb keys list --name $COSMOS_ACCOUNT --resource-group $RESOURCE_GROUP --query primaryMasterKey -o tsv)
