import ast
from pathlib import Path

DOMAIN_ROOT = Path(__file__).resolve().parents[1] / "src" / "product" / "domain"
CONTRACTS_ROOT = Path(__file__).resolve().parents[1] / "src" / "contracts"
FORBIDDEN_CONTRACT_IMPORTS = ("product", "ai_engine", "fastapi", "sqlalchemy", "redis", "arq")


def find_forbidden_ai_engine_imports(domain_root: Path) -> list[str]:
    """Inspeciona todos os arquivos `.py` em `domain_root` e retorna violações de import.

    Regra arquitetural (ADR-001):
        Nenhum módulo dentro de `product/domain` pode importar `ai_engine`
        (nem via `import ai_engine...` nem via `from ai_engine... import ...`).

    Retorna:
        Lista de strings descrevendo cada violação encontrada (lista vazia se tudo estiver limpo).
        Exemplo de formato: `"briefing.py:3: ai_engine.fake"`.
    """
    violations: list[str] = []
    for file_path in sorted(domain_root.rglob("*.py")):
        code = file_path.read_text(encoding="utf-8")
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "ai_engine" or alias.name.startswith("ai_engine."):
                        violations.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module is not None and (node.module == "ai_engine" or node.module.startswith("ai_engine.")):
                    violations.append(node.module)
    return violations


def test_product_domain_does_not_import_ai_engine() -> None:
    violations = find_forbidden_ai_engine_imports(DOMAIN_ROOT)
    assert (
        violations == []
    ), f"Imports proibidos de ai_engine em product/domain: {violations}"


def test_architecture_guard_detects_forbidden_ai_engine_import(tmp_path: Path) -> None:
    bad_file = tmp_path / "leaky_domain_module.py"
    bad_file.write_text(
        "import ai_engine.fake_adapter\n"
        "from ai_engine import something\n"
        "from contracts import schemas\n",
        encoding="utf-8",
    )

    violations = find_forbidden_ai_engine_imports(tmp_path)

    assert len(violations) == 2


def find_forbidden_imports(root: Path, forbidden_prefixes: tuple[str, ...]) -> list[str]:
    """Inspect `.py` files under `root` and report imports matching `forbidden_prefixes`."""
    violations: list[str] = []
    for file_path in sorted(root.rglob("*.py")):
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(
                        alias.name == prefix or alias.name.startswith(f"{prefix}.")
                        for prefix in forbidden_prefixes
                    ):
                        violations.append(f"{file_path.name}:{node.lineno}: {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                if any(
                    node.module == prefix or node.module.startswith(f"{prefix}.")
                    for prefix in forbidden_prefixes
                ):
                    violations.append(f"{file_path.name}:{node.lineno}: {node.module}")
    return violations


def test_contracts_package_has_no_product_ai_or_infra_dependencies() -> None:
    violations = find_forbidden_imports(CONTRACTS_ROOT, FORBIDDEN_CONTRACT_IMPORTS)
    assert (
        violations == []
    ), f"Imports proibidos em contracts/: {violations}"
