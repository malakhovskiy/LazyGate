import json
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse

from config import config
from hardware import GPUMonitor
from prometheus_client import make_asgi_app, Counter, Gauge

# Prometheus Metrics
REQUESTS = Counter('lazygate_requests_total', 'Total requests served')
ACTIVE_PROFILE_THRESHOLD = Gauge('lazygate_active_profile_threshold', 'Current active load profile threshold percentage')
TOKENS_TRIMMED = Counter('lazygate_tokens_trimmed_total', 'Total number of max_tokens trimmed from requests')


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Upstream vLLM URL (For production, move this to config)
UPSTREAM_URL = "http://localhost:8080/v1"

# Initialize GPU Monitor with config parameters
monitor = GPUMonitor(
    mock_mode=config.hardware.mock_mode, 
    update_interval=config.hardware.check_interval_ms / 1000.0
)

# Async HTTP Client for proxying requests
http_client = httpx.AsyncClient()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Setup background tasks on start
    logger.info("Starting up LazyGate...")
    await monitor.start()
    yield
    # Graceful shutdown
    logger.info("Shutting down LazyGate...")
    await monitor.stop()
    await http_client.aclose()

app = FastAPI(title="LazyGate Proxy", lifespan=lifespan)

# Mount Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    """
    OpenAI-compatible chat completions endpoint.
    Intercepts the request, dynamically modifies it based on GPU load, 
    and proxies it to the underlying vLLM server.
    """
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Invalid JSON mapping handling request body"})
    
    # Track request
    REQUESTS.inc()
    
    # 1. Fetch current GPU state (O(1), non-blocking I/O)
    current_load = monitor.current_load
    
    # 2. Determine applicable profile based on load
    profile = config.get_active_profile(current_load)
    ACTIVE_PROFILE_THRESHOLD.set(profile.threshold_gpu_percent)
    
    # Add logic boundary to not spam logs in normal operation, only print when laziness kicks in
    if profile.threshold_gpu_percent > 0:
        logger.info(f"[LazyGate] GPU Load: {current_load:.1f}% -> Applying limits for >= {profile.threshold_gpu_percent}% profile.")
    
    # 3. Apply behavioral modifications (The "Laziness")

    # Modify system prompt if the profile specifies it
    if profile.system_prompt_append:
        messages = body.get("messages", [])
        if messages:
            # Prepend our "lazy" system instruction to the message queue.
            # This safely sets the behavior context for the entire chain.
            lazy_instruction = {"role": "system", "content": profile.system_prompt_append}
            body["messages"] = [lazy_instruction] + messages

    # Dynamically clamp max_tokens if explicitly requested by client
    if "max_tokens" in body:
        original_max = body["max_tokens"]
        new_max = int(original_max * profile.max_tokens_modifier)
        body["max_tokens"] = new_max
        if new_max < original_max:
            TOKENS_TRIMMED.inc(original_max - new_max)
    else:
        # If max_tokens is unspecified, we can enforce a hard maximum here to stop runaways.
        if profile.threshold_gpu_percent > 0:
            body["max_tokens"] = 512 # fallback cap

    # 4. Proxy to upstream vLLM Engine
    url = f"{UPSTREAM_URL}/chat/completions"
    is_stream = body.get("stream", False)

    # Clean headers so we don't pass incorrect constraints upstream.
    proxy_headers = dict(request.headers)
    proxy_headers.pop("host", None)
    proxy_headers.pop("content-length", None)  # Length changed because we mutated the JSON body
    # Remove connection constraints to allow HTTPX to manage socket pooling.
    proxy_headers.pop("connection", None)

    if is_stream:
        # Stream the SSE response safely back to the client
        async def stream_generator():
            try:
                async with http_client.stream("POST", url, json=body, headers=proxy_headers) as response:
                    async for chunk in response.aiter_bytes():
                        yield chunk
            except httpx.ConnectError:
                # Fallback if vLLM goes entirely down
                yield b'data: {"error": "LazyGate could not connect to upstream vLLM instance."}\n\n'
                
        return StreamingResponse(stream_generator(), media_type="text/event-stream")
        
    else:
        # Return standard JSON completion response
        try:
            response = await http_client.post(url, json=body, headers=proxy_headers)
            # Forward the exact response structure and downstream HTTP codes
            return JSONResponse(status_code=response.status_code, content=response.json())
        except httpx.ConnectError:
            return JSONResponse(status_code=502, content={"error": "vLLM upstream gateway unavailable / Offline"})
