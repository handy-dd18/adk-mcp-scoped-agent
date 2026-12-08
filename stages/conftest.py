import socket
import threading
import time

import pytest
import uvicorn

from scoped_agent.mcp_server.server import build_server
from scoped_agent.services.mock_services import build_app


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _serve(app, port):
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    return server


@pytest.fixture(scope="session")
def mcp_url():
    svc_port, mcp_port = _free_port(), _free_port()
    svc = _serve(build_app(), svc_port)
    base = f"http://127.0.0.1:{svc_port}"
    mcp = _serve(build_server(base, base).streamable_http_app(), mcp_port)
    yield f"http://127.0.0.1:{mcp_port}/mcp"
    mcp.should_exit = True
    svc.should_exit = True
