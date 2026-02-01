import json
from typing import Annotated
from semantic_kernel.functions import kernel_function
from src.services.client_service import IClientService

class ClientPlugin:
    def __init__(self, client_service: IClientService):
        self._client_service = client_service

    @kernel_function(name="search_clients", description="Search for existing clients by name.")
    async def search_clients(self, search_term: Annotated[str, "Client name to search"]) -> str:
        matches = await self._client_service.search_clients_by_name(search_term)
        if not matches: return f"No clients found matching '{search_term}'."
        return json.dumps([{"clientId": c.client_id, "clientName": c.client_name, "sector": c.sector,
                          "servicesProvided": c.services_provided, "isAuditClient": c.is_audit_client} for c in matches], indent=2)

    @kernel_function(name="get_client_details", description="Get full client details by ID.")
    async def get_client_details(self, client_id: Annotated[str, "Client ID"]) -> str:
        client = await self._client_service.get_client_by_id(client_id)
        if not client: return f"No client found with ID '{client_id}'."
        return json.dumps({"clientId": client.client_id, "clientName": client.client_name,
                          "sector": client.sector, "isAuditClient": client.is_audit_client, "notes": client.notes}, indent=2)

    @kernel_function(name="get_entity_relationships", description="Get entity relationships.")
    async def get_entity_relationships(self, entity_name: Annotated[str, "Entity name"]) -> str:
        rels = await self._client_service.get_entity_relationships(entity_name)
        if not rels: return f"No relationships found for '{entity_name}'."
        return json.dumps([{"entity1": r.entity_1_name, "relationship": r.relationship_type,
                          "entity2": r.entity_2_name, "notes": r.notes} for r in rels], indent=2)
