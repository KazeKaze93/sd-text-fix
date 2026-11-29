import {
  Brush,
  Eye,
  EyeOff,
  FolderOpen,
  FolderSync,
  Grid3x3,
  ImageUp,
  Images,
  Paintbrush,
  MousePointerClick,
  PenTool,
  Plus,
  Save,
  ScanSearch,
  Spline,
  Undo2,
  Wand2,
  X,
} from 'lucide-react'

import { useState } from 'react'

import { inFrame, tellHost } from '@/bridge'
import { Batch } from '@/components/Batch'
import { useStore } from '@/store'
import { Button } from '@/components/ui/button'
import { Slider, ToggleGroup, Tooltip } from '@/components/ui/controls'
import { cn } from '@/lib/utils'

/** A label that a narrow window leaves out: the icon and its tooltip stay. */
function Wide({ children }: { children: React.ReactNode }) {
  return <span className="hidden xl:inline">{children}</span>
}

/** The tools for picking text, and what is done with the result. */
export function TopBar({ onOpenFile }: { onOpenFile: () => void }) {
  const options = useStore((state) => state.options)
  const session = useStore((state) => state.session)
  const mode = useStore((state) => state.mode)
  const setMode = useStore((state) => state.setMode)
  const showFound = useStore((state) => state.showFound)
  const setShowFound = useStore((state) => state.setShowFound)
  const reach = useStore((state) => state.reach)
  const setReach = useStore((state) => state.setReach)
  const brush = useStore((state) => state.brush)
  const setBrush = useStore((state) => state.setBrush)
  const findAgain = useStore((state) => state.findAgain)
  const resultVersion = useStore((state) => state.resultVersion)
  const undo = useStore((state) => state.undo)
  const apply = useStore((state) => state.apply)
  const save = useStore((state) => state.save)
  const toGallery = useStore((state) => state.toGallery)
  const node = useStore((state) => state.node)
  const [folder, setFolder] = useState(false)
  const hasResult = resultVersion !== null
  const a1111 = options?.host !== 'comfyui'

  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b bg-card px-3">
      <div className="mr-1 flex items-center gap-2 font-semibold">
        <Wand2 className="size-4 text-primary" />
        Text Fix
      </div>

      <div className={cn('flex items-center gap-2', !session && 'pointer-events-none opacity-40')}>
        <ToggleGroup
          value={mode}
          onValueChange={setMode}
          items={[
            { value: 'new', label: <><MousePointerClick /> <Wide>Select</Wide></>, hint: 'A click selects one line, and only it' },
            { value: 'add', label: <><Plus /> <Wide>Add a line</Wide></>, hint: 'A click adds one more line, with a number of its own' },
            {
              value: 'extend',
              label: <><Spline /> <Wide>Extend</Wide></>,
              hint: 'A click joins a missed letter or a second word to the active line',
            },
            {
              value: 'brush',
              label: <><Brush /> <Wide>Brush</Wide></>,
              hint: 'Paint over what has to go together with the letters of the active line',
            },
            {
              value: 'path',
              label: <><PenTool /> <Wide>Path</Wide></>,
              hint: 'Drag a line for the new text of the active line to follow, from its start to its end',
            },
            {
              value: 'warp',
              label: <><Grid3x3 /> <Wide>Warp</Wide></>,
              hint: 'Drag the points of a grid to bend the new letters of the active line, as over a bump or a fold',
            },
          ]}
        />
        <Tooltip content="Look for text over the whole image again">
          <Button variant="ghost" size="sm" onClick={() => void findAgain()}>
            <ScanSearch /> <Wide>Find text</Wide>
          </Button>
        </Tooltip>
        <Tooltip content={showFound ? 'Hide what the search found' : 'Show what the search found'}>
          <Button variant="ghost" size="icon-sm" onClick={() => setShowFound(!showFound)} aria-label="Show what was found">
            {showFound ? <Eye /> : <EyeOff />}
          </Button>
        </Tooltip>
        {mode === 'brush' ? (
          <Tooltip content="The size of the brush, on the screen">
            <div className="flex w-36 items-center gap-2 text-xs text-muted-foreground">
              <span>Size</span>
              <Slider value={[brush]} min={2} max={60} step={1} onValueChange={(values) => setBrush(values[0])} />
            </div>
          </Tooltip>
        ) : (
          <Tooltip content="How far from a click the letters are looked for">
            <div className="flex w-32 items-center gap-2 text-xs text-muted-foreground">
              <span>Reach</span>
              <Slider value={[reach]} min={0.1} max={1} step={0.05} onValueChange={(values) => setReach(values[0])} />
            </div>
          </Tooltip>
        )}
      </div>

      <div className="ml-auto flex items-center gap-1.5">
        {node ? (
          <span className="mr-2 text-xs text-muted-foreground">
            Kept in the node: run the workflow to apply it.
          </span>
        ) : (
          <>
            <Tooltip content="Open another image file">
              <Button variant="ghost" size="icon-sm" onClick={onOpenFile} aria-label="Open a file">
                <FolderOpen />
              </Button>
            </Tooltip>
            <Tooltip content="A whole folder at once: the same list of new texts on every image in it">
              <Button variant="ghost" size="icon-sm" onClick={() => setFolder(true)} aria-label="A whole folder">
                <FolderSync />
              </Button>
            </Tooltip>
            {folder && <Batch onClose={() => setFolder(false)} />}
            <Tooltip content="Go back to the image before the last “Use as the image”">
              <Button variant="ghost" size="sm" disabled={!session?.history} onClick={() => void undo()}>
                <Undo2 /> <Wide>Undo</Wide>
              </Button>
            </Tooltip>
            <Tooltip content="The result becomes the image, to go on with the next text">
              <Button variant="secondary" size="sm" disabled={!hasResult} onClick={() => void apply()}>
                Use as the image
              </Button>
            </Tooltip>
          </>
        )}
        {a1111 && (
          <Tooltip content="Save the result into the host's output folder">
            <Button variant="secondary" size="sm" disabled={!session} onClick={() => void save()}>
              <Save /> Save
            </Button>
          </Tooltip>
        )}
        {a1111 && inFrame && !node && (
          <>
            <Tooltip content="Send the result, with the generation parameters, to the img2img tab">
              <Button
                variant="ghost"
                size="sm"
                disabled={!session}
                onClick={() => session && tellHost({ type: 'TF_SEND', session: session.session, target: 'img2img' })}
              >
                <ImageUp /> <Wide>img2img</Wide>
              </Button>
            </Tooltip>
            <Tooltip content="Send the result, with the generation parameters, to the inpaint tab">
              <Button
                variant="ghost"
                size="sm"
                disabled={!session}
                onClick={() => session && tellHost({ type: 'TF_SEND', session: session.session, target: 'inpaint' })}
              >
                <Paintbrush /> <Wide>Inpaint</Wide>
              </Button>
            </Tooltip>
          </>
        )}
        {a1111 && inFrame && !node && (
          <Tooltip content="Put the result into the gallery of the tab it came from, and close">
            <Button size="sm" disabled={!session} onClick={toGallery}>
              <Images /> To gallery
            </Button>
          </Tooltip>
        )}
        {inFrame && (
          <Tooltip content="Close (Esc)">
            <Button variant="ghost" size="icon-sm" onClick={() => tellHost({ type: 'TF_CLOSE' })} aria-label="Close">
              <X />
            </Button>
          </Tooltip>
        )}
      </div>
    </header>
  )
}
