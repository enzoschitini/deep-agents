export type TraceKind = 'agent' | 'tool' | 'skill'

export type TraceNode = {
  id: string
  kind: TraceKind
  name: string
  detail?: string
  parentId?: string
  startedAt: number
  endedAt?: number
}

declare module 'claude-code' {
  interface PluginState {
    'painel-de-consumo': {
      isExpanded: boolean
      tick: number
      trace: Shaped<TraceNode[]>
    }
  }
}
