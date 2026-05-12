# Firebird 5 MCP Server

Servidor MCP (Model Context Protocol) para integração do **Firebird 5** com ferramentas de IA como o **GitHub Copilot** e outros clientes compatíveis com o protocolo MCP.

Permite que a IA consulte metadados e dados do banco Firebird de forma segura, bloqueando qualquer operação de escrita ou administração.

---

## Funcionalidades

| Ferramenta | Descrição |
|---|---|
| `listar_tabelas` | Lista todas as tabelas de usuário do banco |
| `listar_views` | Lista todas as views do banco |
| `estrutura_tabela` | Retorna campos, tipos, tamanhos e nulabilidade de uma tabela/view |
| `listar_procedures` | Lista procedures cadastradas no banco |
| `parametros_procedure` | Lista parâmetros de entrada e saída de uma procedure |
| `listar_funcoes` | Lista funções armazenadas no banco |
| `listar_indices` | Lista índices de uma tabela |
| `consultar_sql` | Executa uma consulta SQL livre (somente SELECT/WITH) |
| `consultar_tabela` | Consulta simples em tabela ou view com filtros opcionais |
| `consultar_procedure_selecionavel` | Executa uma procedure selecionável via SELECT |

> **Segurança:** todos os comandos de escrita (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, etc.) são bloqueados antes da execução.

---

## Pré-requisitos

- Python **3.10+**
- Firebird **5.x** acessível na rede
- Cliente Firebird instalado na máquina (bibliotecas nativas `fbclient.dll` / `libfbclient.so`)
- [uv](https://docs.astral.sh/uv/) (recomendado) **ou** pip

### Instalar o uv (opcional, mas recomendado)

```bash
pip install uv
```

---

## Instalação

### 1. Clonar o repositório

```bash
git clone https://github.com/seu-usuario/mcp-firebird.git
cd mcp-firebird
```

### 2. Criar o ambiente virtual e instalar dependências

Com **uv**:

```bash
uv venv
uv pip install fastmcp firebird-driver python-dotenv
```

Com **pip**:

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # Linux/macOS
pip install fastmcp firebird-driver python-dotenv
```

### 3. Configurar as variáveis de ambiente

Copie o arquivo de exemplo e preencha com os dados do seu banco:

```bash
cp .env-example .env
```

Edite o arquivo `.env` com as configurações do seu servidor Firebird (veja a seção [Variáveis de Ambiente](#variáveis-de-ambiente) abaixo).

---

## Variáveis de Ambiente

| Variável | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `FB_HOST` | Não | `localhost` | IP ou hostname do servidor Firebird |
| `FB_PORT` | Não | `3050` | Porta TCP do Firebird |
| `FB_DATABASE` | **Sim** | — | Caminho completo do arquivo `.fdb` no servidor |
| `FB_USER` | **Sim** | — | Usuário do banco (ex: `SYSDBA`) |
| `FB_PASSWORD` | **Sim** | — | Senha do usuário |
| `FB_CHARSET` | Não | `UTF8` | Charset da conexão |
| `MAX_ROWS_DEFAULT` | Não | `100` | Número padrão de linhas retornadas por consulta |
| `MAX_ROWS_LIMIT` | Não | `1000` | Limite máximo absoluto de linhas por consulta |

---

## Executando o servidor

### Modo direto (stdio — padrão MCP)

```bash
python mcp_firebird_server.py
```

### Com uv (recomendado para integração com VS Code / Copilot)

```bash
uv run mcp_firebird_server.py
```

---

## Integração com VS Code / GitHub Copilot

Adicione o servidor ao arquivo de configuração MCP do VS Code (`.vscode/mcp.json` ou configuração global):

```json
{
  "servers": {
    "firebird": {
      "type": "stdio",
      "command": "uv",
      "args": [
        "--directory",
        "C:/caminho/para/mcp-firebird",
        "run",
        "mcp_firebird_server.py"
      ]
    }
  }
}
```

> Substitua `C:/caminho/para/mcp-firebird` pelo caminho absoluto da pasta do projeto na sua máquina.

Após configurar, reinicie o VS Code. O servidor aparecerá disponível no painel MCP do Copilot.

---

## Integração com Claude Desktop

Adicione ao arquivo `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "firebird": {
      "command": "uv",
      "args": [
        "--directory",
        "/caminho/para/mcp-firebird",
        "run",
        "mcp_firebird_server.py"
      ]
    }
  }
}
```

Localização do arquivo de configuração:
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux:** `~/.config/Claude/claude_desktop_config.json`

---

## Estrutura do Projeto

```
mcp-firebird/
├── mcp_firebird_server.py   # Servidor MCP principal
├── .env                     # Configurações locais (não versionado)
├── .env-example             # Exemplo de configuração
├── .gitignore
└── README.md
```

---

## Segurança

- O servidor aceita **apenas** comandos `SELECT` e `WITH`.
- Qualquer tentativa de executar `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `EXECUTE PROCEDURE`, `GRANT`, `REVOKE`, `COMMIT`, `ROLLBACK`, entre outros, é **bloqueada** antes de chegar ao banco.
- Múltiplos comandos separados por `;` também são bloqueados.
- Nomes de tabelas, campos e procedures são validados por regex antes de serem usados em queries dinâmicas.
- O arquivo `.env` está no `.gitignore` para evitar exposição de credenciais.

---

## Licença

MIT
