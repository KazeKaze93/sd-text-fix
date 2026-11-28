/** How the new text is drawn. The server keeps the same names (text_fix/web.py, LOOK_DEFAULTS). */
export interface Look {
  font: string
  color: string
  ownColor: boolean
  size: number
  fill: number
  matchWeight: boolean
  weight: number
  uneven: number
  seed: number
  shading: number
  opacity: number
  soften: number
  shiftX: number
  shiftY: number
}

/** The settings of the model pass that are kept between sessions. */
export interface Model {
  strength: number
  steps: number
  cfg: number
  sampler: string
  resolution: number
  padding: number
}

export type Point = [number, number]

/** How a selection was made: one of the found lines, or a click; and the clicks that extended it.
 * The server turns it back into the selection, on the same image, as often as it is asked. */
export interface Recipe {
  found?: number
  at?: Point
  reach?: number
  extend?: Point[]
}

/** A selection as the page draws it. */
export interface Shape {
  outline: Point[]
  quad: Point[]
  color: string
  width: number
  height: number
}

/** One selected line and what it should say. */
export interface Item {
  key: string
  recipe: Recipe
  shape: Shape
  text: string
}

export interface SessionInfo {
  session: string
  width: number
  height: number
  name: string
  found: Shape[]
  prompt: string
  negative: string
  history: number
  version: number
}

export interface Settings {
  look: Look
  model: Model
  reach: number
  showFound: boolean
}

export interface Options {
  fonts: string[]
  samplers: string[]
  canBlend: boolean
  host: 'a1111' | 'comfyui'
  settings: Settings
  defaults: { look: Look; model: Model }
}

export type Mode = 'new' | 'add' | 'extend'

export interface Status {
  text: string
  tone: 'info' | 'success' | 'warning' | 'error'
}
