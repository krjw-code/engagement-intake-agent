import uuid
from datetime import datetime
from typing import Optional
from abc import ABC, abstractmethod

class IWorkflowRepository(ABC):
    @abstractmethod
    async def create_opportunity(self, opportunity: dict) -> dict: pass
    @abstractmethod
    async def get_opportunity(self, opportunity_id: str) -> Optional[dict]: pass
    @abstractmethod
    async def update_opportunity(self, opportunity: dict) -> dict: pass
    @abstractmethod
    async def add_event(self, opportunity_id: str, event: dict) -> None: pass

class InMemoryWorkflowRepository(IWorkflowRepository):
    def __init__(self):
        self._opportunities: dict[str, dict] = {}
        self._events: dict[str, list[dict]] = {}

    async def create_opportunity(self, opportunity: dict) -> dict:
        opp_id = f"OPP-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        now = datetime.utcnow().isoformat() + "Z"
        opportunity.update({
            "id": opp_id, "partitionKey": f"ACTIVE_{datetime.now().strftime('%Y-%m')}",
            "createdAt": now, "updatedAt": now, "version": 1,
            "workflow": {"currentState": "DRAFT", "stateCategory": "ACTIVE", "enteredStateAt": now, "stateHistory": []},
            "agentOutputs": {}
        })
        self._opportunities[opp_id] = opportunity
        self._events[opp_id] = []
        return opportunity

    async def get_opportunity(self, opportunity_id: str) -> Optional[dict]:
        return self._opportunities.get(opportunity_id)

    async def update_opportunity(self, opportunity: dict) -> dict:
        opportunity["updatedAt"] = datetime.utcnow().isoformat() + "Z"
        opportunity["version"] = opportunity.get("version", 0) + 1
        self._opportunities[opportunity["id"]] = opportunity
        return opportunity

    async def add_event(self, opportunity_id: str, event: dict) -> None:
        event.update({"id": str(uuid.uuid4()), "opportunityId": opportunity_id, "timestamp": datetime.utcnow().isoformat() + "Z"})
        self._events.setdefault(opportunity_id, []).append(event)

class CosmosWorkflowRepository(IWorkflowRepository):
    def __init__(self, connection_string: str, database_name: str = "engagement-intake"):
        from azure.cosmos import CosmosClient, PartitionKey
        self._client = CosmosClient.from_connection_string(connection_string)
        self._database = self._client.create_database_if_not_exists(database_name)
        self._container = self._database.create_container_if_not_exists(id="opportunities", partition_key=PartitionKey(path="/partitionKey"))

    async def create_opportunity(self, opportunity: dict) -> dict:
        opp_id = f"OPP-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        now = datetime.utcnow().isoformat() + "Z"
        opportunity.update({
            "id": opp_id, "partitionKey": f"ACTIVE_{datetime.now().strftime('%Y-%m')}",
            "createdAt": now, "updatedAt": now, "version": 1,
            "workflow": {"currentState": "DRAFT", "stateCategory": "ACTIVE", "enteredStateAt": now, "stateHistory": []},
            "agentOutputs": {}
        })
        self._container.create_item(opportunity)
        return opportunity

    async def get_opportunity(self, opportunity_id: str) -> Optional[dict]:
        items = list(self._container.query_items(query="SELECT * FROM c WHERE c.id = @id",
                     parameters=[{"name": "@id", "value": opportunity_id}], enable_cross_partition_query=True))
        return items[0] if items else None

    async def update_opportunity(self, opportunity: dict) -> dict:
        opportunity["updatedAt"] = datetime.utcnow().isoformat() + "Z"
        self._container.replace_item(item=opportunity["id"], body=opportunity)
        return opportunity

    async def add_event(self, opportunity_id: str, event: dict) -> None:
        pass  # Simplified
