# Spec Delta

## Purpose

Governa a captura de briefings estruturados de aprendizagem, o versionamento iterativo de propostas de escopo com roteamento inteligente de feedback, a aprovação humana como marco de congelamento do planejamento e a derivação (*fork*) de briefings.

## ADDED Requirements

### Requirement: Structured learning briefing creation
O sistema MUST permitir que o usuário autenticado crie um briefing estruturado contendo tema de estudo, objetivo prático específico, conhecimento prévio, contexto de stack/ambiente e escala desejada de projeto.

#### Scenario: User submits valid structured briefing
- **WHEN** um usuário autenticado submete um briefing com todos os campos obrigatórios preenchidos
- **THEN** o sistema persiste o briefing em estado de planejamento e dispara assincronamente a geração da primeira proposta de escopo (`v1`)

#### Scenario: Incomplete briefing rejected
- **WHEN** um usuário submete um briefing sem tema ou sem objetivo prático definido
- **THEN** o sistema rejeita a requisição com erro de validação indicando os campos ausentes e não dispara pesquisa

### Requirement: Goal-aligned and stack-aware proposal draft
Cada versão de proposta gerada SHALL apresentar uma ementa estruturada contendo o escopo resumido do projeto prático, seções ordenadas com a sequência planejada de itens tipados (`STUDY`, `ACTIVITY` e `MILESTONE`, cada um com título e objetivo curto), fontes mapeadas e exclusões explícitas de tópicos fora do objetivo, filtrados pelo nível atual, finalidade específica e stack informados no briefing.

#### Scenario: Proposal reflects user goal, structured syllabus, and explicit exclusions
- **WHEN** a geração de uma versão de proposta é concluída para um briefing focado em um caso de uso específico
- **THEN** a proposta fica disponível como `DRAFT` exibindo a grade de seções com seus itens planejados (`STUDY`, `ACTIVITY`, `MILESTONE`) alinhados à stack e ao objetivo, o resumo do projeto prático, as fontes relevantes e a lista do que foi deliberadamente deixado de fora

### Requirement: Versioned feedback loop with intelligent routing
Durante a fase de planejamento, o sistema MUST permitir que o usuário envie feedback sobre a proposta `DRAFT` atual, classificando o caminho de revisão entre edição local (`LOCAL`), busca pontual (`TARGETED`) ou nova pesquisa profunda (`DEEP_RESEARCH`) para produzir uma nova versão (`vN+1`).

#### Scenario: Minor stack adjustment resolved without full deep research
- **WHEN** o usuário envia feedback solicitando um ajuste estrutural ou de ambiente (como incluir configuração para o builder utilizado)
- **THEN** o sistema marca a versão anterior como `REJECTED`, registra o feedback e gera assincronamente a versão `vN+1` pela rota `LOCAL` ou `TARGETED` sem refazer toda a pesquisa profunda

#### Scenario: Major scope shift triggers new deep research
- **WHEN** o usuário envia feedback alterando substancialmente o foco tecnológico ou rejeitando as fontes mapeadas
- **THEN** o sistema marca a versão anterior como `REJECTED` e gera a versão `vN+1` executando a rota `DEEP_RESEARCH`

### Requirement: Explicit human approval locks planning phase
O sistema MUST exigir aprovação explícita do usuário sobre a versão `DRAFT` atual antes de iniciar a síntese da trilha e SHALL bloquear novas edições ou feedbacks no briefing após a aprovação.

#### Scenario: User approves current proposal draft
- **WHEN** o usuário aprova a versão `DRAFT` vigente de seu briefing
- **THEN** o sistema altera o status dessa versão para `APPROVED`, encerra a fase de planejamento do briefing e dispara assincronamente a síntese da trilha

#### Scenario: Feedback rejected after proposal approval
- **WHEN** o usuário tenta enviar novo feedback ou editar o escopo de um briefing cuja proposta já foi `APPROVED`
- **THEN** o sistema rejeita a operação informando que o planejamento já foi aprovado e congelado

### Requirement: Briefing fork for course correction
O sistema SHALL permitir que o usuário crie um novo briefing em planejamento derivado (*fork*) de um briefing existente, pré-preenchendo seus dados com referência à origem sem alterar o briefing ou a trilha original.

#### Scenario: User forks an existing briefing
- **WHEN** o usuário solicita derivar um novo briefing a partir de uma trilha ou briefing anterior com ajustes no objetivo ou escala
- **THEN** o sistema cria um novo briefing independente vinculado à referência de origem e inicia um novo ciclo de planejamento sem modificar a trilha original
