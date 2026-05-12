import os
import re
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastmcp import FastMCP
from firebird.driver import connect, driver_config

load_dotenv()

mcp = FastMCP("Firebird 5 MCP Server")


# ==========================================================
# CONFIGURAÇÃO
# ==========================================================

FB_HOST = os.getenv("FB_HOST", "localhost")
FB_PORT = os.getenv("FB_PORT", "3050")
FB_DATABASE = os.getenv("FB_DATABASE")
FB_USER = os.getenv("FB_USER")
FB_PASSWORD = os.getenv("FB_PASSWORD")
FB_CHARSET = os.getenv("FB_CHARSET", "UTF8")

MAX_ROWS_DEFAULT = int(os.getenv("MAX_ROWS_DEFAULT", "100"))
MAX_ROWS_LIMIT = int(os.getenv("MAX_ROWS_LIMIT", "1000"))


def get_connection():
    """
    Abre conexão com o Firebird.
    """
    driver_config.server_defaults.host.value = FB_HOST
    driver_config.server_defaults.port.value = FB_PORT

    return connect(
        FB_DATABASE,
        user=FB_USER,
        password=FB_PASSWORD,
        charset=FB_CHARSET
    )


def rows_to_dict(cursor, rows):
    """
    Converte resultado do cursor em lista de dicionários.
    """
    columns = [desc[0].strip() for desc in cursor.description]
    result = []

    for row in rows:
        item = {}
        for col, value in zip(columns, row):
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="ignore")
            item[col] = value
        result.append(item)

    return result


def execute_query(sql: str, params: Optional[List[Any]] = None, max_rows: int = MAX_ROWS_DEFAULT):
    """
    Executa uma consulta SQL e retorna dados em JSON.
    """
    max_rows = min(max_rows or MAX_ROWS_DEFAULT, MAX_ROWS_LIMIT)

    with get_connection() as con:
        cur = con.cursor()
        cur.execute(sql, params or [])
        rows = cur.fetchmany(max_rows + 1)

        data = rows_to_dict(cur, rows[:max_rows])

        return {
            "max_rows": max_rows,
            "returned_rows": len(data),
            "has_more": len(rows) > max_rows,
            "data": data
        }


def validate_read_only_sql(sql: str):
    """
    Validação básica para impedir comandos destrutivos.
    Aceita SELECT e WITH.
    Bloqueia comandos de escrita/administração.
    """
    if not sql or not sql.strip():
        raise ValueError("SQL vazio.")

    normalized = sql.strip().lower()

    # Bloqueia múltiplos comandos
    if ";" in normalized.rstrip(";"):
        raise ValueError("Não é permitido executar múltiplos comandos SQL.")

    # Remove ; final se vier do usuário
    normalized = normalized.rstrip(";").strip()

    allowed_start = normalized.startswith("select") or normalized.startswith("with")

    if not allowed_start:
        raise ValueError("Somente comandos SELECT ou WITH são permitidos.")

    forbidden_words = [
        "insert",
        "update",
        "delete",
        "drop",
        "alter",
        "create",
        "recreate",
        "execute block",
        "execute procedure",
        "grant",
        "revoke",
        "commit",
        "rollback",
        "set term",
        "backup",
        "restore",
        "sweep"
    ]

    for word in forbidden_words:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, normalized):
            raise ValueError(f"Comando não permitido detectado: {word}")

    return sql.strip().rstrip(";")


# ==========================================================
# FERRAMENTAS DE METADADOS
# ==========================================================

@mcp.tool
def listar_tabelas() -> Dict[str, Any]:
    """
    Lista todas as tabelas de usuário do banco Firebird.
    """
    sql = """
        SELECT
            TRIM(RDB$RELATION_NAME) AS TABELA
        FROM RDB$RELATIONS
        WHERE
            COALESCE(RDB$SYSTEM_FLAG, 0) = 0
            AND RDB$VIEW_BLR IS NULL
        ORDER BY RDB$RELATION_NAME
    """
    return execute_query(sql, max_rows=MAX_ROWS_LIMIT)


@mcp.tool
def listar_views() -> Dict[str, Any]:
    """
    Lista todas as views do banco Firebird.
    """
    sql = """
        SELECT
            TRIM(RDB$RELATION_NAME) AS VIEW_NAME
        FROM RDB$RELATIONS
        WHERE
            COALESCE(RDB$SYSTEM_FLAG, 0) = 0
            AND RDB$VIEW_BLR IS NOT NULL
        ORDER BY RDB$RELATION_NAME
    """
    return execute_query(sql, max_rows=MAX_ROWS_LIMIT)


@mcp.tool
def estrutura_tabela(nome_tabela: str) -> Dict[str, Any]:
    """
    Retorna campos, tipos, tamanhos e obrigatoriedade de uma tabela ou view.
    """
    sql = """
        SELECT
            TRIM(rf.RDB$RELATION_NAME) AS TABELA,
            TRIM(rf.RDB$FIELD_NAME) AS CAMPO,
            rf.RDB$FIELD_POSITION AS POSICAO,
            CASE f.RDB$FIELD_TYPE
                WHEN 7 THEN 'SMALLINT'
                WHEN 8 THEN 'INTEGER'
                WHEN 10 THEN 'FLOAT'
                WHEN 12 THEN 'DATE'
                WHEN 13 THEN 'TIME'
                WHEN 14 THEN 'CHAR'
                WHEN 16 THEN 'BIGINT / NUMERIC / DECIMAL'
                WHEN 23 THEN 'BOOLEAN'
                WHEN 27 THEN 'DOUBLE PRECISION'
                WHEN 35 THEN 'TIMESTAMP'
                WHEN 37 THEN 'VARCHAR'
                WHEN 40 THEN 'CSTRING'
                WHEN 261 THEN 'BLOB'
                ELSE 'TIPO_' || f.RDB$FIELD_TYPE
            END AS TIPO,
            f.RDB$FIELD_LENGTH AS TAMANHO,
            f.RDB$FIELD_PRECISION AS PRECISAO,
            f.RDB$FIELD_SCALE AS ESCALA,
            CASE
                WHEN rf.RDB$NULL_FLAG = 1 THEN 'NAO'
                ELSE 'SIM'
            END AS ACEITA_NULO
        FROM RDB$RELATION_FIELDS rf
        JOIN RDB$FIELDS f
            ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
        WHERE UPPER(TRIM(rf.RDB$RELATION_NAME)) = UPPER(?)
        ORDER BY rf.RDB$FIELD_POSITION
    """
    return execute_query(sql, [nome_tabela], max_rows=MAX_ROWS_LIMIT)


@mcp.tool
def listar_procedures() -> Dict[str, Any]:
    """
    Lista procedures cadastradas no banco.
    """
    sql = """
        SELECT
            TRIM(RDB$PROCEDURE_NAME) AS PROCEDURE_NAME
        FROM RDB$PROCEDURES
        WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0
        ORDER BY RDB$PROCEDURE_NAME
    """
    return execute_query(sql, max_rows=MAX_ROWS_LIMIT)


@mcp.tool
def parametros_procedure(nome_procedure: str) -> Dict[str, Any]:
    """
    Lista parâmetros de entrada e saída de uma procedure.
    """
    sql = """
        SELECT
            TRIM(pp.RDB$PROCEDURE_NAME) AS PROCEDURE_NAME,
            TRIM(pp.RDB$PARAMETER_NAME) AS PARAMETRO,
            CASE pp.RDB$PARAMETER_TYPE
                WHEN 0 THEN 'ENTRADA'
                WHEN 1 THEN 'SAIDA'
                ELSE 'OUTRO'
            END AS TIPO_PARAMETRO,
            pp.RDB$PARAMETER_NUMBER AS ORDEM,
            CASE f.RDB$FIELD_TYPE
                WHEN 7 THEN 'SMALLINT'
                WHEN 8 THEN 'INTEGER'
                WHEN 10 THEN 'FLOAT'
                WHEN 12 THEN 'DATE'
                WHEN 13 THEN 'TIME'
                WHEN 14 THEN 'CHAR'
                WHEN 16 THEN 'BIGINT / NUMERIC / DECIMAL'
                WHEN 23 THEN 'BOOLEAN'
                WHEN 27 THEN 'DOUBLE PRECISION'
                WHEN 35 THEN 'TIMESTAMP'
                WHEN 37 THEN 'VARCHAR'
                WHEN 261 THEN 'BLOB'
                ELSE 'TIPO_' || f.RDB$FIELD_TYPE
            END AS TIPO_DADO,
            f.RDB$FIELD_LENGTH AS TAMANHO,
            f.RDB$FIELD_PRECISION AS PRECISAO,
            f.RDB$FIELD_SCALE AS ESCALA
        FROM RDB$PROCEDURE_PARAMETERS pp
        LEFT JOIN RDB$FIELDS f
            ON f.RDB$FIELD_NAME = pp.RDB$FIELD_SOURCE
        WHERE UPPER(TRIM(pp.RDB$PROCEDURE_NAME)) = UPPER(?)
        ORDER BY pp.RDB$PARAMETER_TYPE, pp.RDB$PARAMETER_NUMBER
    """
    return execute_query(sql, [nome_procedure], max_rows=MAX_ROWS_LIMIT)


@mcp.tool
def listar_funcoes() -> Dict[str, Any]:
    """
    Lista funções armazenadas no banco Firebird.
    """
    sql = """
        SELECT
            TRIM(RDB$FUNCTION_NAME) AS FUNCTION_NAME,
            TRIM(RDB$MODULE_NAME) AS MODULE_NAME,
            TRIM(RDB$ENTRYPOINT) AS ENTRYPOINT
        FROM RDB$FUNCTIONS
        WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0
        ORDER BY RDB$FUNCTION_NAME
    """
    return execute_query(sql, max_rows=MAX_ROWS_LIMIT)


@mcp.tool
def listar_indices(nome_tabela: str) -> Dict[str, Any]:
    """
    Lista índices de uma tabela.
    """
    sql = """
        SELECT
            TRIM(i.RDB$RELATION_NAME) AS TABELA,
            TRIM(i.RDB$INDEX_NAME) AS INDICE,
            CASE i.RDB$UNIQUE_FLAG
                WHEN 1 THEN 'SIM'
                ELSE 'NAO'
            END AS UNICO,
            TRIM(s.RDB$FIELD_NAME) AS CAMPO,
            s.RDB$FIELD_POSITION AS POSICAO
        FROM RDB$INDICES i
        JOIN RDB$INDEX_SEGMENTS s
            ON s.RDB$INDEX_NAME = i.RDB$INDEX_NAME
        WHERE UPPER(TRIM(i.RDB$RELATION_NAME)) = UPPER(?)
        ORDER BY i.RDB$INDEX_NAME, s.RDB$FIELD_POSITION
    """
    return execute_query(sql, [nome_tabela], max_rows=MAX_ROWS_LIMIT)


# ==========================================================
# FERRAMENTAS DE CONSULTA DE DADOS
# ==========================================================

@mcp.tool
def consultar_sql(sql: str, max_rows: int = MAX_ROWS_DEFAULT) -> Dict[str, Any]:
    """
    Executa consulta SQL de leitura.
    Aceita SELECT, WITH, JOIN, VIEW, funções e procedures selecionáveis.
    Bloqueia comandos de alteração.
    """
    safe_sql = validate_read_only_sql(sql)
    return execute_query(safe_sql, max_rows=max_rows)


@mcp.tool
def consultar_tabela(
    nome_tabela: str,
    campos: Optional[List[str]] = None,
    where: Optional[str] = None,
    order_by: Optional[str] = None,
    max_rows: int = MAX_ROWS_DEFAULT
) -> Dict[str, Any]:
    """
    Consulta simples em uma tabela ou view.
    Exemplo:
    consultar_tabela('VEICULO_MODELO', ['ID_MODELO', 'DESCRICACAO_VEICULO'], "ID_MARCA = 10")
    """
    if not re.match(r"^[A-Za-z0-9_$]+$", nome_tabela):
        raise ValueError("Nome da tabela inválido.")

    selected_fields = "*"

    if campos:
        for campo in campos:
            if not re.match(r"^[A-Za-z0-9_$]+$", campo):
                raise ValueError(f"Campo inválido: {campo}")
        selected_fields = ", ".join(campos)

    sql = f"SELECT {selected_fields} FROM {nome_tabela}"

    if where:
        forbidden = ["insert", "update", "delete", "drop", "alter", "create", "execute", ";"]
        where_lower = where.lower()
        for item in forbidden:
            if item in where_lower:
                raise ValueError(f"WHERE contém termo proibido: {item}")
        sql += f" WHERE {where}"

    if order_by:
        if ";" in order_by:
            raise ValueError("ORDER BY inválido.")
        sql += f" ORDER BY {order_by}"

    return consultar_sql(sql, max_rows=max_rows)


@mcp.tool
def consultar_procedure_selecionavel(
    nome_procedure: str,
    parametros: Optional[List[Any]] = None,
    max_rows: int = MAX_ROWS_DEFAULT
) -> Dict[str, Any]:
    """
    Consulta uma procedure selecionável do Firebird.
    Exemplo Firebird:
    SELECT * FROM MINHA_PROCEDURE(?, ?)
    """
    if not re.match(r"^[A-Za-z0-9_$]+$", nome_procedure):
        raise ValueError("Nome da procedure inválido.")

    parametros = parametros or []
    placeholders = ", ".join(["?"] * len(parametros))

    sql = f"SELECT * FROM {nome_procedure}({placeholders})"

    return execute_query(sql, parametros, max_rows=max_rows)


# ==========================================================
# EXECUÇÃO
# ==========================================================

if __name__ == "__main__":
    mcp.run()