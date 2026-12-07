import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { TraceNode } from '../types'

const PANE_CONTEXT = 'consumo-contexto'
const PANE_TRACE = 'consumo-rastreio'
const MAX_NODES = 300
const MAX_DRAWN = 40

const isExpanded = atom({ plugin: 'painel-de-consumo', key: 'isExpanded' } as const, false)
const tick = atom({ plugin: 'painel-de-consumo', key: 'tick' } as const, 0)
const trace = atom({ plugin: 'painel-de-consumo', key: 'trace' } as const, [], {
  shape: 'trace-1',
})

const WINDOW_LABEL: Record<string, string> = {
  five_hour: '5h',
  seven_day: 'semana',
}

function formatLeft(resetsAt: string | undefined, now: number): string {
  if (!resetsAt) return '—'
  const ms = Date.parse(resetsAt) - now
  if (!Number.isFinite(ms) || ms <= 0) return 'agora'
  const minutes = Math.floor(ms / 60000)
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  const mins = minutes % 60
  if (days > 0) return `${days}d ${hours}h`
  if (hours > 0) return `${hours}h ${String(mins).padStart(2, '0')}m`
  return `${mins}m`
}

function bar(percent: number, width = 8): string {
  const filled = Math.max(0, Math.min(width, Math.round((percent / 100) * width)))
  return '█'.repeat(filled) + '░'.repeat(width - filled)
}

function tone(percent: number): string {
  if (percent >= 85) return 'red'
  if (percent >= 60) return 'yellow'
  return 'green'
}

function tokens(n: number | undefined): string {
  if (n === undefined) return '—'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`
  return String(n)
}

function usd(n: number | undefined): string {
  return n === undefined ? '—' : `$${n.toFixed(2)}`
}

function seconds(ms: number): string {
  const s = Math.round(ms / 1000)
  return s >= 60 ? `${Math.floor(s / 60)}m${String(s % 60).padStart(2, '0')}s` : `${s}s`
}

function clockTime(ms: number): string {
  const d = new Date(ms)
  return [d.getHours(), d.getMinutes(), d.getSeconds()].map(n => String(n).padStart(2, '0')).join(':')
}

function escapeXml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function clip(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text
}

type AgentFigures = { tokenCount: number; usd?: number; status: string }

type DrawnNode = {
  id: string
  label: string
  sub: string
  kind: 'root' | 'agent' | 'tool' | 'skill'
  depth: number
  row: number
  parent?: string
  isRunning: boolean
}

const KIND_COLOR: Record<DrawnNode['kind'], string> = {
  root: '#888888',
  agent: '#3b82f6',
  skill: '#a855f7',
  tool: '#9ca3af',
}

function layout(
  nodes: TraceNode[],
  agents: Map<string, AgentFigures>,
  now: number,
): DrawnNode[] {
  const shown = nodes.slice(-MAX_DRAWN)
  const ids = new Set(shown.map(n => n.id))
  const children = new Map<string, TraceNode[]>()
  for (const node of shown) {
    const parent = node.parentId && ids.has(node.parentId) ? node.parentId : 'root'
    children.set(parent, [...(children.get(parent) ?? []), node])
  }

  const out: DrawnNode[] = [
    { id: 'root', label: 'Sessão', sub: '', kind: 'root', depth: 0, row: 0, isRunning: false },
  ]
  let row = 1
  const walk = (parent: string, depth: number) => {
    for (const node of children.get(parent) ?? []) {
      const info = agents.get(node.id)
      const isRunning = info ? info.status === 'running' : node.endedAt === undefined
      const parts: string[] = [seconds((node.endedAt ?? now) - node.startedAt)]
      if (info) {
        parts.push(`${tokens(info.tokenCount)} tok`)
        if (info.usd !== undefined) parts.push(usd(info.usd))
      }
      out.push({
        id: node.id,
        label: clip(node.detail ? `${node.name}: ${node.detail}` : node.name, 26),
        sub: parts.join(' · '),
        kind: node.kind,
        depth,
        row: row++,
        parent,
        isRunning,
      })
      walk(node.id, depth + 1)
    }
  }
  walk('root', 1)
  return out
}

function graph(drawn: DrawnNode[]): { source: string; width: number; height: number } {
  const colW = 210
  const boxW = 190
  const rowH = 42
  const maxDepth = Math.max(...drawn.map(n => n.depth))
  const width = (maxDepth + 1) * colW
  const height = drawn.length * rowH + 8
  const byId = new Map(drawn.map(n => [n.id, n]))
  const lines: string[] = []
  const boxes: string[] = []

  for (const node of drawn) {
    const x = node.depth * colW
    const y = node.row * rowH + 4
    const parent = node.parent ? byId.get(node.parent) : undefined
    if (parent) {
      const px = parent.depth * colW + boxW
      const py = parent.row * rowH + 4 + 17
      lines.push(
        `<path d="M${px} ${py} C${px + 10} ${py} ${x - 10} ${y + 17} ${x} ${y + 17}" fill="none" stroke="#888" stroke-opacity="0.6"/>`,
      )
    }
    const color = KIND_COLOR[node.kind]
    const dash = node.isRunning ? ' stroke-dasharray="4 2"' : ''
    boxes.push(
      `<rect x="${x}" y="${y}" width="${boxW}" height="34" rx="6" fill="${color}" fill-opacity="0.18" stroke="${color}" stroke-width="1.5"${dash}/>` +
        `<text x="${x + 8}" y="${y + 14}" font-size="12" font-weight="600" fill="currentColor">${escapeXml(node.label)}</text>` +
        (node.sub
          ? `<text x="${x + 8}" y="${y + 28}" font-size="10" fill="currentColor" fill-opacity="0.7">${escapeXml(node.sub)}</text>`
          : ''),
    )
  }

  return {
    width,
    height,
    source: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" font-family="sans-serif">${lines.join('')}${boxes.join('')}</svg>`,
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'consumo',
      description: 'Abre o painel de consumo e contexto (/consumo rastreio abre o mapa de execução)',
    })

    return next(e)
  })

  on('command.run', { command: 'consumo' }, async ($, e) => {
    const wantsTrace = String((e as { args?: string }).args ?? '').includes('rastreio')
    await $.ui.open(
      wantsTrace
        ? { id: PANE_TRACE, title: 'Rastreio' }
        : { id: PANE_CONTEXT, title: 'Consumo' },
    )

    return { text: wantsTrace ? 'Rastreio aberto.' : 'Painel de consumo aberto.' }
  })

  on('session.measure', async ($, e, next) => {
    await update($, tick, n => n + 1)

    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    await update($, trace, () => [])
    await update($, tick, n => n + 1)

    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    if (e.tool === 'Agent') return next(e)

    const node: TraceNode = {
      id: e.tool_use_id,
      kind: 'tool',
      name: e.tool,
      parentId: e.agentId,
      startedAt: await $.clock.now(),
    }
    await update($, trace, list => [...list, node].slice(-MAX_NODES))
    const ran = await next(e)
    const endedAt = await $.clock.now()
    await update($, trace, list =>
      list.map(one => (one.id === node.id ? { ...one, endedAt } : one)),
    )

    return ran
  })

  on('skill.prompt', async ($, e, next) => {
    const at = await $.clock.now()
    const node: TraceNode = {
      id: `skill-${at}-${e.skill}`,
      kind: 'skill',
      name: e.skill,
      startedAt: at,
      endedAt: at,
    }
    await update($, trace, list => [...list, node].slice(-MAX_NODES))

    return next(e)
  })

  on('agent.spawn', async ($, e, next) => {
    const started = await next(e)
    const agentId = 'agentId' in started ? started.agentId : undefined

    if (agentId) {
      const node: TraceNode = {
        id: agentId,
        kind: 'agent',
        name: e.subagentType,
        detail: e.description,
        parentId: (e as { parentAgentId?: string }).parentAgentId,
        startedAt: await $.clock.now(),
      }
      await update($, trace, list => [...list, node].slice(-MAX_NODES))
    }

    return started
  })

  on('agent.report', async ($, e, next) => {
    const endedAt = await $.clock.now()
    await update($, trace, list =>
      list.map(one => (one.id === e.agentId ? { ...one, endedAt } : one)),
    )

    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)

    await read($, tick)
    const open = await read($, isExpanded)
    const usage = await $.session.usage()
    const now = await $.clock.now()
    const { Box, Text, Button } = $.ui.resolve(e)

    const windows = usage.rateLimits.filter(w => w.kind !== 'spend_limit')
    const contextPercent = usage.context.percent
    const agents = open ? await $.agent.list() : []

    return (
      <Box flexDirection="column" paddingX={1}>
        <Button key="toggle" plain onPress={() => update($, isExpanded, v => !v)}>
          <Text dimColor>Uso </Text>
          {windows.length === 0 && <Text dimColor>limites indisponíveis · </Text>}
          {windows.map((w, i) => (
            <Text>
              {i > 0 && <Text dimColor> · </Text>}
              <Text dimColor>{WINDOW_LABEL[w.kind] ?? w.kind} </Text>
              <Text color={tone(w.percentUsed)}>{Math.round(w.percentUsed)}%</Text>
              <Text dimColor> {formatLeft(w.resetsAt, now)}</Text>
            </Text>
          ))}
          <Text dimColor> · ctx </Text>
          <Text color={tone(contextPercent ?? 0)}>
            {contextPercent === undefined ? '—' : `${Math.round(contextPercent)}%`}
          </Text>
          <Text dimColor> {open ? '▴' : '▾'}</Text>
        </Button>

        {open && (
          <Box flexDirection="column">
            <Text>
              <Text bold>Custo: </Text>
              {usd(usage.cost?.usd)}
              <Text dimColor> (estimativa)</Text>
            </Text>
            <Text>
              <Text bold>Contexto: </Text>
              {tokens(usage.context.tokens)} de {tokens(usage.context.window)} tokens
              {usage.promptCache && (
                <Text dimColor>
                  {' '}· cache {usage.promptCache.ttl}
                  {usage.promptCache.recacheTokens !== undefined &&
                    ` · recache ${tokens(usage.promptCache.recacheTokens)}`}
                </Text>
              )}
            </Text>
            {agents.length > 0 && <Text bold>Agentes:</Text>}
            {agents.slice(0, 5).map(a => (
              <Text dimColor>
                {a.status === 'running' ? '▶' : '·'} {a.type}: {clip(a.description, 40)} —{' '}
                {tokens(a.tokenCount)} tok
                {a.cost ? ` · ${usd(a.cost.usd)}` : ''}
              </Text>
            ))}
            <Box flexDirection="row" gap={2} marginTop={1}>
              <Button key="atualizar" onPress={() => update($, tick, n => n + 1)}>
                Atualizar
              </Button>
              <Button
                key="contexto"
                onPress={() => $.ui.open({ id: PANE_CONTEXT, title: 'Consumo' })}
              >
                Gerenciar contexto e consumo
              </Button>
              <Button
                key="rastreio"
                onPress={() => $.ui.open({ id: PANE_TRACE, title: 'Rastreio' })}
              >
                Rastreio da execução
              </Button>
            </Box>
          </Box>
        )}
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: PANE_CONTEXT }, async ($, e) => {
    await read($, tick)
    const { Box, Text, Button } = $.ui.resolve(e)
    const usage = await $.session.usage({ breakdown: 'summary' })
    const now = await $.clock.now()
    const breakdown = usage.context.breakdown
    const total = breakdown?.maxTokens ?? usage.context.window

    return (
      <Box flexDirection="column" gap={1}>
        <Box flexDirection="row" gap={2}>
          <Button key="atualizar" onPress={() => update($, tick, n => n + 1)}>
            Atualizar
          </Button>
          <Text dimColor>lido às {clockTime(now)}</Text>
        </Box>
        <Box flexDirection="column">
          <Text bold>Limites da conta</Text>
          {usage.rateLimits.length === 0 && <Text dimColor>Sem leitura de limites.</Text>}
          {usage.rateLimits.map(w => (
            <Text>
              {WINDOW_LABEL[w.kind] ?? w.kind}:{' '}
              <Text color={tone(w.percentUsed)}>
                {bar(w.percentUsed, 12)} {w.percentUsed}%
              </Text>
              <Text dimColor> · reinicia em {formatLeft(w.resetsAt, now)}</Text>
            </Text>
          ))}
        </Box>
        <Box flexDirection="column">
          <Text bold>
            Janela de contexto ({breakdown?.modelLabel ?? breakdown?.model ?? 'modelo atual'})
          </Text>
          <Text>
            {tokens(breakdown?.totalTokens ?? usage.context.tokens)} / {tokens(total)} tokens
            {breakdown ? ` · ${Math.round(breakdown.percentage)}%` : ''}
          </Text>
          {breakdown?.autoCompactThreshold !== undefined && (
            <Text dimColor>
              autocompact {breakdown.isAutoCompactEnabled ? 'ligado' : 'desligado'} em{' '}
              {tokens(breakdown.autoCompactThreshold)}
            </Text>
          )}
          {(breakdown?.categories ?? [])
            .filter(c => !c.isDeferred)
            .map(c => (
              <Text>
                {clip(c.name, 28).padEnd(28)} {bar((c.tokens / total) * 100, 12)} {tokens(c.tokens)}
              </Text>
            ))}
        </Box>
        <Box flexDirection="column">
          <Text bold>Custo da sessão</Text>
          <Text>
            {usd(usage.cost?.usd)} <Text dimColor>(estimativa local, não é a fatura)</Text>
          </Text>
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: PANE_TRACE }, async ($, e) => {
    await read($, tick)
    const { Box, Text, Svg } = $.ui.resolve(e)
    const nodes = await read($, trace)
    const now = await $.clock.now()
    const list = await $.agent.list()
    const info = new Map<string, AgentFigures>(
      list.map(a => [
        a.id,
        { tokenCount: a.tokenCount, usd: a.cost?.usd, status: a.status as string },
      ]),
    )

    if (nodes.length === 0) {
      return <Text dimColor>Nenhuma execução registrada neste prompt ainda.</Text>
    }

    const drawn = layout(nodes, info, now)
    const g = graph(drawn)

    return (
      <Box flexDirection="column">
        <Text dimColor>
          azul: subagente · roxo: skill · cinza: ferramenta · tracejado: em execução (últimos{' '}
          {MAX_DRAWN} nós)
        </Text>
        <Svg
          source={g.source}
          width={g.width}
          height={g.height}
          alt={`Mapa de execução com ${drawn.length} nós`}
        />
      </Box>
    )
  })
}
