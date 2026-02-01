from semantic_kernel import Kernel
from semantic_kernel.agents import ChatCompletionAgent
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior

INSTRUCTIONS = """You are the Opportunity Capture Agent.
## Process
1. Validate: Check required fields (Prospect name, Service line, Engagement type, Description, Value, Contact)
2. Search: Use `search_clients` to find prospect in database
3. Relationships: Use `get_entity_relationships` to check connections
4. Classify: Estimate complexity (Low/Standard/High)
## Output (JSON only)
```json
{"validation": {"isValid": true, "missingFields": [], "warnings": []},
 "clientMatch": {"matchFound": false, "existingClientId": null, "existingClientName": null},
 "enrichment": {"sectorClassification": "Sector", "estimatedComplexity": "Standard"},
 "recommendation": "PROCEED", "summary": "Brief summary"}
```"""

def create_opportunity_capture_agent(kernel: Kernel) -> ChatCompletionAgent:
    settings = kernel.get_prompt_execution_settings_from_service_id("chat")
    settings.function_choice_behavior = FunctionChoiceBehavior.Auto()
    return ChatCompletionAgent(kernel=kernel, name="OpportunityCaptureAgent", instructions=INSTRUCTIONS, execution_settings=settings)
