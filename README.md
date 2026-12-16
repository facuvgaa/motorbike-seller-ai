<div align="center">

# 🏍️ Motobike Seller AI

**Polyglot, Event-Driven AI Motorcycle Dealership Platform with Human-in-the-Loop (HITL) Closing**

[![CI & GHCR](https://github.com/facuvgaa/motorbike-seller-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/facuvgaa/motorbike-seller-ai/actions/workflows/ci.yml)
![Java 21](https://img.shields.io/badge/Java-21%20%7C%20Spring%20Boot%204-6DB33F?logo=springboot&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12%20%7C%20LangGraph%20%7C%20FastAPI-3776AB?logo=python&logoColor=white)
![Node 24](https://img.shields.io/badge/Node.js-24%20%7C%20Fastify%205%20%7C%20TS-339933?logo=nodedotjs&logoColor=white)
![React 19](https://img.shields.io/badge/React-19%20%7C%20Vite%20%7C%20Tailwind%20v4-61DAFB?logo=react&logoColor=black)
![Kafka](https://img.shields.io/badge/Apache%20Kafka-KRaft-231F20?logo=apachekafka&logoColor=white)
![Langfuse](https://img.shields.io/badge/Observability-Langfuse%20v5-7C3AED)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Router%20Model-FFD21E?logoColor=black)](https://huggingface.co/facuvgaa/qwen-intent-security-router-motorbike)

**🇬🇧 English** | [🇪🇸 Español](./README.es.md)

</div>

---

## Overview

**Motobike Seller AI** is a production-oriented microservices platform that automates end-to-end motorcycle sales advisory, real-time financing calculations, pay-stub PDF/image OCR verification, atomic stock reservation, and **Human-in-the-Loop (HITL)** deal closing for an Argentine motorcycle dealership.

Built with strict **Hexagonal Architecture (Ports & Adapters)**, **CQRS**, **Event-Driven Claim Check Pattern**, **Model Context Protocol (MCP over SSE)**, **real-time token streaming**, **isolated Dual-DB Authentication**, and **full OpenTelemetry/Langfuse cost observability** — closing an entire multi-turn sale (including PDF VLM OCR + ReAct tool calling + HITL executive summary) for **~$0.019 USD**.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Clients["Frontend Apps (Nginx + React 19)"]
        FC["frontend-client (:5173)<br/>Client Chat + Interactive Cards"]
        FH["frontend-closer (:5174)<br/>HITL Closer Bitácora"]
    end

    subgraph Edge["BFF & Security Boundary"]
        GW["gateway (:8000)<br/>Node 24 + Fastify 5"]
        OL["Ollama (:11434)<br/>Fine-tuned Qwen2.5-1.5B Router<br/>(Turn 1 only)"]
        DB1[("clients_auth_db<br/>Postgres :5433")]
        DB2[("closers_auth_db<br/>Postgres :5434")]
    end

    subgraph EventPipeline["Async Vision Pipeline (Claim Check)"]
        VAPI["vision API (:8002)<br/>FastAPI"]
        S3[("MinIO / AWS S3<br/>PDF & Image Store")]
        KF{{"Apache Kafka (KRaft)<br/>vision.requests / vision.results"}}
        VW["vision-worker<br/>PyMuPDF + Bedrock VLM"]
    end

    subgraph CoreAI["Sales Agent & Domain Core"]
        SELL["sell_ai (:8003)<br/>LangGraph 6-Node ReAct<br/>SSE Token Streaming"]
        RD[("Redis :6379<br/>Hot Session + DealDraft")]
        MOTO["moto-ai (:8080)<br/>Java 21 + Spring Boot 4<br/>Spring AI MCP Server (SSE)"]
        DBMAIN[("motobike_db<br/>Postgres :5432")]
        HITL["hitl (:8004)<br/>Closer Bitácora + S3 Presign<br/>+ AI Summary"]
    end

    subgraph Cloud["External AI & Observability"]
        BR["AWS Bedrock Mantle<br/>Qwen3-235B & Qwen3-VL-235B"]
        LF["Langfuse v5<br/>Traces, TTFT & USD Cost"]
    end

    FC -->|"Client JWT + SSE"| GW
    FH -->|"Closer JWT"| GW
    GW --> DB1
    GW --> DB2
    GW -->|"Turn 1 intent & firewall"| OL
    GW -->|"POST /api/chat (multipart)"| VAPI
    GW -->|"POST /api/chat/stream (SSE)"| SELL
    GW -->|"Closer Bitácora API"| HITL

    VAPI --> S3
    VAPI --> KF
    KF --> VW
    VW --> S3
    VW --> BR
    VW --> KF

    KF --> SELL
    SELL --> RD
    SELL --> DBMAIN
    SELL -->|"MCP over SSE"| MOTO
    SELL --> BR
    MOTO --> DBMAIN

    HITL --> MOTO
    HITL --> SELL
    HITL --> S3
    HITL --> BR

    SELL -.->|"OTel traces"| LF
    VW -.->|"OTel traces"| LF
    HITL -.->|"OTel traces"| LF
```

---

## Screenshots

### 1. Human-in-the-Loop Closer Dashboard (`frontend-closer`)
Closers log in via an isolated auth database (`closers_auth_db`) and review each AI-qualified reservation with an **AI Executive Summary**, full on-road pricing breakdown (list price + registration + forms), verified net salary from Vision, embedded **SigV4 presigned PDF viewer**, full Markdown chat transcript, and **JWT-signed Approve / Reject (+1 automatic stock release)** controls.

<p align="center">
  <img src="./screenshots/humaninloop.jpeg" alt="HITL Closer Dashboard - AI Executive Summary and Client Data" width="100%" />
</p>

<p align="center">
  <img src="./screenshots/humaninloop2.jpeg" alt="HITL Closer Dashboard - Embedded S3 PDF Viewer, Full Transcript, and Closing Decision" width="100%" />
</p>

### 2. End-to-End Observability & Cost per Sale (`Langfuse v5`)
Every microservice shares `session_id = chat_id`. A full 12-trace closed sale (`sell_ai` streaming turns + `vision` PDF VLM OCR + `mcp.create_sales_lead` + `hitl.executive_summary`) costs **$0.019 USD** total, with closing latency cut from **17.5s down to 8.7s** via `DealDraft` working memory and 6-message sliding history windowing.

<p align="center">
  <img src="./screenshots/langfuse.png" alt="Langfuse Session Tracing, Token Usage, TTFT, and USD Cost per Sale" width="100%" />
</p>

### 3. Infrastructure, Security & Centralized Logs (`Prometheus + Grafana + Loki`)
Observability-as-Code overlay ([`docker-compose.obs.yml`](./docker-compose.obs.yml)) scraping **RED** metrics (`/metrics` on Node/FastAPI and `/actuator/prometheus` on Spring Boot), **Kafka** consumer lag (`kafka-exporter`), host telemetry (`node-exporter`), Redis anti-abuse blocks & daily LLM Kill Switch usage, plus **live centralized logs across all 21 containers** via **Loki + Promtail**.

<p align="center">
  <img src="./screenshots/grafana.png" alt="Grafana Dashboard showing Microservices Health, Daily LLM Kill Switch, RED Metrics, Kafka Lag, and Loki Live Logs" width="100%" />
</p>

---

## Microservices & Stack

| Service | Stack | Port | Responsibility |
| --- | --- | --- | --- |
| **`routing/`** | Fine-tuned [`Qwen2.5-1.5B-Instruct` (GGUF Q4_K_M)](https://huggingface.co/facuvgaa/qwen-intent-security-router-motorbike) + Ollama | `11434` | Turn-1 intent classification (`CONSULTA_SIMPLE`, `COTIZACION`, `RECLAMO`, `ADVERSARIAL_O_EXTRACCION`) & prompt-injection firewall (auto-downloaded from Hugging Face on first boot) |
| **`gateway/`** | Node.js 24 · TypeScript · Fastify 5 · Vitest | `8000` | Single-entry BFF, isolated Dual-DB Auth (`scrypt` + separate Client/Closer JWT secrets & audiences), Turn-1 sticky routing, SSE proxy |
| **`moto-ai/`** | Java 21 · Spring Boot 4.2 · Spring AI MCP Server (SSE) · JPA | `8080` | Motorbike catalog, French-system financing (`CREDIT_CARD` vs `AGENCY_FINANCING`), Argentine on-road registration costs, HITL sales leads with `PESSIMISTIC_WRITE` (`SELECT FOR UPDATE`) stock locking & strict `idempotencyKey` |
| **`vision/`** | Python 3.12 · FastAPI · Kafka · MinIO/S3 · PyMuPDF | `8002` | Claim Check ingestion API + async Kafka worker rendering multi-page PDFs and extracting structured data via `qwen.qwen3-vl-235b-a22b-instruct` |
| **`sell_ai/`** | Python 3.12 · LangGraph · FastAPI · Redis · PostgreSQL · Kafka | `8003` | 6-node async ReAct workflow with deterministic guardrails, `DealDraft` working memory, parallel MCP tool execution (`asyncio.gather`), real token-by-token SSE (including post-PDF Kafka replies) |
| **`hitl/`** | Python 3.12 · FastAPI · Boto3 · Bedrock Mantle | `8004` | Closer Bitácora aggregator: merges `moto-ai` leads + `sell_ai` transcripts + 10-min SigV4 S3 presigned URLs + cached AI executive summaries |
| **`frontend-client/`** | React 19 · TypeScript · Vite · Tailwind v4 · Nginx | `5173` | Client registration/login, pure chat UI with interactive motorbike cards, PDF/image upload, live Markdown & SSE streaming |
| **`frontend-closer/`** | React 19 · TypeScript · Vite · Tailwind v4 · Nginx | `5174` | Closer-only login & HITL Bitácora dashboard with auto-refresh, embedded PDF/image viewer, and JWT-signed Approve/Reject workflow |

---

## Key Engineering Highlights

- **Hexagonal Architecture & CQRS Everywhere:** Domain entities, calculators, ports, and business prompts stay strictly isolated from infrastructure adapters (HTTP, Kafka, Redis, JPA, Bedrock, S3).
- **Concurrency & Idempotency Guarantees:** `moto-ai` prevents overselling the last motorbike in stock using `PESSIMISTIC_WRITE` (`SELECT ... FOR UPDATE`) combined with `@Version` optimistic locking and a `UNIQUE` database `idempotencyKey` constraint verified under multi-threaded JUnit stress tests.
- **Deterministic Agent Guardrails (Not Just Prompt Engineering):**
  - *Unreadable document short-circuit:* skips LLM/MCP spend when `vision` flags `NO_LEGIBLE` or technical error.
  - *Zero hallucinated salaries:* `netSalaryArs` is injected strictly from Vision-verified session state — never accepted from LLM tool arguments.
  - *Mandatory identity, real contact & pay stub:* blocks `create_sales_lead` before reserving stock if name, DNI, real phone/email (rejecting fake `chat-*` IDs), or verified pay stub (for `AGENCY_FINANCING` only; `CREDIT_CARD` & cash bypass pay-stub requirement) is missing.
  - *Catalog ID consistency:* validates requested `motorbikeId` against `catalog_seen` before reserving stock.
- **Latency & Cost Engineering:**
  - *Turn-1 Sticky Routing:* Ollama `qwen-router` runs only on new conversations; active sales turns bypass Ollama in $O(1)$ time with a regex security check.
  - *`DealDraft` Working Memory + 6-Message Windowing:* persists chosen bike, financing terms, and catalog IDs in Redis so closing turns jump straight to `create_sales_lead` without re-searching.
  - *End-to-End Real Token Streaming:* streams AWS Bedrock Mantle tokens + live MCP tool status pills (`Consultando catálogo...`, `Calculando cuotas...`, `Registrando tu reserva...`) through Fastify & Nginx (`proxy_buffering off`) on both text turns and async post-PDF Kafka turns.
- **Strict Role & Credential Isolation:** Client and Closer sessions live in **two physically separate PostgreSQL databases** (`clients_auth_db` and `closers_auth_db`) signed with distinct JWT secrets and audiences (`aud: "client"` vs `aud: "closer"`), returning `401` on any cross-role access.

---

## Quick Start (Full Docker Stack)

### 1. Prerequisites
- Docker Engine + Docker Compose v2
- An AWS Bedrock Mantle API key (`BEDROCK_API_KEY`)
- *(Optional)* [Langfuse](https://cloud.langfuse.com) keys for live tracing & USD cost dashboards
- The fine-tuned router model ([`facuvgaa/qwen-intent-security-router-motorbike`](https://huggingface.co/facuvgaa/qwen-intent-security-router-motorbike)) is **automatically pulled from Hugging Face** by Ollama on first startup (and cached in the `ollama_data` volume)

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your BEDROCK_API_KEY (and optional LANGFUSE_* keys)
```

### 3. Boot All 15 Containers
```bash
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build
```
*(If you already run Ollama locally on port `11434`, prefix with `OLLAMA_HOST_PORT=11435`.)*

### 4. Access the Platform
- **Client Chat App:** `http://localhost:5173` *(register a new client account in the UI)*
- **Closer HITL Dashboard:** `http://localhost:5174` *(default seeded supervisor: `closer@motobike.com` / `Closer123!`)*
- **Gateway Health:** `http://localhost:8000/api/health`
- **MinIO Console:** `http://localhost:9001`

---

## CI/CD Pipeline (GitHub Actions + GHCR)

Every push and PR executes **8 parallel verification jobs** followed by a **7-service immutable Docker image build & publish matrix** to GitHub Container Registry (`ghcr.io`):

- `vision-tests` (17 pytest tests)
- `sell-ai-tests` (12 pytest tests)
- `hitl-tests` (7 pytest tests)
- `gateway-tests` (TypeScript build + 7 Vitest tests)
- `frontend-client-build` & `frontend-closer-build` (`tsc --noEmit` + Vite prod bundles)
- `moto-ai-tests` (Java 21 + 12 JUnit 5 concurrency, idempotency & financing tests)
- `compose-validate` (`docker-compose.yml` + `docker-compose.apps.yml`)
- `build-and-push-images` (7 multi-stage images tagged with `sha-<commit>`, branch ref, and `latest` on `main`)

---

## Author

Built by **Walter Facundo Vega** — [@facuvgaa](https://github.com/facuvgaa)
