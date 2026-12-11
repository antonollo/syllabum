# Spec Delta

## Purpose

Coordena o enfileiramento durável, o controle de concorrência, a execução assíncrona desacoplada por contrato e a consulta de progresso via polling para operações longas de pesquisa, revisão e síntese de trilhas.

## ADDED Requirements

### Requirement: Non-blocking job enlistment for long-running operations
O sistema MUST processar operações de geração inicial de proposta, revisão por feedback e síntese de trilha de forma assíncrona, respondendo imediatamente com status `202` e um identificador de job rastreável em estado `QUEUED`.

#### Scenario: Triggering proposal generation returns trackable job immediately
- **WHEN** uma operação longa de geração de proposta ou síntese é disparada pelo usuário
- **THEN** o sistema registra o job como `QUEUED` e retorna imediatamente o identificador do job sem bloquear a requisição HTTP até o término do processamento

### Requirement: Per-target concurrency lock against duplicate jobs
O sistema MUST impedir o enfileiramento simultâneo de múltiplos jobs ativos (`QUEUED` ou `RUNNING`) para o mesmo recurso-alvo.

#### Scenario: Concurrent trigger on briefing with active job
- **WHEN** o usuário dispara repetidamente uma geração ou revisão para um briefing que já possui um job `QUEUED` ou `RUNNING`
- **THEN** o sistema rejeita a duplicação com erro de conflito ou retorna a referência do job ativo sem enfileirar execução redundante

### Requirement: Step-level progress polling and failure visibility
O sistema SHALL expor o estado atual do job (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), a etapa descritiva em andamento (`current_step`), a referência ao artefato resultante em caso de sucesso e a mensagem de falha diagnosticável em caso de erro para consulta via polling.

#### Scenario: Client polls running job and observes intermediate step
- **WHEN** o cliente consulta um job em estado `RUNNING`
- **THEN** o sistema retorna `status: RUNNING` acompanhado do identificador ou rótulo da etapa atual em processamento

#### Scenario: Worker failure transitions job to FAILED and releases lock
- **WHEN** ocorre uma falha irrecuperável durante o processamento do job em background
- **THEN** o sistema marca o job como `FAILED` com registro do erro e libera o bloqueio do recurso-alvo para permitir nova tentativa futura

### Requirement: Contract-isolated learning engine boundary
O sistema MUST executar toda geração de proposta, revisão por feedback e síntese através de um contrato formal de entrada e saída independente da implementação concreta do motor de inteligência, permitindo execução determinística de teste sem alterar o protocolo de jobs ou da API.

#### Scenario: Deterministic engine fulfills contract identically to real engine
- **WHEN** o motor determinístico de validação processa um job de pesquisa, revisão ou síntese
- **THEN** o sistema valida os dados contra o mesmo esquema estrito de contrato, avança as etapas do job e persiste os artefatos de domínio com a mesma estrutura exigida do motor real de IA
