# ADR-002: Modelo de Conteúdo *Contextual Bridge* e Hierarquia `Section -> SectionItem`

- **Status:** Accepted
- **Data:** 2026-12-11
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-003](./ADR-003-post-approval-immutability-and-sequential-section-gating.md), [briefing-and-proposals/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/briefing-and-proposals/spec.md), [learning-paths/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/learning-paths/spec.md), [design.md](../../../openspec/changes/syllabum-mvp-foundation/design.md)

---

## 1. Contexto e Problema

O Syllabum precisa gerar trilhas de aprendizado para programadores que resolvam duas dores simultâneas:

1. **Qualidade e legalidade do conteúdo curado:** as trilhas combinam fontes abertas (documentações oficiais, RFCs, repositórios) com fontes fechadas ou pagas (cursos da Udemy, Rocketseat, livros), filtradas pelo conhecimento prévio, objetivo prático específico e stack do usuário. Não é aceitável violar *paywalls*/direitos autorais nem gerar apostilas genéricas prolixas estilo "ChatGPT".
2. **Experiência estruturada de estudo:** após o briefing, o usuário precisa revisar uma ementa navegável antes de aprovar o escopo e, após a aprovação, estudar em uma estrutura familiar estilo curso — com **seções** contendo conteúdos específicos ordenados, atividades práticas intermediárias e entregas do projeto prático.

A decisão envolve dois eixos acoplados: **qual modelo de conteúdo entregar** e **qual hierarquia de dados adotar para representar seções, conteúdos, atividades e recursos**.

## 2. Alternativas Consideradas

### Eixo 1 — Modelo de Conteúdo da Trilha

#### Alternativa 1A — *Pointer-First* (Curadoria Pura de Links e Roteiro)
- **Descrição:** A trilha gera apenas o roteiro de projeto e ponteiros externos (links de docs e indicações de seções de cursos), sem texto conceitual sintetizado.
- **Prós:**
  - Baixo custo de geração e zero risco de gerar texto prolixo ou redundante.
  - Tratamento uniforme entre fontes abertas e pagas.
- **Contras / Trade-offs:**
  - Reduz o produto a uma lista comentada de links, entregando experiência fria e desconectada do caso de uso específico do briefing.
  - Esvazia o papel prático de RAG e ancoragem documental no laboratório da Fase 2 (AI Engineering).

#### Alternativa 1B — *Content-First* (Lições Completas Geradas pela IA)
- **Descrição:** A IA redige aulas completas e autocontidas para cada tópico da trilha.
- **Prós:**
  - Experiência centralizada dentro da plataforma sem depender de fontes externas.
- **Contras / Trade-offs:**
  - Alto risco de produzir "apostilões estilo ChatGPT" superficiais ou desatualizados.
  - Custo elevado de tokens/latência na Fase 2 e assimetria insolúvel frente a cursos pagos protegidos por direitos autorais.

#### Alternativa 1C — *Contextual Bridge* (`INGESTED_SOURCE` vs. `CURATED_REFERENCE`)
- **Descrição:** A espinha dorsal é o projeto prático acompanhado de **pontes conceituais curtas** conectando a teoria ao caso de uso específico do aluno, com distinção explícita no schema entre:
  - `INGESTED_SOURCE`: fontes abertas elegíveis para indexação e ancoragem via RAG na Fase 2;
  - `CURATED_REFERENCE`: fontes fechadas/pagas onde se armazena apenas metadados públicos e o **recorte cirúrgico** de seções/aulas relevantes ao objetivo do aluno.
- **Prós:**
  - Entrega experiência personalizada sem cair em "apostilão" e respeita a fronteira legal/técnica de cursos pagos.
  - Prepara um caso de uso real e honesto para RAG na Fase 2 (ancorar pontes conceituais em `INGESTED_SOURCE`).
- **Contras / Trade-offs:**
  - Exige modelagem explícita de dois tipos de recursos e critérios claros de avaliação na Fase 2 para manter as pontes curtas e fiéis às fontes.

---

### Eixo 2 — Hierarquia Estrutural da Proposta e da Trilha

#### Alternativa 2A — Hierarquia Grossa (`Path -> Module -> [1 bridge, Milestones, Resources soltos]`)
- **Descrição:** Cada módulo tem uma única ponte conceitual, uma lista plana de recursos e uma lista de milestones (progresso apenas em milestones).
- **Prós:**
  - Menos tabelas e endpoints no MVP.
- **Contras / Trade-offs:**
  - Não representa a ordem pedagógica passo a passo de um curso (intercalando conteúdos, exercícios rápidos e entregas).
  - Deixa recursos soltos no módulo em vez de amarrados ao tópico exato em que devem ser estudados.

#### Alternativa 2B — Seções com Lista Ordenada de Itens Tipados (`Section -> SectionItem[STUDY | ACTIVITY | MILESTONE]`)
- **Descrição:** Espelha a anatomia de um curso em duas etapas coerentes:
  - **Na `ProposalVersion` (`DRAFT`):** ementa leve (`sections -> planned_items` com `item_type`, título e objetivo curto, além de resumo do projeto, fontes mapeadas e exclusões explícitas).
  - **Na `LearningPath` sintetizada:** cada `Section` (`order_index`) possui uma sequência ordenada única de `SectionItem` discriminados por `item_type`:
    - `STUDY`: ponte conceitual curta + `item_resources` (`INGESTED_SOURCE` / `CURATED_REFERENCE`);
    - `ACTIVITY`: exercício prático guiado + critérios curtos de verificação;
    - `MILESTONE`: entrega marco do projeto prático + critérios de pronto.
  ```text
  LearningPath
    +-- Section (1..N, order_index)
          +-- SectionItem (1..M, order_index, item_type)
                |-- STUDY     -> conceptual_bridge + item_resources[]
                |-- ACTIVITY  -> instructions + verification_criteria
                +-- MILESTONE -> acceptance_criteria (entrega do projeto)
  ```
- **Prós:**
  - Permite ordenação intercalada natural (`Estudo -> Estudo -> Atividade -> Milestone`) e progresso unificado em uma única tabela (`item_progress`).
  - Amarra cada recurso diretamente ao item `STUDY` correspondente.
  - Encaixa muito bem em *Structured Outputs* (Pydantic) na Fase 2.
- **Contras / Trade-offs:**
  - A tabela `section_items` possui colunas específicas por tipo que ficam nulas em outros tipos (ex.: `conceptual_bridge` nulo em `MILESTONE`), exigindo validação consistente na camada de domínio/Pydantic e *check constraints* ou disciplina de schema.

#### Alternativa 2C — Tabelas Relacionais Separadas por Tipo (`section_lessons`, `section_activities`, `section_milestones`)
- **Descrição:** Persistir cada tipo de unidade em sua própria tabela física sem colunas nulas entre tipos.
- **Prós:**
  - Normalização relacional estrita por tipo de entidade.
- **Contras / Trade-offs:**
  - Quebra a ordenação intercalada natural dentro da seção (exigindo uma tabela adicional de ordenação polimórfica e `UNION`/joins complexos) e fragmenta o registro de progresso do aluno.

## 3. Decisão e Justificativa

**Decisão:** Adotar **Alternativa 1C (*Contextual Bridge*)** combinada com **Alternativa 2B (`Section -> SectionItem[STUDY | ACTIVITY | MILESTONE]`)**.

Essa combinação resolve simultaneamente o posicionamento do produto (evitar tanto lista seca de links quanto "apostilão do ChatGPT", respeitando cursos pagos) e a usabilidade esperada pelo estudante (ementa clara antes da aprovação; grade sequencial estilo curso após a aprovação), mantendo um modelo de dados simples de ordenar, consultar e validar via *Structured Outputs* na Fase 2.

## 4. Consequências

### Positivas
- Continuidade direta entre o que o aluno aprova na ementa (`ProposalVersion`) e o que ele consome na trilha sintetizada (`LearningPath`), sem gastar geração detalhada antes da aprovação.
- Cada recurso (`INGESTED_SOURCE` ou `CURATED_REFERENCE`) é apresentado exatamente no item `STUDY` onde faz sentido.
- Progresso do aluno fica unificado em uma única camada (`item_progress`) para estudos, atividades e milestones.

### Negativas e Riscos Aceitos
- `section_items` carrega colunas opcionais por `item_type`; erros de consistência precisam ser barrados nos schemas Pydantic (`src/contracts/`) e na camada de domínio.
- A qualidade pedagógica real de manter pontes curtas e recortes precisos de cursos pagos dependerá de validação empírica (*evals*) na Fase 2 — na Fase 1, o contrato é validado apenas com dados determinísticos do `FakeLearningEngineAdapter`.

### Condições de Revisão
- Caso surjam muitos novos tipos de itens com metadados radicalmente diferentes (ex.: quizzes interativos com banco de questões, sandboxes de código), pode justificar migrar detalhes específicos por tipo para tabelas auxiliares 1:1 (*Class Table Inheritance*) ou payload JSONB validado por discriminador.
- Caso o *eval* da Fase 2 mostre que usuários precisam visualizar trechos mais ricos já na fase de `ProposalVersion`, o nível de detalhe da ementa poderá ser calibrado.

## 5. Referências

- [specs/briefing-and-proposals/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/briefing-and-proposals/spec.md)
- [specs/learning-paths/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/learning-paths/spec.md)
- [design.md — Decisão 2](../../../openspec/changes/syllabum-mvp-foundation/design.md)
