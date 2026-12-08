"""Deploy the agent to Agent Runtime.   python deploy_agent.py create | update | list | delete

Environment: PROJECT_ID, REGION, PREFIX (from .env), MCP_URL, STAGING_BUCKET, AGENT_SA.
"""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
for line in (ROOT / ".env").read_text().splitlines():
    k, _, v = line.partition("=")
    os.environ.setdefault(k, v)
os.chdir(ROOT / "src")  # extra_packages is relative to this folder
NAME = f"{os.environ['PREFIX']}-agent"
MODEL = os.environ.get("MODEL", "gemini-3.5-flash-lite")
REQUIREMENTS = [
    "google-cloud-aiplatform[agent_engines]==2.11.0",
    "google-adk==2.16.0",
    "mcp==2.3.0",
    "PyJWT[crypto]>=2.9",
    "google-auth[requests]>=2.40",
    "httpx>=0.28",
    "starlette>=0.40",
]


def client():
    import agentplatform

    return agentplatform.Client(
        project=os.environ["PROJECT_ID"], location=os.environ["REGION"], http_options={"api_version": "v1beta1"}
    )


def create(name=None):
    from google.adk.models import Gemini
    from vertexai.agent_engines import AdkApp

    from scoped_agent.agent.agent import build_agent

    # The model is served from `global`; sessions stay in REGION.
    model = Gemini(model=MODEL, client_kwargs={"enterprise": True, "location": "global"})
    runtimes = client().runtimes
    call = (lambda **kw: runtimes.update(name=name, **kw)) if name else runtimes.create
    runtime = call(
        agent=AdkApp(agent=build_agent(model)),
        config={
            "display_name": NAME,
            "requirements": REQUIREMENTS,
            "extra_packages": ["scoped_agent"],
            "env_vars": {
                "MCP_URL": os.environ["MCP_URL"],
                "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY": "true",
            },
            "min_instances": 0,
            "max_instances": 1,
            "resource_limits": {"cpu": "1", "memory": "2Gi"},
            "container_concurrency": 9,
            "labels": {"purpose": os.environ["PREFIX"]},
            "staging_bucket": f"gs://{os.environ['STAGING_BUCKET']}",
            "service_account": os.environ["AGENT_SA"],
        },
    )
    print("ENGINE=" + runtime.api_resource.name)


def mine(delete=False):
    c = client()
    for r in c.runtimes.list():
        if r.api_resource.display_name == NAME:
            if delete:
                c.runtimes.delete(name=r.api_resource.name, force=True)
            print("deleted" if delete else "ENGINE=" + r.api_resource.name)


if __name__ == "__main__":
    {"create": create, "update": lambda: create((ROOT / ".lab" / "engine").read_text().strip()), "list": mine, "delete": lambda: mine(True)}[sys.argv[1]]()
