# LazyGate 😴

*Dynamic, compute-aware API Gateway for vLLM.*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

## Abstract

**LazyGate** is an OpenAI-compatible proxy server designed to sit between your clients and an active [vLLM](https://github.com/vllm-project/vllm) inference engine. Unlike traditional reverse proxies that implement rigid rate-limiting (HTTP 429) or blind request queuing when resources are saturated, LazyGate introduces the concept of **"Dynamic Laziness"**.

By continuously monitoring the underlying GPU utilization (via NVML) in a non-blocking background loop, LazyGate inherently assesses the cluster load. When compute resources are constrained or entering peak hours, it intercepts incoming prompts and injects behavioral modifications on the fly—forcing the model to be exponentially more "lazy" (i.e., concise and direct). This allows operators to maintain high throughput and avoid timeout-drops, keeping the service responsive in highly congested environments.

## Motivation & Philosophy

In production LLM deployments, inference spikes lead to bloated continuous batching queues and elongated Time-to-First-Token (TTFT) metrics. Dropping requests entirely degrades the user experience, whilst auto-scaling new bare-metal GPU nodes is slow (taking minutes to pull parameters and warm up).

LazyGate offers an intelligent fallback state, leveraging the model's instruction-following capabilities to reduce its own output load dynamically:

1. **Normal State (<75% GPU Load)**: The LLM processes requests normally. Full verbosity, creative answers, and contextual reasoning are permitted.
2. **Tired State (75-90% GPU Load)**: The proxy intercepts requests, appending system instructions favoring brevity, and reducing the `max_tokens` threshold natively via the OpenAI payload structure. This curbs overly verbose tangential generation.
3. **Extremely Lazy State (>90% GPU Load)**: The proxy enforces ultra-conciseness. Pleasantries are explicitly forbidden; responses become highly factual to clear batch matrices as rapidly as possible.

This philosophy treats token generation as an elastic resource allocation problem rather than a boolean availability flag.

## Architecture

LazyGate relies on the core tenets of asynchronous design to guarantee minimal overhead.

* **FastAPI + Uvicorn**: Provides native high-concurrency request handling fully compatible with Python/Node OpenAI SDKs out-of-the-box.
* **Asynchronous NVML Poller**: GPU load polling is decoupled. A background `asyncio` task polls the server hardware, saving the current metric internally. Consequently, HTTP workers only perform an $O(1)$ memory read, eliminating blocking I/O overhead.
* **Hysteresis & EMA Algorithm**: The load metric utilizes an Exponential Moving Average algorithm (EMA). This smooths high-frequency perturbations, circumventing profile oscillation (flapping) near threshold barriers.

## Features

- 🔋 **Zero-Blocking Hardware Polling**: Real-time readouts handled entirely independently of HTTP workers.
- 🎭 **Dynamic System Prompt Injection**: Safe, invisible prompt concatenation.
- ✨ **Downstream Streaming Integrity**: Full SSE integration `stream=True` payloads stream right through unperturbed.
- 🧪 **Hardware Abstraction / Mock Mode**: Iterate on your application configuration logic utilizing built-in signal generators (Sine waves, randomized spikes) without real GPUs.
- ⚙️ **Declarative `config.yaml`**: Completely customize profiles, payload modifiers, and load boundaries.

## Usage

### 1. Configure the Gateway

Edit `config.yaml` to define your workload thresholds:

```yaml
hardware:
  check_interval_ms: 500
  mock_mode: true

profiles:
  tired:
    threshold_gpu_percent: 75
    system_prompt_append: "Be concise."
```

### 2. Startup

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

### 3. Point your LLM SDK

```python
from openai import OpenAI

# Direct client to LazyGate instead of vLLM
client = OpenAI(
    api_key="sk-empty",
    base_url="http://localhost:8000/v1" 
)

response = client.chat.completions.create(
    model="meta-llama/Llama-3-8b-Instruct",
    messages=[{"role": "user", "content": "Explain relativity"}],
)
```

## Mock Hardware / Simulation Mode

If you are developing on a laptop or executing tests in a CI/CD environment where physical GPUs are inaccessible, LazyGate comes with `mock_mode` built straight out of the box.

When configured with `mock_mode: true`, the gateway bypasses PyNVML and generates heuristic utilization values, defaulting to a smooth sine-wave load spanning 0 to 100%. This is invaluable for analyzing profile switching and downstream interaction without expending real computational assets.

## Future Plans

- Cluster-aware orchestration (polling ray cluster states instead of single-node NVML).
- Pre-computing KV cache constraints prior to modifying prompts.
- Token velocity ($T/s$) monitoring directly from the vLLM metric endpoint.
