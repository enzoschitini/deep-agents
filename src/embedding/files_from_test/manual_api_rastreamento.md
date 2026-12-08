---
title: "API de Rastreamento e Remessas — Manual Técnico"
version: 3.4.0
status: publicado
autores:
  - Débora Cavalcanti
  - Equipe de Plataforma <plataforma@marealta.example>
atualizado_em: 2025-11-28
tags: [api, rastreamento, integração, webhooks, "logística"]
confidencial: false
---

<!-- Documento fictício para testes de embedding. Não publicar. -->

# API de Rastreamento e Remessas — Manual Técnico

> **Versão 3.4.0** · Última atualização: 28/11/2025 · [Changelog](#changelog) · [Status da API](https://status.marealta.example)

Este manual descreve como integrar sistemas de clientes (ERPs, plataformas de e-commerce, marketplaces e WMS) à
plataforma do **Grupo Maré Alta**[^ficticio]. Ele cobre autenticação, criação de remessas, rastreamento,
webhooks, etiquetas, estoque e tratamento de erros.

## Sumário

- [Conceitos](#conceitos)
- [Autenticação](#autenticacao)
- [Referência de endpoints](#referencia-de-endpoints)
- [Criando uma remessa](#criando-uma-remessa)
- [Webhooks](#webhooks)
- [Erros](#erros)
- [Limites e boas práticas](#limites-e-boas-praticas)
- [Exemplos completos](#exemplos-completos)
- [FAQ técnico](#faq-tecnico)
- [Changelog](#changelog)

---

## Conceitos {#conceitos}

Antes de integrar, vale entender os objetos principais:

| Objeto     | Descrição                                                       | Identificador          |
|:-----------|:----------------------------------------------------------------|:-----------------------|
| Remessa    | Conjunto de volumes enviados a **um** destinatário              | `MA` + 9 dígitos + `BR`|
| Volume     | Caixa, palete ou envelope físico, com etiqueta própria          | `codigo-remessa/n`     |
| Coleta     | Agendamento de retirada no remetente, pode agrupar remessas     | UUID v4                |
| Evento     | Mudança de status registrada por leitura ou sistema             | `id` sequencial        |
| Pedido WMS | Ordem de separação enviada ao armazém                           | `PED-` + 8 dígitos     |

Relação entre os objetos:

```mermaid
erDiagram
    COLETA ||--o{ REMESSA : agrupa
    REMESSA ||--|{ VOLUME : contem
    REMESSA ||--o{ EVENTO : registra
    PEDIDO_WMS ||--o| REMESSA : origina
```

Ciclo de vida de uma remessa:

```mermaid
stateDiagram-v2
    [*] --> CRIADA
    CRIADA --> COLETADA: leitura na coleta
    CRIADA --> CANCELADA: DELETE /remessas
    COLETADA --> EM_TRANSFERENCIA
    EM_TRANSFERENCIA --> EM_ROTA
    EM_ROTA --> ENTREGUE
    EM_ROTA --> AUSENTE
    AUSENTE --> EM_ROTA: nova tentativa (máx. 3)
    AUSENTE --> DEVOLVIDA
    ENTREGUE --> [*]
```

Autenticação {#autenticacao}
------------

A API usa **OAuth 2.0** com o fluxo *client credentials*. Cada integração recebe um `client_id` e um
`client_secret` no portal do desenvolvedor.

> [!WARNING]
> Nunca exponha o `client_secret` em aplicações de navegador ou aplicativos móveis. Ele deve ficar
> **apenas** no servidor.

> [!NOTE]
> Tokens de acesso expiram em 15 minutos. Tokens de atualização (*refresh tokens*) expiram em 30 dias
> ou quando o segredo é rotacionado.

Passo a passo:

1. Solicite o token:
   ```bash
   curl -X POST https://auth.marealta.example/oauth/token \
     -d grant_type=client_credentials \
     -d client_id="$CLIENT_ID" \
     -d client_secret="$CLIENT_SECRET" \
     -d scope="remessas:read remessas:write"
   ```
2. Guarde o `access_token` em cache até `expires_in - 60` segundos.
3. Envie o token em todas as chamadas:
   - Cabeçalho `Authorization: Bearer <token>`
   - Cabeçalho `X-Request-Id` com um UUID por requisição (recomendado)
     - facilita o suporte a localizar sua chamada nos logs;
     - é devolvido na resposta, inclusive em erros.
4. Renove o token **antes** de expirar.

Resposta esperada:

```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.FAKE.FAKE",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "remessas:read remessas:write"
}
```

### Escopos disponíveis

- [x] `remessas:read` / `remessas:write`
- [x] `coletas:read` / `coletas:write`
- [x] `cotacoes:read`
- [x] `webhooks:read` / `webhooks:write`
- [ ] `estoque:read` / `estoque:write` — *em beta fechado*
- [ ] `financeiro:read` — *previsto para 2026*

## Referência de endpoints {#referencia-de-endpoints}

URL base de produção: `https://api.marealta.example`
URL base de homologação: `https://sandbox.api.marealta.example`

| Método | Caminho | Descrição | Escopo | Idempotente |
|:------:|:--------|:----------|:-------|:-----------:|
| `GET` | `/v3/remessas/{codigo}` | Consulta dados de uma remessa | `remessas:read` | ✅ |
| `GET` | `/v3/remessas/{codigo}/eventos` | Lista eventos de rastreamento | `remessas:read` | ✅ |
| `POST` | `/v3/remessas` | Cria remessa (pré-postagem) | `remessas:write` | ❌ |
| `PATCH` | `/v3/remessas/{codigo}` | Altera endereço ou janela de entrega | `remessas:write` | ✅ |
| `DELETE` | `/v3/remessas/{codigo}` | Cancela remessa ainda não coletada | `remessas:write` | ✅ |
| `POST` | `/v3/coletas` | Agenda coleta | `coletas:write` | ❌ |
| `GET` | `/v3/coletas/{id}` | Consulta coleta | `coletas:read` | ✅ |
| `POST` | `/v3/cotacoes` | Cota frete para um ou mais volumes | `cotacoes:read` | ❌ |
| `GET` | `/v3/etiquetas/{codigo}.pdf` | Baixa etiqueta em PDF (10×15 cm) | `remessas:read` | ✅ |
| `GET` | `/v3/etiquetas/{codigo}.zpl` | Baixa etiqueta em ZPL para impressoras térmicas | `remessas:read` | ✅ |
| `POST` | `/v3/webhooks` | Cadastra webhook | `webhooks:write` | ❌ |
| `GET` | `/v3/webhooks` | Lista webhooks | `webhooks:read` | ✅ |
| `DELETE` | `/v3/webhooks/{id}` | Remove webhook | `webhooks:write` | ✅ |
| `GET` | `/v3/estoque/saldos` | Saldo por SKU e lote no armazém | `estoque:read` | ✅ |
| `POST` | `/v3/estoque/pedidos` | Envia pedido de separação ao WMS | `estoque:write` | ❌ |
| `GET` | `/v3/faturas` | Lista faturas e CT-es emitidos | `financeiro:read` | ✅ |

### Paginação

Endpoints de listagem usam paginação por cursor. A resposta traz `proximo_cursor`; quando ele vier `null`,
não há mais páginas.

    GET /v3/remessas/MA123456789BR/eventos?limite=50&cursor=eyJpZCI6MTIzNH0
    Accept: application/json

## Criando uma remessa {#criando-uma-remessa}

O corpo da requisição segue o esquema abaixo. Campos marcados com `*` são obrigatórios.

```yaml
remetente*:
  documento*: "00.000.000/0001-00"
  endereco_coleta_id*: "end_8f2c..."
destinatario*:
  nome*: "Ana Souza"
  documento: "000.000.000-00"
  telefone: "+55 71 90000-0000"
  endereco*:
    cep*: "41820-021"
    logradouro*: "Av. Tancredo Neves"
    numero*: "1500"
    complemento: "Torre B, sala 1201"
servico*: EXPRESSO   # EXPRESSO | ECONOMICO | LOTACAO | REFRIGERADO
volumes*:
  - peso_kg*: 2.35
    altura_cm*: 20
    largura_cm*: 30
    comprimento_cm*: 40
    valor_declarado*: 349.90
nota_fiscal:
  chave: "29251100000000000100550010000482131000482130"
```

O **peso cubado** é calculado pela fórmula:

$$
P_{cubado} = \frac{A \times L \times C}{6000}
$$

onde $A$, $L$ e $C$ são altura, largura e comprimento em centímetros. É cobrado o maior valor entre o peso
real e o cubado: $P_{cobrado} = \max(P_{real}, P_{cubado})$.

Exemplo em Python:

```python
import os
import uuid

import requests

BASE = "https://sandbox.api.marealta.example/v3"


def criar_remessa(token: str, payload: dict) -> dict:
    """Cria uma remessa e devolve o JSON de resposta."""
    resp = requests.post(
        f"{BASE}/remessas",
        json=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Request-Id": str(uuid.uuid4()),
        },
        timeout=10,
    )
    # Erros 4xx trazem corpo com `codigo` e `mensagem`
    resp.raise_for_status()
    return resp.json()


# ## Isto NÃO é um título Markdown — é um comentário dentro do código
# # Nem isto. Um splitter ingênuo por "#" vai quebrar aqui.
if __name__ == "__main__":
    print(criar_remessa(os.environ["MA_TOKEN"], {"servico": "EXPRESSO"}))
```

E em JavaScript (Node 20+):

~~~javascript
const resp = await fetch(`${BASE}/remessas`, {
  method: "POST",
  headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});
if (!resp.ok) throw new Error(`Falha ${resp.status}: ${await resp.text()}`);
~~~

## Webhooks {#webhooks}

Os webhooks enviam um `POST` para a URL cadastrada a cada novo evento. A entrega é **pelo menos uma vez**
(*at-least-once*): seu sistema deve ser idempotente usando o campo `evento.id`.

<details>
<summary>Exemplo de payload de webhook (clique para expandir)</summary>

```json
{
  "tipo": "remessa.evento",
  "enviado_em": "2025-11-24T07:15:31-03:00",
  "evento": {
    "id": 98231774,
    "codigo": "ROT",
    "descricao": "Em rota de entrega",
    "remessa": "MA123456789BR",
    "local": { "cidade": "Salvador", "uf": "BA" }
  }
}
```

</details>

Validação da assinatura — cada chamada traz o cabeçalho `X-MA-Signature`, um HMAC-SHA256 do corpo:

```python
import hashlib
import hmac


def assinatura_valida(corpo: bytes, assinatura: str, segredo: str) -> bool:
    """Compara a assinatura recebida com a calculada."""
    esperado = hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, assinatura)
```

Política de reenvio: em caso de resposta diferente de `2xx`, tentamos novamente após 1, 5, 30, 120 e 720
minutos. Depois da 5ª falha, o webhook é **pausado** e o administrador da conta recebe um e-mail.

## Erros {#erros}

Todos os erros seguem o formato [RFC 9457][rfc9457] (*Problem Details*), com extensões próprias:

```json
{
  "type": "https://docs.marealta.example/erros/MA-1002",
  "title": "CEP inválido ou fora da área de cobertura",
  "status": 400,
  "codigo": "MA-1002",
  "detalhes": { "campo": "destinatario.endereco.cep", "valor": "99999-999" }
}
```

| Código | HTTP | Mensagem | Como resolver |
|--------|-----:|----------|---------------|
| `MA-1001` | 400 | Campo obrigatório ausente | Verifique o campo indicado em `detalhes.campo`. |
| `MA-1002` | 400 | CEP inválido ou fora da área de cobertura | Consulte `GET /v3/cobertura?cep=` antes de criar a remessa. |
| `MA-1003` | 422 | Peso cubado excede o limite do serviço | Use o serviço `LOTACAO` ou divida em mais volumes. |
| `MA-1004` | 422 | Produto controlado sem licença cadastrada | Envie a AFE/AE do remetente ao time de cadastro. |
| `MA-2001` | 401 | Token expirado | Renove com o *refresh token*; tokens de acesso duram 15 min. |
| `MA-2002` | 403 | Escopo insuficiente | Solicite o escopo ao administrador da conta. |
| `MA-3001` | 404 | Remessa não encontrada | Códigos ficam disponíveis até 180 dias após a entrega. |
| `MA-3002` | 409 | Remessa já coletada \| não pode ser cancelada | Abra uma solicitação de devolução. |
| `MA-4001` | 429 | Limite de requisições excedido | Respeite o cabeçalho `Retry-After`. |
| `MA-5001` | 503 | Serviço temporariamente indisponível | Repita com *backoff* exponencial (máx. 5 tentativas). |

## Limites e boas práticas {#limites-e-boas-praticas}

* **Limite padrão:** 600 req/min por `client_id` e 20 req/s em rajada.
* Prefira **webhooks** a *polling*; consultas repetidas ao mesmo código em menos de 60 s retornam
  cache e contam no limite.
* Use `If-None-Match` com o `ETag` da última resposta para economizar banda.
* Lotes: `POST /v3/remessas` aceita até **100** remessas por chamada no campo `itens`.
+ Datas sempre em ISO 8601 com fuso (`2025-11-24T07:15:30-03:00`).
+ Valores monetários em reais, com ponto decimal (`349.90`), nunca vírgula.
- Textos em UTF-8; caracteres como `ç`, `ã`, `°` e emojis 📦 são aceitos em observações.

Atalhos úteis no portal: <kbd>Ctrl</kbd> + <kbd>K</kbd> abre a busca; <kbd>G</kbd> depois <kbd>L</kbd>
abre os logs.<br>
Os logs ficam disponíveis por 30 dias.

> **Dica de desempenho**
>
> > Ao consultar muitos códigos, use `GET /v3/remessas?codigos=MA1...,MA2...` (até 50 por chamada) em vez
> > de chamadas individuais.
>
> — Equipe de Plataforma

## Exemplos completos {#exemplos-completos}

### Consulta SQL para conciliação

Muitos clientes gravam os eventos recebidos por webhook em uma tabela própria. Uma consulta útil para
encontrar remessas paradas:

```sql
-- remessas sem evento há mais de 72 horas
SELECT r.codigo,
       r.destinatario_uf,
       MAX(e.ocorrido_em) AS ultimo_evento
FROM   remessas r
JOIN   eventos  e ON e.remessa_codigo = r.codigo
WHERE  r.status NOT IN ('ENTREGUE', 'CANCELADA', 'DEVOLVIDA')
GROUP  BY r.codigo, r.destinatario_uf
HAVING MAX(e.ocorrido_em) < NOW() - INTERVAL '72 hours'
ORDER  BY ultimo_evento;
```

### Script de diagnóstico

```bash
#!/usr/bin/env bash
# ==========================================================
# Diagnóstico de conectividade com a API
# ==========================================================
set -euo pipefail

for host in auth.marealta.example api.marealta.example; do
  echo "## Testando $host"      # <- não é título!
  curl -s -o /dev/null -w "%{http_code} %{time_total}s\n" "https://$host/health"
done
```

### Diff de migração v2 → v3

```diff
- GET /v2/rastreio?codigo=MA123456789BR
+ GET /v3/remessas/MA123456789BR/eventos
- "data_hora": "24/11/2025 07:15"
+ "data": "2025-11-24T07:15:30-03:00"
```

## FAQ técnico {#faq-tecnico}

**A API tem SDK oficial?**
Sim, para Python e Node.js. Veja o repositório `marealta/sdk-*` no portal. Para outras linguagens, use a
especificação OpenAPI em `/v3/openapi.json`.

**Posso usar a API de homologação com dados reais?**
Não. O ambiente de homologação é limpo diariamente às 03h e **não** gera coletas reais. Dados pessoais reais
não devem ser usados ali (LGPD, art. 6º, III — princípio da necessidade).

**Qual a diferença entre `ENTREGUE` e `ENTREGUE_COM_RESSALVA`?**
A segunda indica que o destinatário recebeu, mas anotou avaria ou falta no canhoto. Ela abre automaticamente
um processo de análise.

**Por que o evento `TRF` aparece duplicado?**
Porque cada transbordo gera um evento. Uma remessa Campinas → Manaus pode ter 3 ou 4 eventos `TRF`.

Caracteres especiais que precisam de escape: \*asteriscos\*, \_sublinhados\_, \`crases\`, \# cerquilha,
\[colchetes\] e a barra vertical \| em tabelas.

![Diagrama da arquitetura de integração](./img/arquitetura-integracao.png "Arquitetura")

## Changelog {#changelog}

### 3.4.0 — 2025-11-28

- Novo endpoint `GET /v3/etiquetas/{codigo}.zpl`.
- Campo `previsao_entrega` passa a considerar feriados municipais.
- Webhooks com assinatura HMAC obrigatória.

### 3.3.2 — 2025-09-15

- Correção: eventos `AUS` duplicados em reentregas.
- Limite de lote aumentado de 50 para 100 remessas.

### 3.3.0 — 2025-07-01

- Serviço `REFRIGERADO` disponível para todas as filiais do Nordeste.
- Novo erro `MA-1004` para produtos controlados.

### 3.2.0 — 2025-04-10

- Paginação por cursor em todas as listagens.
- **Depreciado:** parâmetro `pagina` (removido na 4.0).

### 3.1.0 — 2025-02-03

- Suporte a `If-None-Match`/`ETag`.
- Cabeçalho `X-Request-Id` ecoado nas respostas.

### 3.0.0 — 2024-11-20

- Lançamento da v3: novo modelo de remessas, OAuth 2.0 e Problem Details.
- ~~Autenticação por chave fixa~~ (removida).


---

[^ficticio]: Empresa fictícia. Todos os domínios usam o sufixo reservado `.example` (RFC 2606).
[^lgpd]: Lei nº 13.709/2018 — Lei Geral de Proteção de Dados Pessoais.

[rfc9457]: https://www.rfc-editor.org/rfc/rfc9457 "Problem Details for HTTP APIs"
