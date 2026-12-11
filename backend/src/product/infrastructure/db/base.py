from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Convenção de nomes explícita para constraints e índices no PostgreSQL.
# Garante que o Alembic gere migrações e rollbacks determinísticos.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Classe base ORM para todas as tabelas do produto no PostgreSQL."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
