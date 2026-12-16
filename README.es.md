<div align="center">

# 🏍️ Motobike Seller AI

**Plataforma Políglota y Orientada a Eventos para Concesionaria de Motos con IA y Cierre Human-in-the-Loop (HITL)**

[![CI & GHCR](https://github.com/facuvgaa/motorbike-seller-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/facuvgaa/motorbike-seller-ai/actions/workflows/ci.yml)
![Java 21](https://img.shields.io/badge/Java-21%20%7C%20Spring%20Boot%204-6DB33F?logo=springboot&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12%20%7C%20LangGraph%20%7C%20FastAPI-3776AB?logo=python&logoColor=white)
![Node 24](https://img.shields.io/badge/Node.js-24%20%7C%20Fastify%205%20%7C%20TS-339933?logo=nodedotjs&logoColor=white)
![React 19](https://img.shields.io/badge/React-19%20%7C%20Vite%20%7C%20Tailwind%20v4-61DAFB?logo=react&logoColor=black)
![Kafka](https://img.shields.io/badge/Apache%20Kafka-KRaft-231F20?logo=apachekafka&logoColor=white)
![Langfuse](https://img.shields.io/badge/Observability-Langfuse%20v5-7C3AED)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Router%20Model-FFD21E?logoColor=black)](https://huggingface.co/facuvgaa/qwen-intent-security-router-motorbike)

[🇬🇧 English](./README.md) | **🇪🇸 Español**

</div>

---

## Descripción General

**Motobike Seller AI** es una plataforma de microservicios pensada para producción que automatiza el asesoramiento comercial de una concesionaria de motos en Argentina: cotización en tiempo real (contado, tarjeta de crédito sin anticipo ni recibo, o financiación propia de la agencia), lectura OCR de recibos de sueldo en PDF/imagen, reserva atómica de stock y cierre asistido **Human-in-the-Loop (HITL)** para vendedores humanos (*closers*).

Construida con **Arquitectura Hexagonal (Puertos y Adaptadores)**, **CQRS**, **Patrón Claim Check sobre Apache Kafka**, **Model Context Protocol (MCP sobre SSE)**, **streaming real token por token**, **autenticación aislada en dos bases PostgreSQL separadas** y **observabilidad completa con Langfuse v5** — cerrando una venta completa de punta a punta (incluyendo OCR VLM del recibo + llamadas MCP + resumen ejecutivo HITL) por **~USD 0,019**.

---

## Arquitectura del Sistema

```mermaid
flowchart LR
    subgraph Clients["Aplicaciones Frontend (Nginx + React 19)"]
        FC["frontend-client (:5173)<br/>Chat Cliente + Tarjetas Interactivas"]
        FH["frontend-closer (:5174)<br/>Bitácora Closer HITL"]
    end

    subgraph Edge["BFF & Frontera de Seguridad"]
        GW["gateway (:8000)<br/>Node 24 + Fastify 5"]
        OL["Ollama (:11434)<br/>Router Qwen2.5-1.5B fine-tuneado<br/>(Solo Turno 1)"]
        DB1[("clients_auth_db<br/>Postgres :5433")]
        DB2[("closers_auth_db<br/>Postgres :5434")]
    end

    subgraph EventPipeline["Pipeline Asíncrono de Visión (Claim Check)"]
        VAPI["vision API (:8002)<br/>FastAPI"]
        S3[("MinIO / AWS S3<br/>PDFs e Imágenes")]
        KF{{"Apache Kafka (KRaft)<br/>vision.requests / vision.results"}}
        VW["vision-worker<br/>PyMuPDF + Bedrock VLM"]
    end

    subgraph CoreAI["Agente Vendedor & Core de Dominio"]
        SELL["sell_ai (:8003)<br/>LangGraph ReAct 6 Nodos<br/>Streaming SSE por Token"]
        RD[("Redis :6379<br/>Sesión Caliente + DealDraft")]
        MOTO["moto-ai (:8080)<br/>Java 21 + Spring Boot 4<br/>Spring AI MCP Server (SSE)"]
        DBMAIN[("motobike_db<br/>Postgres :5432")]
        HITL["hitl (:8004)<br/>Bitácora Closer + S3 Presign<br/>+ Resumen Ejecutivo IA"]
    end

    subgraph Cloud["IA Externa & Observabilidad"]
        BR["AWS Bedrock Mantle<br/>Qwen3-235B y Qwen3-VL-235B"]
        LF["Langfuse v5<br/>Trazas, TTFT y Costo USD"]
    end

    FC -->|"Client JWT + SSE"| GW
    FH -->|"Closer JWT"| GW
    GW --> DB1
    GW --> DB2
    GW -->|"Intención Turno 1 y firewall"| OL
    GW -->|"POST /api/chat (multipart)"| VAPI
    GW -->|"POST /api/chat/stream (SSE)"| SELL
    GW -->|"API Bitácora Closer"| HITL

    VAPI --> S3
    VAPI --> KF
    KF --> VW
    VW --> S3
    VW --> BR
    VW --> KF

    KF --> SELL
    SELL --> RD
    SELL --> DBMAIN
    SELL -->|"MCP sobre SSE"| MOTO
    SELL --> BR
    MOTO --> DBMAIN

    HITL --> MOTO
    HITL --> SELL
    HITL --> S3
    HITL --> BR

    SELL -.->|"Trazas OTel"| LF
    VW -.->|"Trazas OTel"| LF
    HITL -.->|"Trazas OTel"| LF
```

---

## Capturas de Pantalla

### 1. Bitácora Human-in-the-Loop para Closers (`frontend-closer`)
Los vendedores humanos inician sesión contra su base aislada (`closers_auth_db`) y revisan cada reserva generada por la IA con un **Resumen Ejecutivo IA**, desglose completo de puesta en calle (lista + patentamiento + formularios), sueldo neto verificado por Visión, **visor embebido del PDF prefirmado en S3 (SigV4)**, historial completo del chat en Markdown y botones de **Aprobar / Rechazar (devolviendo +1 al stock automáticamente)** firmados con el JWT del closer.

<p align="center">
  <img src="./screenshots/humaninloop.jpeg" alt="Bitácora HITL Closer - Resumen Ejecutivo IA y Datos del Cliente" width="100%" />
</p>

<p align="center">
  <img src="./screenshots/humaninloop2.jpeg" alt="Bitácora HITL Closer - Visor PDF S3 Embebido, Chat Completo y Decisión de Cierre" width="100%" />
</p>

### 2. Observabilidad de Punta a Punta y Costo por Venta (`Langfuse v5`)
Los tres servicios de IA comparten `session_id = chat_id`. Una venta cerrada completa de 12 trazas (turnos en streaming de `sell_ai` + OCR VLM de `vision` + `mcp.create_sales_lead` + `hitl.executive_summary`) cuesta **USD 0,019 en total**, reduciendo el turno de cierre de **17,5 s a 8,7 s** gracias a la memoria de trabajo `DealDraft` y ventana deslizante de 6 mensajes.

<p align="center">
  <img src="./screenshots/langfuse.png" alt="Trazas de Sesión en Langfuse, Tokens, TTFT y Costo en USD por Venta" width="100%" />
</p>

### 3. Observabilidad de Infraestructura, Seguridad y Logs (`Prometheus + Grafana + Loki`)
Overlay versionado como código ([`docker-compose.obs.yml`](./docker-compose.obs.yml)) que recolecta métricas **RED** (`/metrics` en Node/FastAPI y `/actuator/prometheus` en Spring Boot), lag de consumidores de **Kafka** (`kafka-exporter`), estado del host (`node-exporter`), bloqueos anti-abuso/Kill Switch diario en Redis y **logs centralizados en vivo de los 21 contenedores** con **Loki + Promtail**.

<p align="center">
  <img src="./screenshots/grafana.png" alt="Dashboard de Grafana con Estado de Microservicios, Turnos LLM vs Kill Switch, RED, Kafka Lag y Logs en Loki" width="100%" />
</p>

---

## Microservicios y Stack Tecnológico

| Servicio | Stack | Puerto | Responsabilidad |
| --- | --- | --- | --- |
| **`routing/`** | [`Qwen2.5-1.5B-Instruct` fine-tuneado (GGUF Q4_K_M)](https://huggingface.co/facuvgaa/qwen-intent-security-router-motorbike) + Ollama | `11434` | Clasificación de intención en Turno 1 (`CONSULTA_SIMPLE`, `COTIZACION`, `RECLAMO`, `ADVERSARIAL_O_EXTRACCION`) y firewall contra prompt injection (descarga automática desde Hugging Face al primer arranque) |
| **`gateway/`** | Node.js 24 · TypeScript · Fastify 5 · Vitest | `8000` | BFF de entrada única, Auth Dual-DB aislada (`scrypt` + JWT secrets/audiences separados Cliente vs Closer), sticky routing y proxy SSE |
| **`moto-ai/`** | Java 21 · Spring Boot 4.2 · Spring AI MCP Server (SSE) · JPA | `8080` | Catálogo de motos, sistema francés (`CREDIT_CARD` sin anticipo ni recibo vs `AGENCY_FINANCING` con recibo y anticipo), gastos de patentamiento, reserva con bloqueo pesimista (`SELECT FOR UPDATE`) e idempotencia estricta (`idempotencyKey`) |
| **`vision/`** | Python 3.12 · FastAPI · Kafka · MinIO/S3 · PyMuPDF | `8002` | API de ingesta (Claim Check) + worker Kafka que renderiza PDFs multipágina y extrae datos estructurados vía `qwen.qwen3-vl-235b-a22b-instruct` |
| **`sell_ai/`** | Python 3.12 · LangGraph · FastAPI · Redis · PostgreSQL · Kafka | `8003` | Grafo ReAct 100% async de 6 nodos con guardrails deterministas, ficha viva `DealDraft`, llamadas MCP en paralelo (`asyncio.gather`) y streaming SSE token por token (incluso en respuestas asíncronas post-PDF) |
| **`hitl/`** | Python 3.12 · FastAPI · Boto3 · Bedrock Mantle | `8004` | Agregador de Bitácora Closer: combina leads de `moto-ai` + chats de `sell_ai` + URLs prefirmadas S3 (10 min TTL) + resúmenes IA cacheados |
| **`frontend-client/`** | React 19 · TypeScript · Vite · Tailwind v4 · Nginx | `5173` | Registro/login de clientes, chat puro con tarjetas interactivas de motos, carga de PDF/fotos, Markdown y streaming SSE |
| **`frontend-closer/`** | React 19 · TypeScript · Vite · Tailwind v4 · Nginx | `5174` | Login exclusivo de closers y panel HITL con auto-refresh, visor PDF/imagen embebido y aprobación/rechazo auditado por JWT |

---

## Decisiones Técnicas Destacadas

- **Arquitectura Hexagonal y CQRS en todos los servicios:** Entidades de dominio, calculadores financieros, puertos y prompts de negocio permanecen desacoplados de la infraestructura (HTTP, Kafka, Redis, JPA, Bedrock, S3).
- **Concurrencia e Idempotencia Real:** `moto-ai` impide sobreventa del último stock con `PESSIMISTIC_WRITE` (`SELECT ... FOR UPDATE`), `@Version` optimista y constraint `UNIQUE` en `idempotencyKey`, verificados con tests concurrentes multi-hilo en JUnit 5.
- **Guardrails Deterministas en Código (no solo prompts):**
  - *Cortocircuito de documentos ilegibles:* evita gastar tokens en Bedrock cuando `vision` reporta `NO_LEGIBLE` o error técnico.
  - *Cero sueldos inventados:* `netSalaryArs` se inyecta exclusivamente desde el estado verificado por `vision`, nunca desde argumentos del LLM.
  - *Validación estricta de identidad, contacto y recibo:* bloquea `create_sales_lead` antes de reservar stock si falta nombre, DNI, teléfono/email real (rechazando IDs falsos `chat-*`) o recibo de sueldo verificado (solo exigido en `AGENCY_FINANCING`; `CREDIT_CARD` y contado pasan directo).
  - *Consistencia de `motorbikeId`:* valida el ID solicitado contra el catálogo consultado en la charla antes de reservar stock.
- **Ingeniería de Latencia y Costos:**
  - *Sticky Routing solo en Turno 1:* Ollama `qwen-router` clasifica solo clientes nuevos; los turnos siguientes de una venta activa saltan Ollama en $O(1)$ con chequeo regex de seguridad.
  - *Memoria de Trabajo `DealDraft` + Ventana de 6 Mensajes:* persiste en Redis la moto elegida, modalidad, cuotas y catálogo visto para cerrar sin repetir búsquedas ni enviar historiales gigantes.
  - *Streaming Real Token por Token:* emite tokens en vivo desde Bedrock Mantle y estados de herramientas MCP (*"Consultando catálogo..."*, *"Calculando cuotas..."*, *"Registrando tu reserva..."*) a través de Fastify y Nginx (`proxy_buffering off`), tanto en texto como en respuestas post-PDF desde Kafka.
- **Aislamiento Total de Autenticación:** Clientes y Closers viven en **dos bases PostgreSQL físicamente separadas** (`clients_auth_db` y `closers_auth_db`) con secretos y audiencias JWT distintos (`aud: "client"` vs `aud: "closer"`), devolviendo `401` ante cualquier acceso cruzado.

---

## Arranque Rápido (Stack Completo en Docker)

### 1. Requisitos Previos
- Docker Engine + Docker Compose v2
- API key de AWS Bedrock Mantle (`BEDROCK_API_KEY`)
- *(Opcional)* Keys de [Langfuse](https://cloud.langfuse.com) para trazas y costos USD en vivo
- El modelo router fine-tuneado ([`facuvgaa/qwen-intent-security-router-motorbike`](https://huggingface.co/facuvgaa/qwen-intent-security-router-motorbike)) se **descarga automáticamente desde Hugging Face** al primer arranque de Ollama y queda cacheado en el volumen `ollama_data`

### 2. Configurar Variables de Entorno
```bash
cp .env.example .env
# Completá tu BEDROCK_API_KEY (y opcionalmente LANGFUSE_*)
```

### 3. Levantar los 15 Contenedores
```bash
docker compose -f docker-compose.yml -f docker-compose.apps.yml up -d --build
```
*(Si ya tenés Ollama corriendo en tu host en el puerto `11434`, ejecutá con `OLLAMA_HOST_PORT=11435`.)*

### 4. Accesos
- **App Chat Clientes:** `http://localhost:5173` *(creá tu usuario desde "Crear cuenta")*
- **Bitácora Closers HITL:** `http://localhost:5174` *(supervisor precargado: `closer@motobike.com` / `Closer123!`)*
- **Health del Gateway:** `http://localhost:8000/api/health`
- **Consola MinIO:** `http://localhost:9001`

---

## Pipeline CI/CD (GitHub Actions + GHCR)

Cada push y Pull Request dispara **8 jobs paralelos de verificación** seguidos de una **matriz de compilación y publicación de las 7 imágenes Docker inmutables** en GitHub Container Registry (`ghcr.io`):

- `vision-tests` (17 tests pytest)
- `sell-ai-tests` (12 tests pytest)
- `hitl-tests` (7 tests pytest)
- `gateway-tests` (build TypeScript + 7 tests Vitest)
- `frontend-client-build` y `frontend-closer-build` (`tsc --noEmit` + bundles de producción Vite)
- `moto-ai-tests` (Java 21 + 12 tests JUnit 5 de concurrencia, idempotencia y financiación)
- `compose-validate` (`docker-compose.yml` + `docker-compose.apps.yml`)
- `build-and-push-images` (7 imágenes multi-stage etiquetadas con `sha-<commit>`, rama y `latest` en `main`)

---

## Autor

Desarrollado por **Walter Facundo Vega** — [@facuvgaa](https://github.com/facuvgaa)
