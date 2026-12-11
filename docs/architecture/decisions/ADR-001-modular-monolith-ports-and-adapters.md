# ADR-001: Topologia em Monólito Modular com Ports & Adapters (`contracts/`, `product/`, `ai_engine/`)

- **Status:** Accepted
- **Data:** 2026-12-11
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md), [design.md](../../../openspec/changes/syllabum-mvp-foundation/design.md), [async-jobs/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/async-jobs/spec.md)

---

## 1. Contexto e Problema

O desenvolvimento do Syllabum é dividido deliberadamente em duas macrofases com naturezas distintas:

1. **Fase 1 — Product Engineering (MVP atual):** modelagem de domínio, banco relacional (PostgreSQL), fila assíncrona e estado efêmero (Redis), autenticação, API REST, Frontend e suíte de testes determinísticos.
2. **Fase 2 — AI Engineering (change futura):** integração com LLMs reais, *Structured Outputs*, *Function Calling*, RAG, MCPs, *Deep Research*, orquestração de agentes, avaliações (*evals*) e observabilidade.

O problema arquitetural é **como organizar o backend Python (FastAPI) para que a Fase 1 possa ser construída, testada e validada ponta a ponta sem depender de chamadas reais a LLMs**, garantindo simultaneamente que a entrada da Fase 2 não force reescrita das rotas HTTP, do domínio de produto ou dos repositórios PostgreSQL — tudo isso mantendo a complexidade operacional controlada para um desenvolvedor individual focado em aprendizado prático.

## 2. Alternativas Consideradas

### Alternativa A — Monólito Modular com Ports & Adapters em `backend/src/`
- **Descrição:** Um único projeto Python gerenciado com `uv` em `backend/`, organizado em três pacotes com regra unidirecional estrita de dependência:
  ```text
  backend/src/
  +-- contracts/   # Schemas Pydantic v2 + Protocol LearningEnginePort (zero dependencia externa)
  +-- product/     # Dominio, casos de uso, rotas FastAPI, repos Postgres, auth, worker ARQ
  |                # -> importa contracts/, NUNCA importa internos de ai_engine/
  +-- ai_engine/   # Implementacoes de LearningEnginePort
                   # -> Fase 1: FakeLearningEngineAdapter (deterministico)
                   # -> Fase 2: Orquestracao real (LLM, RAG, MCP, Deep Research)
  ```
  Apenas a camada de composição/injeção de dependência (*composition root*) instancia o adaptador concreto de `ai_engine/` e o injeta via `LearningEnginePort`.
- **Prós:**
  - Zero overhead de rede, serialização HTTP interna, autenticação serviço-a-serviço ou múltiplos contêineres de API no Dia 1.
  - Contratos de entrada/saída tipados em Python (`contracts/`) evitam divergência entre Product e AI Engine.
  - Permite validar 100% do fluxo real (Frontend <-> API <-> Redis/ARQ <-> Postgres) na Fase 1 usando um `FakeLearningEngineAdapter` determinístico, rápido e sem custo de tokens.
  - Preserva um ponto de corte limpo caso `ai_engine/` precise virar serviço isolado no futuro.
- **Contras / Trade-offs:**
  - A fronteira entre `product/` e `ai_engine/` é lógica (em processo), não física — se não houver disciplina ou verificação automatizada de imports, um pacote pode acabar vazando detalhes internos para o outro.
  - Compartilha o mesmo runtime Python e gerenciamento de dependências (`pyproject.toml`) até eventual extração futura.

### Alternativa B — Dois Microsserviços Físicos desde o Dia 1 (`product-api` + `ai-engine-service`)
- **Descrição:** Separar fisicamente o backend de produto e o motor de IA em dois repositórios ou serviços independentes comunicando-se via HTTP/RPC ou mensageria desde a Fase 1.
- **Prós:**
  - Isolamento físico estrito de código, dependências Python (ex.: bibliotecas pesadas de IA/embeddings isoladas do servidor REST) e escalabilidade independente desde o início.
  - Facilita tratar `ai_engine/` como um laboratório totalmente separado em deploy.
- **Contras / Trade-offs:**
  - Impõe custo operacional prematuro logo na Fase 1: dois ambientes/processos de API, contratos duplicados ou pacote compartilhado versionado, autenticação entre serviços, tratamento de falhas parciais de rede e debug distribuído.
  - Desvia foco do objetivo principal da Fase 1 (dominar modelagem de domínio, Redis, ARQ e sessões) para infraestrutura de microsserviços antes de existir demanda real de escala.

### Alternativa C — Monólito Acoplado sem Fronteira Formal (chamadas diretas nas rotas/serviços)
- **Descrição:** Estruturar o FastAPI por rotas/serviços convencionais e acoplar chamadas de geração/pesquisa diretamente na camada de serviço de produto, usando *mocks* ad-hoc nos testes.
- **Prós:**
  - Menor quantidade inicial de arquivos e abstrações (`Protocol`, adaptadores e schemas dedicados de fronteira).
- **Contras / Trade-offs:**
  - Mistura regras de negócio de produto (imutabilidade, versionamento de propostas, progresso) com detalhes de prompts, provedores de LLM e ferramentas MCP.
  - Torna a transição da Fase 1 para a Fase 2 invasiva e frágil, dificultando *evals* isolados do motor de IA.

## 3. Decisão e Justificativa

**Decisão:** Adotar a **Alternativa A — Monólito Modular com Ports & Adapters (`contracts/`, `product/`, `ai_engine/`)**.

Ela entrega o melhor equilíbrio para o contexto do Syllabum: garante o isolamento formal por contrato exigido para acoplar a Fase 2 (AI Engineering) de forma limpa, sem cobrar o imposto operacional de microsserviços físicos no Dia 1 (Alternativa B) e sem abrir mão de fronteiras arquiteturais testáveis (como ocorreria na Alternativa C).

Para mitigar o principal risco da Alternativa A (erosão gradual das fronteiras internas), o projeto incluirá um teste automatizado na suíte `pytest` proibindo qualquer import de `ai_engine` dentro de `product/domain`.

## 4. Consequências

### Positivas
- A Fase 1 pode ser exercitada ponta a ponta de forma 100% determinística via `FakeLearningEngineAdapter`, mantendo o mesmo contrato Pydantic que a Fase 2 precisará honrar.
- A troca do adaptador determinístico pelo motor real de IA na Fase 2 fica confinada ao pacote `ai_engine/` e ao *composition root*.
- O aprendizado de arquitetura limpa (*Ports & Adapters*) acontece na prática sem ruído de infraestrutura distribuída.

### Negativas e Riscos Aceitos
- Dependências Python de produto e de IA coexistirão inicialmente no mesmo `pyproject.toml` (possivelmente organizadas por grupos opcionais no `uv` quando a Fase 2 começar).
- Exige disciplina contínua (e teste automatizado de arquitetura) para impedir atalhos de importação direta entre `product/` e `ai_engine/`.
- *Premissa assumida:* durante o MVP e o início da Fase 2, o tráfego e o perfil de recursos do worker ARQ rodando no mesmo codebase não exigem imagens/deploys físicos distintos para `product` e `ai_engine`.

### Condições de Revisão
- Conflitos reais de dependências nativas/pesadas (ex.: bibliotecas de ML/embeddings/GPU) que atrapalhem o build ou o tempo de startup da API de produto.
- Necessidade de escalar horizontalmente o `ai_engine/` com perfil de hardware, timeouts ou quotas completamente distintos do restante do backend.
- Crescimento para múltiplas equipes trabalhando com ciclos de deploy independentes.

## 5. Referências

- [design.md — Decisão 1: Monólito Modular com Ports & Adapters](../../../openspec/changes/syllabum-mvp-foundation/design.md)
- [specs/async-jobs/spec.md — Contract-isolated learning engine boundary](../../../openspec/changes/syllabum-mvp-foundation/specs/async-jobs/spec.md)
- Alistair Cockburn — *Hexagonal Architecture (Ports and Adapters)*
