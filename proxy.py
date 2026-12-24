import asyncio, json, time
from contextlib import asynccontextmanager
from datetime import datetime
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
import db
from monitor import monitor

OLLAMA_URL = "http://127.0.0.1:11434"
MEASURED = {"chat", "generate"}  # other paths (embed, tags...) are only forwarded

@asynccontextmanager
async def lifespan(app):
    db.init()
    task = asyncio.create_task(monitor())
    app.state.client = httpx.AsyncClient(base_url=OLLAMA_URL,
                                         timeout=httpx.Timeout(300, connect=5))
    yield
    task.cancel()
    await app.state.client.aclose()

app = FastAPI(lifespan=lifespan)

def save(model, start, ttft, last, error):
    tokens_out, duration = last.get("eval_count"), last.get("eval_duration")
    tps = tokens_out / (duration / 1e9) if tokens_out and duration else None
    db.run("INSERT INTO requests VALUES(?,?,?,?,?,?,?,?,?)",
           (datetime.now().isoformat(), model, ttft, time.perf_counter() - start,
            last.get("prompt_eval_count"), tokens_out, tps,
            "error" if error else "success", error))

@app.api_route("/api/{path:path}", methods=["GET", "POST", "DELETE", "HEAD"])
async def forward(path: str, request: Request):
    start = time.perf_counter()
    body = await request.body()
    measured = path in MEASURED and request.method == "POST"
    try:
        info = json.loads(body) if measured else {}
    except json.JSONDecodeError:
        info = {}
    model, streaming = info.get("model"), info.get("stream", True)
    client = app.state.client
    try:
        res = await client.send(client.build_request(
            request.method, f"/api/{path}", content=body,
            params=request.query_params,
            headers={"content-type": "application/json"}), stream=True)
    except httpx.HTTPError as e:
        if measured:
            save(model, start, None, {}, str(e) or type(e).__name__)
        return JSONResponse({"error": f"Cannot reach Ollama: {e}"}, status_code=502)

    async def relay():
        ttft, last, error = None, {}, "Request did not finish"
        try:
            async for line in res.aiter_lines():
                if measured and line:
                    chunk = json.loads(line)
                    message = chunk.get("message") or chunk
                    text = (message.get("content") or message.get("response")
                            or message.get("thinking") or message.get("tool_calls"))
                    if streaming and ttft is None and text:
                        ttft = time.perf_counter() - start
                    if "error" in chunk:
                        error = chunk["error"]
                    elif chunk.get("done"):
                        last, error = chunk, None
                yield line + "\n"
        except Exception as e:
            error = str(e) or type(e).__name__
            raise
        finally:
            await res.aclose()
            if measured:
                save(model, start, ttft, last, error)

    return StreamingResponse(relay(), status_code=res.status_code,
                             media_type=res.headers.get("content-type"))
