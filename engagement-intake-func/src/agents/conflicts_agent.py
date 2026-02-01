from semantic_kernel import Kernel
from semantic_kernel.agents import ChatCompletionAgent
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior

INSTRUCTIONS = """You are the Conflicts Agent. Search for conflicts of interest.
## Process: Use search_clients and get_entity_relationships for ALL parties.
## Severity: High (adverse party, audit independence), Medium (related entity), Low (personnel)
## Output (JSON only)
```json
{"searchesPerformed": [{"term": "name", "matchesFound": 0}],
 "conflictsIdentified": [{"severity": "High", "type": "type", "parties": [], "description": ""}],
 "recommendation": {"decision": "CLEAR", "reasoning": ""}, "requiresHumanReview": false}
```"""

def create_conflicts_agent(kernel: Kernel) -> ChatCompletionAgent:
    settings = kernel.get_prompt_execution_settings_from_service_id("chat")
    settings.function_choice_behavior = FunctionChoiceBehavior.Auto()
    return ChatCompletionAgent(kernel=kernel, name="ConflictsAgent", instructions=INSTRUCTIONS, execution_settings=settings)
