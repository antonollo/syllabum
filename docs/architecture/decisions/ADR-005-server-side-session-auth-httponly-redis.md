# ADR-005: Autenticação Completa no MVP com Sessões Server-Side (`HttpOnly` + Redis) e Argon2id

- **Status:** Accepted
- **Data:** 2026-12-11
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md), [user-auth/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/user-auth/spec.md), [design.md](../../../openspec/changes/syllabum-mvp-foundation/design.md)

---

## 1. Contexto e Problema

O Syllabum é uma plataforma web (SPA React + API FastAPI) na qual cada estudante possui briefings, propostas versionadas, trilhas sintetizadas, progresso pessoal e jobs assíncronos privados. Embora autenticação por si só não seja o diferencial de produto do Syllabum, decidiu-se incluir **autenticação completa já no MVP** para consolidar isolamento estrito por usuário desde o início e praticar arquitetura de autenticação web segura integrada ao **Redis** (já adotado na [ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md)).

O problema arquitetural é escolher um mecanismo de autenticação e gestão de sessão que maximize segurança em navegador (contra XSS e CSRF), permita revogação imediata no logout e evite complexidade acidental no cliente React.

## 2. Alternativas Consideradas

### Alternativa A — Sessões Server-Side no Redis + Cookie `HttpOnly; SameSite=Lax` + Argon2id
- **Descrição:**
  - Credenciais armazenadas no PostgreSQL (`users`) com hash de senha **Argon2id** (`pwdlib[argon2]`).
  - No login bem-sucedido, o backend gera um token opaco criptograficamente seguro (`secrets.token_urlsafe(32)`), persiste apenas o hash (`session:{sha256(token)} -> JSON({user_id, created_at, expires_at})`) no **Redis** com TTL (ex.: 7 dias) e envia o token ao navegador via cookie `HttpOnly; SameSite=Lax` (`Secure=True` fora de `localhost`).
  - Proteção contra CSRF em métodos de escrita (`POST`, `PATCH`, `PUT`, `DELETE`) combinando `SameSite=Lax`, CORS com `allow_origins` explícito (`allow_credentials=True`) e validação de cabeçalho `Origin`/`Referer`.
  - Rate limiting de login armazenado no Redis (`ratelimit:auth:{ip_or_email}`) com expiração automática.
  - Logout revoga imediatamente a sessão com `DEL session:{token_hash}` no Redis e limpa o cookie.
- **Prós:**
  - Token de sessão inacessível via JavaScript (`HttpOnly`), reduzindo drasticamente o impacto de eventual XSS em comparação a `localStorage`.
  - Revogação imediata e real no logout ou comprometimento de conta (basta apagar a chave no Redis), sem precisar manter *denylists* paralelas.
  - Cliente React fica simples: basta enviar `credentials: 'include'` nas requisições, sem lógica complexa de rotação concorrente de refresh tokens.
  - Aproveita diretamente o Redis já presente na arquitetura e promove aprendizado prático de TTL, hashing de tokens e rate limiting.
- **Contras / Trade-offs:**
  - Exige uma leitura no Redis em cada requisição autenticada (estado *stateful* no servidor).
  - Requer atenção explícita à configuração de cookies, CORS (`allow_origins` estrito, nunca `*` com credenciais) e mitigação de CSRF (`SameSite=Lax` + checagem de `Origin`).
  - Se o Redis cair ou reiniciar sem persistência configurada, sessões ativas são perdidas e usuários precisam refazer login.

### Alternativa B — JWT Stateless (Access Token + Refresh Token)
- **Descrição:** Emitir um JWT de acesso de curta duração e um refresh token de longa duração para renovação periódica.
- **Prós:**
  - Padrão conhecido pelo desenvolvedor e útil para arquiteturas com múltiplos clientes não-navegador (ex.: apps mobile nativos, CLIs ou APIs consumidas por terceiros).
  - Validação de assinatura do access token pode ser feita sem consulta a banco/cache enquanto válido.
- **Contras / Trade-offs:**
  - Se o token ficar em `localStorage`, fica exposto a XSS; se for movido para cookies `HttpOnly`, perde a simplicidade do modelo stateless e ainda exige gerenciar rotação de refresh token, detecção de reuso e fila de requisições `401` concorrentes no React.
  - Revogação imediata antes da expiração do access token exige justamente uma *denylist* no Redis — trazendo de volta a consulta ao Redis que o JWT tentava evitar.

### Alternativa C — Modo *Auth-Ready* com Usuário Local Fixo (Sem Auth Real no MVP)
- **Descrição:** Manter `user_id` nas tabelas, mas operar o MVP com um usuário padrão fixo sem telas de cadastro/login ou proteção de rotas.
- **Prós:**
  - Economiza escopo inicial de backend e frontend na Fase 1.
- **Contras / Trade-offs:**
  - Adia a validação de isolamento multi-usuário e desperdiça a oportunidade de consolidar sessões server-side com Redis e segurança web básica desde a fundação.

## 3. Decisão e Justificativa

**Decisão:** Adotar a **Alternativa A — Sessões Server-Side no Redis com Cookie `HttpOnly; SameSite=Lax`, Argon2id no PostgreSQL e Rate Limiting no Redis**.

Como o cliente do MVP é uma SPA web no navegador e o Redis já faz parte da infraestrutura central ([ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md)), sessões server-side em cookie `HttpOnly` oferecem superioridade clara de segurança (proteção contra roubo de token por XSS + revogação imediata) e menos complexidade acidental no React do que JWT com rotação de refresh token (Alternativa B), ao mesmo tempo em que atendem ao objetivo de aprendizado prático de Redis e segurança de APIs.

## 4. Consequências

### Positivas
- Isolamento estrito de recursos (`briefings`, `proposal_versions`, `learning_paths`, `item_progress`, `job_runs`) por `user_id` desde o primeiro dia.
- Logout determinístico e imediato (`DEL` no Redis) e proteção contra força bruta via rate limiting com TTL automático.
- Senhas protegidas por Argon2id (algoritmo moderno resistente a ataques por GPU/ASIC) e tokens de sessão armazenados apenas em forma hasheada (`sha256`) no Redis.

### Negativas e Riscos Aceitos
- **Dependência operacional do Redis no caminho crítico de autenticação:** indisponibilidade do Redis bloqueia autenticação; reinício sem persistência invalida sessões ativas (aceito no MVP, onde refazer login é de baixo impacto).
- **Configuração sensível de cookies entre domínios:** se Frontend e API forem hospedados futuramente em domínios distintos (*cross-site*), será necessário ajustar política de domínio/subdomínio (preferindo mesmo site, ex.: `app.syllabum...` e `api.syllabum...`) ou revisar `SameSite`.
- **Escopo deliberadamente fora do MVP:** recuperação de senha por e-mail transacional, verificação de e-mail, OAuth social (GitHub/Google) e RBAC multi-papel.

### Condições de Revisão
- Necessidade futura de expor a API para clientes não-navegador (CLI oficial, extensão de IDE ou aplicativo mobile) — podendo introduzir *API tokens* ou OAuth2/JWT em paralelo às sessões web.
- Demanda de login social (ex.: OAuth com GitHub para programadores) ou fluxos de recuperação de senha em ambiente de produção aberto.

## 5. Referências

- [specs/user-auth/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/user-auth/spec.md)
- [design.md — Decisões 6 e 7](../../../openspec/changes/syllabum-mvp-foundation/design.md)
- OWASP Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP Password Storage Cheat Sheet (Argon2id): https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
