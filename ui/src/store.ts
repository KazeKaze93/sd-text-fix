import { create } from 'zustand'

import { api, type ItemBody } from './api'
import { tellHost, type NodeState } from './bridge'
import type { Item, Look, Mode, Model, Options, Recipe, SessionInfo, Shape, Status } from './types'

const FALLBACK_LOOK: Look = {
  font: 'Arial Bold',
  color: '#ffffff',
  ownColor: true,
  size: 1,
  fill: 0.6,
  matchWeight: true,
  weight: 0,
  uneven: 0,
  seed: 0,
  shading: 0.6,
  opacity: 1,
  soften: 0.7,
  shiftX: 0,
  shiftY: 0,
}

const FALLBACK_MODEL: Model = { strength: 0.3, steps: 24, cfg: 5, sampler: 'Euler a', resolution: 1024, padding: 64 }

const HINT = 'Click the text to replace. Yellow outlines are what the search found.'

let nextKey = 1
let previewTicket = 0

function bodyOf(items: Item[]): ItemBody[] {
  return items.map((item) => ({ recipe: item.recipe, text: item.text }))
}

function sameShape(a: Shape, b: Shape) {
  return a.quad.length === b.quad.length && a.quad.every((point, i) => point[0] === b.quad[i][0] && point[1] === b.quad[i][1])
}

interface State {
  options: Options | null
  theme: 'dark' | 'light'
  tab: string
  node: string | null
  session: SessionInfo | null
  items: Item[]
  mode: Mode
  reach: number
  showFound: boolean
  look: Look
  model: Model
  prompt: string
  negative: string
  view: 'result' | 'image'
  resultVersion: number | null
  loading: boolean
  picking: boolean
  blending: boolean
  blended: boolean
  status: Status

  init: (options: Options) => void
  setTheme: (theme: 'dark' | 'light') => void
  setTab: (tab: string) => void
  openFile: (file: Blob, name: string) => Promise<void>
  openUrl: (url: string, name: string) => Promise<void>
  openNode: (node: string, state: NodeState) => Promise<void>
  pick: (x: number, y: number) => Promise<void>
  setText: (key: string, text: string) => void
  removeItem: (key: string) => void
  clearItems: () => void
  findAgain: () => Promise<void>
  setMode: (mode: Mode) => void
  setReach: (reach: number) => void
  setShowFound: (show: boolean) => void
  setLook: (patch: Partial<Look>) => void
  setModel: (patch: Partial<Model>) => void
  setPrompt: (prompt: string) => void
  setNegative: (negative: string) => void
  setView: (view: 'result' | 'image') => void
  preview: () => Promise<void>
  blend: () => Promise<void>
  apply: () => Promise<void>
  undo: () => Promise<void>
  save: () => Promise<void>
  toGallery: () => void
  setStatus: (text: string, tone?: Status['tone']) => void
}

export const useStore = create<State>((set, get) => {
  const fail = (error: unknown) => set({ status: { text: error instanceof Error ? error.message : String(error), tone: 'error' } })

  /** A new image (or the same one after "Use as the image" or "Undo"): nothing is selected on it. */
  const opened = (session: SessionInfo, keepPrompt = false) => {
    set((state) => ({
      session,
      items: [],
      view: 'result',
      resultVersion: null,
      blended: false,
      prompt: keepPrompt ? state.prompt : session.prompt,
      negative: keepPrompt ? state.negative : session.negative,
      status: {
        text: session.found.length
          ? `Found ${session.found.length}. ${HINT}`
          : 'No text found by itself. Click right on a letter of the text to replace.',
        tone: 'info',
      },
    }))
  }

  /** ComfyUI keeps the selections and the look in the node: tell it after every change. */
  const tellNode = () => {
    const { node, items, look } = get()
    if (node) tellHost({ type: 'TF_STATE', state: { items: bodyOf(items), look } })
  }

  return {
    options: null,
    theme: 'dark',
    tab: 'txt2img',
    node: null,
    session: null,
    items: [],
    mode: 'new',
    reach: 0.3,
    showFound: true,
    look: FALLBACK_LOOK,
    model: FALLBACK_MODEL,
    prompt: '',
    negative: '',
    view: 'result',
    resultVersion: null,
    loading: false,
    picking: false,
    blending: false,
    blended: false,
    status: { text: 'Drop an image here, paste one, or open a file.', tone: 'info' },

    init: (options) =>
      set({
        options,
        look: { ...FALLBACK_LOOK, ...options.settings.look },
        model: { ...FALLBACK_MODEL, ...options.settings.model },
        reach: options.settings.reach,
        showFound: options.settings.showFound,
      }),

    setTheme: (theme) => set({ theme }),
    setTab: (tab) => set({ tab }),

    openFile: async (file, name) => {
      set({ loading: true, status: { text: 'Opening the image and looking for text…', tone: 'info' } })
      try {
        opened(await api.upload(file, name))
      } catch (error) {
        fail(error)
      } finally {
        set({ loading: false })
      }
    },

    openUrl: async (url, name) => {
      set({ loading: true, status: { text: 'Opening the image and looking for text…', tone: 'info' } })
      try {
        const response = await fetch(url)
        if (!response.ok) throw new Error(`Could not load the image (${response.status}).`)
        opened(await api.upload(await response.blob(), name))
      } catch (error) {
        fail(error)
      } finally {
        set({ loading: false })
      }
    },

    openNode: async (node, state) => {
      set({ node, loading: true, status: { text: 'Opening the image the node received…', tone: 'info' } })
      if (state.look) set((current) => ({ look: { ...current.look, ...state.look } }))
      try {
        const session = await api.node(node)
        opened(session)
        const saved = (state.items || []).filter((item) => item && item.recipe)
        if (saved.length) {
          const { selections } = await api.resolve(session.session, saved)
          const items: Item[] = []
          saved.forEach((item, index) => {
            const shape = selections[index]
            if (shape) items.push({ key: `i${nextKey++}`, recipe: item.recipe, shape, text: item.text || '' })
          })
          set({ items })
        }
      } catch (error) {
        fail(error)
      } finally {
        set({ loading: false })
      }
    },

    pick: async (x, y) => {
      const { session, mode, items, reach, picking } = get()
      if (!session || picking) return
      const last = items[items.length - 1]
      const extend: Recipe | undefined = mode === 'extend' && last ? last.recipe : undefined
      set({ picking: true })
      try {
        const answer = await api.pick(session.session, x, y, reach, extend)
        if (!answer.recipe || !answer.selection) {
          set({ status: { text: 'No text found there. Click right on a letter, or widen the search area.', tone: 'warning' } })
          return
        }
        const shape = answer.selection
        const recipe = answer.recipe
        set((state) => {
          let next: Item[]
          if (extend && last) {
            next = state.items.map((item) => (item.key === last.key ? { ...item, recipe, shape } : item))
          } else {
            const existing = state.items.find((item) => sameShape(item.shape, shape))
            if (mode === 'add') {
              next = existing ? state.items : [...state.items, { key: `i${nextKey++}`, recipe, shape, text: '' }]
            } else {
              next = [existing ?? { key: `i${nextKey++}`, recipe, shape, text: '' }]
            }
          }
          return {
            items: next,
            status: {
              text:
                next.length > 1
                  ? `${next.length} lines selected. Type the new text for each.`
                  : `Selected: ${shape.width} × ${shape.height} px. Type the new text.`,
              tone: 'info',
            },
          }
        })
        tellNode()
      } catch (error) {
        fail(error)
      } finally {
        set({ picking: false })
      }
    },

    setText: (key, text) => {
      set((state) => ({ items: state.items.map((item) => (item.key === key ? { ...item, text } : item)) }))
      tellNode()
    },

    removeItem: (key) => {
      set((state) => ({ items: state.items.filter((item) => item.key !== key) }))
      tellNode()
    },

    clearItems: () => {
      set({ items: [], status: { text: HINT, tone: 'info' } })
      tellNode()
    },

    findAgain: async () => {
      const { session } = get()
      if (!session) return
      set({ loading: true })
      try {
        const { found } = await api.find(session.session)
        set((state) => ({
          session: state.session ? { ...state.session, found } : state.session,
          items: [],
          status: { text: found.length ? `Found ${found.length}. ${HINT}` : 'No text found by itself.', tone: 'info' },
        }))
        tellNode()
      } catch (error) {
        fail(error)
      } finally {
        set({ loading: false })
      }
    },

    setMode: (mode) => set({ mode }),
    setReach: (reach) => set({ reach }),
    setShowFound: (showFound) => set({ showFound }),

    setLook: (patch) => {
      set((state) => ({ look: { ...state.look, ...patch } }))
      tellNode()
    },

    setModel: (patch) => set((state) => ({ model: { ...state.model, ...patch } })),
    setPrompt: (prompt) => set({ prompt }),
    setNegative: (negative) => set({ negative }),
    setView: (view) => set({ view }),

    preview: async () => {
      const { session, items, look } = get()
      if (!session) return
      const ticket = ++previewTicket
      try {
        const answer = await api.preview(session.session, bodyOf(items), look)
        if (ticket !== previewTicket) return // a newer preview is on its way
        set({ resultVersion: answer.empty ? null : answer.version, blended: false, view: 'result' })
      } catch (error) {
        if (ticket === previewTicket) fail(error)
      }
    },

    blend: async () => {
      const { session, items, look, model, prompt, negative, blending } = get()
      if (!session || blending) return
      if (!items.some((item) => item.text.trim())) {
        set({ status: { text: 'Type the new text first.', tone: 'warning' } })
        return
      }
      previewTicket++ // a preview still on its way must not cover the blended result
      set({ blending: true, status: { text: 'The model is blending the letters in…', tone: 'info' } })
      try {
        const answer = await api.blend(session.session, bodyOf(items), look, { ...model, prompt, negative })
        set({
          resultVersion: answer.version,
          view: 'result',
          blended: answer.blended,
          status: answer.blended
            ? { text: 'Blended in. Save it, send it on, or use it as the image to go on.', tone: 'success' }
            : { text: answer.warning || 'The model pass failed.', tone: 'warning' },
        })
      } catch (error) {
        fail(error)
      } finally {
        set({ blending: false })
      }
    },

    apply: async () => {
      const { session, resultVersion } = get()
      if (!session || resultVersion === null) return
      try {
        opened(await api.apply(session.session), true)
        tellNode()
      } catch (error) {
        fail(error)
      }
    },

    undo: async () => {
      const { session } = get()
      if (!session || !session.history) return
      try {
        opened(await api.undo(session.session), true)
        tellNode()
      } catch (error) {
        fail(error)
      }
    },

    save: async () => {
      const { session, tab } = get()
      if (!session) return
      try {
        const { path } = await api.save(session.session, tab)
        set({ status: { text: `Saved: ${path}`, tone: 'success' } })
      } catch (error) {
        fail(error)
      }
    },

    toGallery: () => {
      const { session } = get()
      if (session) tellHost({ type: 'TF_TO_GALLERY', session: session.session })
    },

    setStatus: (text, tone = 'info') => set({ status: { text, tone } }),
  }
})
