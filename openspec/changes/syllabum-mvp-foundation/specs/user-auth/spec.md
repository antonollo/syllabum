# Spec Delta

## Purpose

Gerencia o ciclo de identidade, autenticação por sessão segura (`HttpOnly`), revogação imediata, limitação de tentativas e isolamento estrito de recursos por usuário na plataforma Syllabum.

## ADDED Requirements

### Requirement: User registration with unique email
O sistema MUST permitir o cadastro de novos usuários com nome, e-mail único normalizado e senha válida, armazenando apenas o hash criptográfico seguro da senha e nunca o valor em texto puro.

#### Scenario: Successful user registration
- **WHEN** um visitante envia nome, e-mail ainda não cadastrado e senha que atende à política mínima de segurança
- **THEN** o sistema cria a conta do usuário, retorna os dados públicos do perfil sem expor hash de senha e não exige reenvio da senha em texto puro

#### Scenario: Duplicate email rejected
- **WHEN** um visitante tenta se cadastrar com um e-mail já associado a outra conta existente
- **THEN** o sistema rejeita a criação com erro de conflito sem sobrescrever a conta existente

### Requirement: Server-side session authentication via HttpOnly cookie
O sistema SHALL autenticar credenciais válidas emitindo uma sessão server-side com tempo de expiração definido e entregando o identificador da sessão exclusivamente via cookie `HttpOnly` com proteção `SameSite`.

#### Scenario: Valid credentials create active session
- **WHEN** um usuário cadastrado envia e-mail e senha corretos no login
- **THEN** o sistema cria uma sessão ativa no servidor, define o cookie `HttpOnly` na resposta e retorna o perfil do usuário autenticado

#### Scenario: Invalid credentials rejected uniformly
- **WHEN** alguém envia e-mail inexistente ou senha incorreta no login
- **THEN** o sistema rejeita a tentativa com erro de não autorizado sem revelar se o e-mail existe na base

### Requirement: Immediate session revocation on logout
O sistema MUST invalidar imediatamente a sessão server-side e remover o cookie de sessão quando o usuário solicitar logout.

#### Scenario: Authenticated user logs out
- **WHEN** um usuário autenticado solicita o encerramento da própria sessão
- **THEN** o sistema remove a sessão ativa no servidor, limpa o cookie `HttpOnly` e rejeita requisições subsequentes que reutilizem aquele identificador de sessão

### Requirement: Authentication rate limiting
O sistema SHALL limitar a taxa de tentativas repetidas de login por origem ou identificador para mitigar ataques de força bruta.

#### Scenario: Excessive failed login attempts throttled
- **WHEN** um cliente excede o limite configurado de tentativas de login dentro da janela de tempo permitida
- **THEN** o sistema bloqueia temporariamente novas tentativas com status de limite excedido até a expiração da janela

### Requirement: Strict per-user resource isolation
O sistema MUST restringir o acesso a briefings, propostas, trilhas, progresso e jobs exclusivamente ao usuário autenticado proprietário de cada recurso.

#### Scenario: Unauthenticated request to protected resource
- **WHEN** uma requisição sem sessão válida ou com sessão expirada acessa uma rota protegida
- **THEN** o sistema rejeita a requisição com erro de não autenticado

#### Scenario: Authenticated user attempts to access another user's resource
- **WHEN** o usuário A tenta consultar ou modificar um briefing, proposta, trilha ou job pertencente ao usuário B
- **THEN** o sistema nega o acesso sem expor dados do recurso do usuário B
