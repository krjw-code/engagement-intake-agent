import os, json, logging
import azure.functions as func
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from src.services import MockClientService, InMemoryWorkflowRepository, CosmosWorkflowRepository
from src.plugins import ClientPlugin
from src.orchestrator import Orchestrator

app = func.FunctionApp()
_orch = None

def get_orch():
    global _orch
    if _orch is None:
        kernel = Kernel()
        kernel.add_service(AzureChatCompletion(deployment_name=os.environ.get("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o"),
                           endpoint=os.environ["AZURE_OPENAI_ENDPOINT"], api_key=os.environ["AZURE_OPENAI_API_KEY"],
                           api_version="2024-02-15-preview", service_id="chat"))
        kernel.add_plugin(ClientPlugin(MockClientService()), "ClientPlugin")
        cosmos = os.environ.get("COSMOS_CONNECTION_STRING")
        repo = CosmosWorkflowRepository(cosmos) if cosmos and "documents.azure.com" in cosmos else InMemoryWorkflowRepository()
        _orch = Orchestrator(kernel=kernel, repository=repo)
    return _orch

@app.route(route="opportunities", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
async def create_opportunity(req: func.HttpRequest) -> func.HttpResponse:
    try:
        body = req.get_json()
        if not body.get("input"): return func.HttpResponse(json.dumps({"error": "Missing input"}), status_code=400, mimetype="application/json")
        result = await get_orch().start_workflow(body["input"])
        return func.HttpResponse(json.dumps(result, default=str), status_code=201, mimetype="application/json")
    except Exception as e:
        logging.exception(e); return func.HttpResponse(json.dumps({"error": str(e)}), status_code=500, mimetype="application/json")

@app.route(route="opportunities/{id}", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
async def get_opportunity(req: func.HttpRequest) -> func.HttpResponse:
    try:
        result = await get_orch()._repository.get_opportunity(req.route_params.get("id"))
        if not result: return func.HttpResponse(json.dumps({"error": "Not found"}), status_code=404, mimetype="application/json")
        return func.HttpResponse(json.dumps(result, default=str), mimetype="application/json")
    except Exception as e:
        return func.HttpResponse(json.dumps({"error": str(e)}), status_code=500, mimetype="application/json")

@app.route(route="opportunities/{id}/decision", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
async def submit_decision(req: func.HttpRequest) -> func.HttpResponse:
    try:
        result = await get_orch().resume_workflow(req.route_params.get("id"), req.get_json())
        return func.HttpResponse(json.dumps(result, default=str), mimetype="application/json")
    except ValueError as e: return func.HttpResponse(json.dumps({"error": str(e)}), status_code=404, mimetype="application/json")
    except Exception as e: return func.HttpResponse(json.dumps({"error": str(e)}), status_code=500, mimetype="application/json")

@app.route(route="health", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def health(req: func.HttpRequest) -> func.HttpResponse:
    return func.HttpResponse(json.dumps({"status": "healthy"}), mimetype="application/json")
