import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { ImageUp, LoaderCircle, Maximize, ZoomIn, ZoomOut } from 'lucide-react'

import { api } from '@/api'
import { useStore } from '@/store'
import type { Point, Shape } from '@/types'
import { Button } from '@/components/ui/button'
import { ToggleGroup, Tooltip } from '@/components/ui/controls'
import { cn } from '@/lib/utils'

const MIN_ZOOM = 0.05
const MAX_ZOOM = 8
const DRAG = 4 // pixels the pointer may move and still make a click

interface View {
  scale: number
  x: number
  y: number
}

function points(outline: Point[]) {
  return outline.map(([x, y]) => `${x},${y}`).join(' ')
}

function inside([x, y]: Point, polygon: Point[]) {
  let hit = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i]
    const [xj, yj] = polygon[j]
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit
  }
  return hit
}

function center(shape: Shape): Point {
  const sum = shape.quad.reduce((acc, [x, y]) => [acc[0] + x, acc[1] + y], [0, 0])
  return [sum[0] / shape.quad.length, sum[1] / shape.quad.length]
}

/** A found line that a selection already covers (picked as it is, or grown out of it). */
function covered(shape: Shape, chosen: Shape[]) {
  const middle = center(shape)
  return chosen.some((other) => inside(middle, other.outline))
}

/** The image to click on, with what was found and what is selected drawn over it. */
export function Canvas({ onOpenFile }: { onOpenFile: () => void }) {
  const session = useStore((state) => state.session)
  const items = useStore((state) => state.items)
  const showFound = useStore((state) => state.showFound)
  const view = useStore((state) => state.view)
  const setView = useStore((state) => state.setView)
  const resultVersion = useStore((state) => state.resultVersion)
  const loading = useStore((state) => state.loading)
  const picking = useStore((state) => state.picking)
  const blending = useStore((state) => state.blending)
  const pick = useStore((state) => state.pick)

  const box = useRef<HTMLDivElement>(null)
  const [frame, setFrame] = useState({ width: 0, height: 0 })
  const [zoom, setZoom] = useState<View | null>(null) // null: fit to the window
  const drag = useRef<{ x: number; y: number; view: View; moved: boolean } | null>(null)
  const [hover, setHover] = useState<number | null>(null)

  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const observer = new ResizeObserver(() => setFrame({ width: element.clientWidth, height: element.clientHeight }))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // A new image starts fitted to the window.
  useEffect(() => setZoom(null), [session?.session, session?.version])

  const fit = useCallback((): View => {
    if (!session || !frame.width || !frame.height) return { scale: 1, x: 0, y: 0 }
    const pad = 24
    const scale = Math.min((frame.width - pad * 2) / session.width, (frame.height - pad * 2) / session.height, 4)
    return { scale, x: (frame.width - session.width * scale) / 2, y: (frame.height - session.height * scale) / 2 }
  }, [session, frame])

  const current = zoom ?? fit()

  const zoomAt = (factor: number, cx: number, cy: number) => {
    const scale = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, current.scale * factor))
    const ratio = scale / current.scale
    setZoom({ scale, x: cx - (cx - current.x) * ratio, y: cy - (cy - current.y) * ratio })
  }

  const onWheel = (event: React.WheelEvent) => {
    if (!session) return
    const rect = box.current!.getBoundingClientRect()
    zoomAt(Math.exp(-event.deltaY * 0.0015), event.clientX - rect.left, event.clientY - rect.top)
  }

  const onPointerDown = (event: React.PointerEvent) => {
    if (!session || (event.button !== 0 && event.button !== 1)) return
    ;(event.target as Element).setPointerCapture?.(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY, view: current, moved: event.button === 1 }
  }

  const onPointerMove = (event: React.PointerEvent) => {
    const start = drag.current
    if (!start) return
    const dx = event.clientX - start.x
    const dy = event.clientY - start.y
    if (!start.moved && Math.hypot(dx, dy) < DRAG) return
    start.moved = true
    setZoom({ ...start.view, x: start.view.x + dx, y: start.view.y + dy })
  }

  const onPointerUp = (event: React.PointerEvent) => {
    const start = drag.current
    drag.current = null
    if (!start || start.moved || !session || event.button !== 0) return
    const rect = box.current!.getBoundingClientRect()
    const x = (event.clientX - rect.left - current.x) / current.scale
    const y = (event.clientY - rect.top - current.y) / current.scale
    if (x < 0 || y < 0 || x >= session.width || y >= session.height) return
    void pick(Math.round(x), Math.round(y))
  }

  if (!session) {
    return (
      <div ref={box} className="flex flex-1 items-center justify-center bg-canvas p-8">
        {loading ? (
          <LoaderCircle className="size-8 animate-spin text-muted-foreground" />
        ) : (
          <button
            type="button"
            onClick={onOpenFile}
            className="flex max-w-md flex-col items-center gap-3 rounded-xl border-2 border-dashed border-input px-12 py-10 text-center text-muted-foreground transition-colors hover:border-primary hover:text-foreground"
          >
            <ImageUp className="size-10" />
            <span className="text-base font-medium text-foreground">Drop an image here</span>
            <span>or paste it, or click to open a file. From the WebUI, the editor opens with the image the gallery shows.</span>
          </button>
        )}
      </div>
    )
  }

  const showResult = view === 'result' && resultVersion !== null
  const url = showResult
    ? api.imageUrl(session.session, 'result', resultVersion!)
    : api.imageUrl(session.session, 'image', session.version)
  const stroke = 2 / current.scale
  const label = 14 / current.scale

  return (
    <div className="relative flex min-h-0 flex-1 flex-col bg-canvas">
      <div
        ref={box}
        className={cn('relative min-h-0 flex-1 overflow-hidden', picking ? 'cursor-progress' : 'cursor-crosshair')}
        onWheel={onWheel}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onAuxClick={(event) => event.preventDefault()}
      >
        <div
          className="absolute top-0 left-0 origin-top-left"
          style={{
            width: session.width,
            height: session.height,
            transform: `translate(${current.x}px, ${current.y}px) scale(${current.scale})`,
          }}
        >
          <img
            src={url}
            alt=""
            draggable={false}
            className="pointer-events-none block size-full select-none shadow-2xl"
            style={{ imageRendering: current.scale > 2 ? 'pixelated' : 'auto' }}
          />
          <svg
            className="absolute inset-0 size-full overflow-visible"
            viewBox={`0 0 ${session.width} ${session.height}`}
            onPointerLeave={() => setHover(null)}
          >
            {showFound &&
              !showResult &&
              session.found.map((shape, index) =>
                covered(
                  shape,
                  items.map((item) => item.shape),
                ) ? null : (
                  <polygon
                    key={index}
                    points={points(shape.outline)}
                    fill={hover === index ? 'hsl(var(--found) / 0.18)' : 'transparent'}
                    stroke="hsl(var(--found))"
                    strokeWidth={stroke}
                    strokeDasharray={`${6 / current.scale} ${4 / current.scale}`}
                    onPointerEnter={() => setHover(index)}
                  />
                ),
              )}
            {items.map((item, index) => {
              const [lx, ly] = item.shape.quad[0]
              return (
                <g key={item.key} opacity={showResult ? 0.35 : 1}>
                  <polygon
                    points={points(item.shape.outline)}
                    fill="transparent"
                    stroke="hsl(var(--chosen))"
                    strokeWidth={stroke}
                  />
                  <polygon
                    className="tf-march"
                    points={points(item.shape.outline)}
                    fill="transparent"
                    stroke="rgba(0,0,0,0.6)"
                    strokeWidth={stroke}
                    strokeDasharray={`${8 / current.scale} ${16 / current.scale}`}
                  />
                  <g transform={`translate(${lx} ${ly - label * 0.4})`}>
                    <circle r={label * 0.75} fill="hsl(var(--chosen))" />
                    <text
                      textAnchor="middle"
                      dominantBaseline="central"
                      fontSize={label}
                      fontWeight={700}
                      fill="#06281a"
                    >
                      {index + 1}
                    </text>
                  </g>
                </g>
              )
            })}
          </svg>
        </div>
        {(loading || blending) && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-black/25">
            <div className="flex items-center gap-2 rounded-full bg-popover px-4 py-2 text-sm shadow-lg">
              <LoaderCircle className="size-4 animate-spin" />
              {blending ? 'Blending the letters in…' : 'Looking for text…'}
            </div>
          </div>
        )}
      </div>

      <div className="pointer-events-none absolute top-3 left-3 flex gap-2">
        <div className="pointer-events-auto rounded-md bg-popover/90 shadow backdrop-blur">
          <ToggleGroup
            value={showResult ? 'result' : 'image'}
            onValueChange={(value) => setView(value)}
            items={[
              { value: 'image', label: 'Original', hint: 'The image as it is, with the outlines to click (O)' },
              { value: 'result', label: 'Result', hint: 'The image with the new text (O)' },
            ]}
            className="border-0"
          />
        </div>
      </div>

      <div className="pointer-events-none absolute right-3 bottom-3 flex items-center gap-1 rounded-md bg-popover/90 p-1 shadow backdrop-blur">
        <Tooltip content="Zoom out" side="top">
          <Button
            variant="ghost"
            size="icon-sm"
            className="pointer-events-auto"
            onClick={() => zoomAt(1 / 1.25, frame.width / 2, frame.height / 2)}
          >
            <ZoomOut />
          </Button>
        </Tooltip>
        <span className="w-12 text-center text-xs tabular-nums text-muted-foreground">
          {Math.round(current.scale * 100)}%
        </span>
        <Tooltip content="Zoom in" side="top">
          <Button
            variant="ghost"
            size="icon-sm"
            className="pointer-events-auto"
            onClick={() => zoomAt(1.25, frame.width / 2, frame.height / 2)}
          >
            <ZoomIn />
          </Button>
        </Tooltip>
        <Tooltip content="Fit to the window" side="top">
          <Button variant="ghost" size="icon-sm" className="pointer-events-auto" onClick={() => setZoom(null)}>
            <Maximize />
          </Button>
        </Tooltip>
      </div>
    </div>
  )
}
