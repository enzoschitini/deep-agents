# vector_store

Banco vetorial do projeto. Hoje só existe o provedor Pinecone, em `pinecone/`. Desenho e decisões: [docs/2026-12-09-refatoracao-vector-store-pinecone/index.html](docs/2026-12-09-refatoracao-vector-store-pinecone/index.html).

## O que faz

- **Conexão**: `PineconeClient` lê `PINECONE_API_KEY` (ambiente ou `.env` da raiz) e entrega os handles de índice.
- **Índices**: `PineconeIndexManager` cria (e, se o índice já existe, confere dimensão e métrica), lista, descreve e apaga. Índice com proteção contra exclusão é recusado.
- **Namespaces**: `PineconeVectorStoreManager.open(namespace)` devolve um `VectorStore`, depois de conferir que o índice existe, está pronto e é serverless. Também lista e apaga namespaces.
- **Documentos** (`VectorStore`):
  - `write_document` cria ou substitui;
  - `get_document` lê;
  - `update_metadata` muda só os metadados;
  - `delete_document` apaga;
  - `search` busca, com filtro.

## Usar

```python
from datetime import UTC, datetime

from src.vector_store.pinecone.index_manager import PineconeIndexManager
from src.vector_store.pinecone.metadata import MetadataCodec
from src.vector_store.pinecone.pinecone_client import PineconeClient
from src.vector_store.pinecone.vector_store_manager import PineconeVectorStoreManager

client = PineconeClient()
stores = PineconeVectorStoreManager(client, PineconeIndexManager(client))
store = stores.open("default")

result = store.write_document("manual-atendimento", chunks, {"file_name": "manual.md", "published_at": published})
store.update_metadata("manual-atendimento", {"status": "aprovado", "reviewed_at": datetime.now(UTC)})
hits = store.search("prazo de reembolso", k=5,
                    filter={"$and": [{"status": {"$eq": "aprovado"}},
                                     MetadataCodec.date_range("created_at", start=inicio_do_mes)]})
store.delete_document("manual-atendimento")
```

`chunks` é uma lista de `Document` do LangChain, por exemplo a saída de `MarkdownChunker.split`. O `page_content` de cada chunk é o texto vetorizado e gravado.

## Regras que valem para quem chama

- **Ids.** Cada chunk é gravado como `{document_id}#{revisão}#{chunk:05d}`.
  - O `document_id` deve ser estável (o id do arquivo, por exemplo): ASCII imprimível, sem `#`, com até 400 caracteres.
  - Gravar o mesmo `document_id` de novo substitui o documento.
- **O texto não é alterado no lugar.** Para mudar o texto, grave o documento de novo. Só os metadados têm atualização própria.
- **Ordem da gravação.** A revisão nova é gravada inteira, e só depois a antiga é apagada.
  - Se algo falhar, a versão anterior continua valendo.
  - Repetir a mesma gravação sempre termina no estado certo.
  - Por alguns segundos, a busca pode trazer chunks das duas versões.
- **Datas.**
  - Toda chave terminada em `_at` recebe um `datetime` com fuso. Ela é gravada como segundos epoch UTC e volta como `datetime` UTC.
  - `datetime` sem fuso e `date` são recusados.
  - `created_at` guarda a primeira gravação e `updated_at` muda a cada gravação ou atualização. As duas são escritas pelo módulo.
- **Metadados aceitos:**
  - str, int, float, bool e list[str];
  - até 40 KB por chunk, contando o texto;
  - as chaves `text`, `document_id`, `chunk_index`, `created_at` e `updated_at` são reservadas.
- **Erros.** Só saem erros de `pinecone/errors.py`, e cada falha aparece uma vez no log, em ERROR. Cada tipo pede uma ação:

  | Erro | O que fazer |
  |---|---|
  | `VectorStoreConfigError` | Corrigir o `.env`, o índice ou o modelo. |
  | `InvalidInputError` | Corrigir a chamada. Também é um `ValueError`. |
  | `DocumentNotFoundError` | Decidir o que fazer. Também é um `LookupError`. |
  | `VectorStoreUnavailableError` | Repetir mais tarde. `pending_cleanup` lista os ids que a repetição vai limpar. |

- **Vetores legados.** Os vetores antigos têm id uuid e não têm `document_id`. Eles aparecem na busca (`VectorRecord.document_id` vem `None`), mas não dá para apagá-los nem atualizá-los por documento.

## Testar

Rode da raiz do repositório, ou pelo botão Play com o arquivo aberto. Para ver os logs de INFO, defina antes `$env:DEEP_AGENTS_LOG_LEVEL="INFO"`.

| Comando | Confere | Custo |
|---|---|---|
| `uv run python src/vector_store/pinecone/errors.py` | Registro único no log e causa encadeada | Nenhum |
| `uv run python src/vector_store/pinecone/metadata.py` | Datas, tipos recusados, filtros e limite de 40 KB | Nenhum |
| `uv run python src/vector_store/pinecone/pinecone_client.py` | Tradução de erros e repetição do 429. Com a chave, lê as estatísticas do índice | Nenhum |
| `uv run python src/vector_store/pinecone/test/fakes.py` | O índice falso em memória | Nenhum |
| `uv run python src/vector_store/pinecone/vector_store.py` | CRUD completo e caminhos de falha, sobre o índice falso | Nenhum |
| `uv run python src/vector_store/pinecone/vector_store_manager.py` | `open` com índice pronto, inexistente, não pronto e não serverless | Nenhum |
| `uv run python src/vector_store/pinecone/index_manager.py [--write]` | Regras de nome e listagem. Com `--write`, cria e apaga `deep-agents-selftest` | Ocupa uma vaga de índice por alguns segundos |
| `uv run python src/vector_store/pinecone/runner.py [--write]` | Fluxo completo no Pinecone real, num namespace `selftest-*` temporário | Embedding de poucos textos, uma fração de centavo |
