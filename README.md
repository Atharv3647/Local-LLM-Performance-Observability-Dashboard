# Local LLM Performance & Observability Dashboard

Measures how fast and reliably a local LLM answers, and how hard your machine works while it does.

## 1. Run it
You need Python 3.9+ and Ollama (https://ollama.com). Unzip, then open a terminal in `llm-dashboard`.

Setup, once:

    ollama pull llama3.2
    python -m venv venv
    venv\Scripts\activate           # Windows
    source venv/bin/activate        # Mac / Linux
    pip install -r requirements.txt

Ollama must be running. The desktop app does this; otherwise run `ollama serve` in its own terminal.

Then open **three terminals**, activate the venv in each, and run one command per terminal:

    uvicorn proxy:app --port 8001
    streamlit run chat.py --server.port 8501
    streamlit run dashboard.py --server.port 8502

Chat: http://localhost:8501. Dashboard: http://localhost:8502. Stop each with Ctrl+C.
If PowerShell blocks activation, use Command Prompt.

## 2. Architecture

    Chat (chat.py) <--> Proxy (proxy.py) <--> Ollama + model
                           |        monitor.py (CPU/RAM/GPU)
                           v              |
                        SQLite (metrics.db)
                                |
                        Dashboard (dashboard.py)

**Request path:** prompt goes to the proxy, the proxy starts a timer and forwards it to Ollama, answer chunks stream back to the chat.
**Monitoring path:** the proxy saves one row per request; the monitor saves one row every 2 seconds; the dashboard reads both every 3 seconds.
The monitor runs as a background task inside the proxy process, so it needs no terminal of its own.

| File | Job |
|---|---|
| proxy.py | Forwards prompts, times them, saves results |
| monitor.py | Samples CPU, RAM, GPU, VRAM |
| db.py | Creates tables and writes rows |
| chat.py | Sends prompts and shows streamed answers |
| dashboard.py | Calculates and draws metrics |

## 3. Metrics
| Metric | How it is calculated |
|---|---|
| TTFT | First text chunk time minus start time, measured at the proxy. Includes model loading on a cold start |
| Total latency | End time minus start time |
| P95 latency | 95% of successful requests were at or below this |
| Tokens/s | eval_count / (eval_duration / 1e9); generation only, not prompt reading |
| Input / output tokens | prompt_eval_count / eval_count from Ollama's last chunk |
| Error rate | Unfinished or failed requests / all requests, over the last 500 |
| CPU, RAM | psutil, whole machine, not just Ollama |
| GPU, VRAM | nvidia-ml-py, first NVIDIA GPU, all programs |

Averages and P95 use successful requests only.

## 4. Tech stack questions
**What is Ollama?** A tool that downloads and runs LLMs locally, with an HTTP API on port 11434.

**What is FastAPI?** A Python web framework. It receives the chat's requests.

**What is Uvicorn?** The server program that runs the FastAPI app.

**What is httpx?** An HTTP client. The proxy uses it to call Ollama and read the reply as a stream.

**Why async?** While waiting for Ollama, the server can handle other work, including the monitor.

**What is streaming / NDJSON?** The answer arrives in pieces, one JSON object per line.

**Why SQLite?** It is a single file, needs no server and comes with Python. It suits one user on one machine.

**What does pandas do?** Loads rows into DataFrames and calculates averages, percentiles and error rate.

**What are Streamlit and Plotly?** Streamlit builds web pages in Python; Plotly draws the charts.

**What is psutil / nvidia-ml-py?** Libraries that read system and NVIDIA GPU statistics. nvidia-ml-py is imported as `pynvml`.

**CPU vs GPU?** A CPU has a few powerful cores; a GPU has many simple ones for parallel maths, which LLMs need.

**RAM vs VRAM?** RAM is main memory; VRAM is the graphics card's memory.

## 5. Design questions
**Which calls are measured?** /api/chat and /api/generate. Other calls, such as embeddings, are forwarded but not recorded.

**Why a proxy?** It measures every request that passes through it in one place, without changing Ollama. Requests sent straight to Ollama are not recorded.

**Latency vs TTFT vs throughput?** Waiting time for the whole answer, waiting time for the first piece, and speed of generation.

**Why P95 and not only the average?** An average hides occasional very slow requests.

**What is observability?** Using collected data to understand what a system is doing and why.

**Why not Prometheus and Grafana?** They suit many servers. This is simpler for one machine.

**How would you scale it?** PostgreSQL or a time-series database, a separate monitor service, authentication, alerting.

**How is overhead kept low?** The proxy only passes lines on and writes one row at the end. The overhead has not been benchmarked. Database writes are blocking, which is fine for one user.

## 6. Limitations
No alerts, no login, no chat memory (each prompt is independent), old rows are never deleted, and prompts are not stored.
AMD and Apple GPUs show "n/a".

## 7. Troubleshooting
- **Cannot reach the proxy:** start the uvicorn command.
- **Connection error to Ollama:** run `ollama serve`.
- **Model not found:** `ollama pull <name>`, and use the same name in the sidebar. `ollama list` shows names.
- **GPU is n/a:** needs an NVIDIA card and driver.
- **Port in use:** choose another port. If you change the proxy port, edit chat.py too.
- **Reset data:** stop everything and delete metrics.db.

## 8. Use it with another project (e.g. the restaurant order agent)
Start the proxy and dashboard. In the terminal where you run your project, set OLLAMA_HOST, then run it:

    set OLLAMA_HOST=http://127.0.0.1:8001        # Command Prompt
    $env:OLLAMA_HOST="http://127.0.0.1:8001"     # PowerShell
    export OLLAMA_HOST=http://127.0.0.1:8001     # Mac / Linux
    python app.py

The Ollama library used by LangChain reads this variable, so no code change is needed.
chat.py is not needed. The interactive /docs test no longer applies, as the proxy forwards any Ollama request.
