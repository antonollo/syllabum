import re

MIN_PASSWORD_LENGTH = 8
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 120
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DuplicateEmailError(Exception):
    """Levantada quando já existe uma conta cadastrada com o mesmo e-mail normalizado."""

    def __init__(self, email: str) -> None:
        self.email = email
        super().__init__(f"Já existe um usuário cadastrado com o e-mail '{email}'.")


class InvalidEmailError(ValueError):
    """Levantada quando o formato do e-mail informado é inválido."""


class WeakPasswordError(ValueError):
    """Levantada quando a senha não atende à política mínima de segurança."""


class InvalidCredentialsError(Exception):
    """Levantada quando e-mail ou senha são inválidos (mensagem uniforme)."""

    def __init__(self) -> None:
        super().__init__("E-mail ou senha inválidos.")


class RateLimitExceededError(Exception):
    """Levantada quando o limite de tentativas de autenticação na janela é excedido."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Muitas tentativas de autenticação. Tente novamente em {retry_after_seconds}s."
        )


class UnauthenticatedError(Exception):
    """Levantada quando a requisição não possui sessão autenticada válida."""

    def __init__(self) -> None:
        super().__init__("Não autenticado.")


def normalize_email(email: str) -> str:
    """Normaliza o e-mail removendo espaços nas extremidades e convertendo para minúsculas."""
    return email.strip().lower()


def validate_email_format(email: str) -> str:
    """Normaliza e valida o formato básico do e-mail."""
    normalized = normalize_email(email)
    if not _EMAIL_PATTERN.match(normalized):
        raise InvalidEmailError("Informe um endereço de e-mail válido.")
    return normalized


def validate_name(name: str) -> str:
    """Remove espaços extras e valida o comprimento do nome do usuário."""
    cleaned = name.strip()
    if len(cleaned) < MIN_NAME_LENGTH or len(cleaned) > MAX_NAME_LENGTH:
        raise ValueError(
            f"O nome deve ter entre {MIN_NAME_LENGTH} e {MAX_NAME_LENGTH} caracteres."
        )
    return cleaned


def validate_password_policy(password: str) -> None:
    """Valida a política mínima de senha exigida no cadastro."""
    if len(password) < MIN_PASSWORD_LENGTH or not password.strip():
        raise WeakPasswordError(
            f"A senha deve ter pelo menos {MIN_PASSWORD_LENGTH} caracteres."
        )
