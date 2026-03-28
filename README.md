# RAG: Research-assistant

This project provides an **offline, open-source RAG pipeline** designed to ingest and query diverse document sets—from research papers to technical manuals. By leveraging **localized LLMs** and **vector embeddings**, it enables high-precision semantic search and context-aware answers without subscription fees or data leaving your local environment.

## How it works

![Project Architecture](images/local-rag-design.png)

1. Download some research papers from Arxiv
2. Use Llamaindex to load, chunk, embed and store these documents to a Qdrant database
3. FastAPI endpoint that receives a query/question, searches through our documents and find the best matching chunks
4. Feed these relevant documents into an LLM as a context
5. Generate an easy to understand answer and return it as an API response alongside citing the sources

## Running the project

### Quick Start (Docker Compose)

This project now uses Docker and Docker Compose for easier setup and reproducibility: 

### Multi‑Stage Docker Build Overview

In this configuration, you’re using multi-stage builds to create a reusable, layered Docker setup for different services (API, data ingestion, LLM, and vector database). The goal is to keep images lightweight, modular, and consistent across components.


### Summary of Main Components

- **Base Image (`base`)** – Foundation for all services, defines shared dependencies and environment setup.  
- **Backend API (`api`)** – Runs the main FastAPI application using the shared base image; handles requests on port `8000`.  
- **Data Ingestion (`data_ingestion`)** – Processes and loads source data into the vector database; built from the same base for consistency.  
- **Vector Database (`qdrant`)** – Manages vector embeddings and search; uses persistent storage via a local bind mount.  
- **LLM Engine (`ollama`)** – Provides language model inference (CPU-only by default, supports GPU when enabled).  
- **Network (`rag-network`)** – Shared bridge network connecting all containers for internal communication.
### 🏗️ Docker Infrastructure

![Docker Infrastructure Architecture](images/docker-infrastructure.png)

#### Architecture Overview
The diagram above represents the containerized environment for the RAG pipeline. Key design patterns include:

*   **Modular Build Pattern**: The `data_ingestion` and `api` services leverage a **Shared Base Image**. This ensures that both services use the exact same versions of LlamaIndex, Python, and system dependencies, preventing "it works on my machine" errors during the ingestion phase.
*   **Service Orchestration**:
    *   **Runtime Dependencies**: Represented by the **thick arrows**, indicating that the API and Ingestion services require the `qdrant` (Vector DB) and `ollama` (LLM Engine) to be healthy before they start.
    *   **Internal Networking**: All services communicate over a private bridge network (`rag-network`), keeping the database and LLM traffic isolated from the public internet.
*   **Data Persistence & Development**:
    *   **Bind Mounts**: Local directories (like `./qdrant_data` and `./ollama_data`) are mapped directly into the containers. This allows you to delete or update containers without losing your indexed research papers or downloaded models.
    *   **Hot-Reloading**: The `./api` volume mapping allows you to modify code on your host machine and see the changes live within the running container.

### Why Use Multi‑Stage Builds

- **Efficiency:** Only rebuilds layers that changed, saving time during development.  
- **Consistency:** All services derive from the same base dependencies — no “it works on my machine” issues.  
- **Smaller Images:** Each final stage copies only what it needs (e.g., production‑ready binaries).  
- **Flexibility:** You can build for multiple targets (`base`, `dev`, `prod`) from the same Dockerfile.


#### 1. Clone the Repo

```bash
git clone https://github.com/Otman404/local-rag-llamaindex
cd local-rag-llamaindex
```

#### 2. Build the Docker images

```bash
docker compose build
```

This will:

* Build a rag-base-image containing shared dependencies (LlamaIndex, llama-index, etc.)

* Build the api service (FastAPI backend) using Dockerfile in api/

* Build the data_ingestion service used for downloading and indexing research papers using Dockerfile in data/

#### 3. Run All Services

```bash
docker compose up ollama qdrant api
```

This starts:

* **API** server (FastAPI on port `8000`)
* **Qdrant** vector DB (port `6333`)
* **Ollama** LLM server (port `11434`)

#### 4. Download & Ingest Papers

To ingest new research papers into Qdrant:

```bash
docker compose run data_ingestion --query "LLM" --max 5 --ingest
```

`--query`: search keyword for downloading research papers from Arxiv.

`--max`: Limits the results.

`--ingest`: Ingests the downloaded papers into the Qdrant database.

This uses `arxiv` to fetch papers, chunk them with LlamaIndex, and store them into Qdrant.

> ✅ You should now be able to query the API at `http://localhost:8000`

#### Stopping & Clean Up

To stop all running containers and networks started by Docker Compose:

```bash
docker compose down
```

### Running the project manually with uv

#### Starting a Qdrant docker instance

```bash
docker run -p 6333:6333 -v ~/qdrant_storage:/qdrant/storage:z qdrant/qdrant
```

#### Setting up the environment

Inside the project folder run

```bash
# create virtual env with uv
uv venv
# activate the virtual env
source .venv/bin/activate
# install project dependencies
uv pip install ".[dev]"
```

#### Downloading & Indexing data

```bash
uv run data/data.py --query "LLM" --max 5 --ingest
```

http://127.0.0.1:8000/docs


## How to do the same in Thunder Client to view response (VSCode)

1. Open Thunder Client in VS Code:
   - Go to **Extensions → Thunder Client → Open the Thunder Client panel**.

2. Create a new request:
   - Click **“New Request”**.  
   - Choose **POST** as the HTTP method.  
   - Set the URL to:  
     [http://127.0.0.1:8000/query](http://127.0.0.1:8000/query)  
     *(replace `/query` with your actual endpoint if different)*.

3. Go to the **Body** tab:
   - Select **JSON** as the body type.  
   - Paste this payload:

     ```json
     {
       "query": "what is a robot?",
       "similarity_top_k": 3
     }
     ```

4. Click **“Send”**.  
   Thunder Client will send the POST request to your FastAPI server and display the response in the **Response** panel (status code, headers, and body).

5. You can:
   - Save the request inside Thunder Client (via the **Save** button) for later use.  
   - Duplicate it and tweak `query` or `similarity_top_k` to test different inputs.


## 🛠️ Local Development Setup (Non-Docker)

If you prefer to run the services directly on your host machine for faster debugging, follow these steps.

### 1. Start Vector Storage (Qdrant)

Ensure you have a local instance of Qdrant running. If you are using the binary version:

```bash
./qdrant
```

Default endpoint: `http://localhost:6333`

### 2. Configure Ollama LLM Server

Follow this article for info on running Hugging Face models locally.  
Create the model from your `Modelfile`:

```bash
ollama create research_assistant -f ollama/Modelfile
```

Start the model server:

```bash
ollama run research_assistant
```

Default endpoint: `http://localhost:11434`

### 3. Data Ingestion

Before querying, you must index your documents into the local Qdrant instance:

```bash
# Ensure your .env points to localhost
export EMBEDDING_MODEL="your-model-name"
uv run data/data.py
```

### 4. Start the API Server

Run the FastAPI application using the `uv` tool:

```bash
uv run fastapi api/main.py dev
```

The API will be available at: `http://localhost:8000`
   - Set the URL to:  
     [http://127.0.0.1:8000/query](http://127.0.0.1:8000/query)  
     *(replace `/query` with your actual endpoint if different)* and follow the steps as above see [Downloading & Indexing Data](#downloading--indexing-data)

#### Starting Ollama LLM server

1. Download the `.gguf` model file from Hugging Face.
2. Create a `Modelfile` containing: `FROM ./path/to/your-model.gguf`.
3. Run `ollama create <model-name> -f Modelfile` to register the model.
4. Start the model with `ollama run <model-name>`.

```bash
ollama create research_assistant -f ollama/Modelfile 
```

Start the model server

```bash
ollama run research_assistant
```

By default, Ollama runs on ```http://localhost:11434```

#### Starting the api server

```bash
uv run fastapi api/main.py dev
```
#### Requent/Response using Thunder client
![Response](images/thunderclient-response.png)
