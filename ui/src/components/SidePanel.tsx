import { Brush, Combine, Eraser, LoaderCircle, RotateCcw, Sparkles, Split, X } from 'lucide-react'

import { useStore } from '@/store'
import { Button } from '@/components/ui/button'
import { Field, Section, Select, SliderField, SwitchField, Textarea, Tooltip } from '@/components/ui/controls'
import { fontFamilyOf } from '@/fonts'
import { cn } from '@/lib/utils'

const fixed = (digits: number) => (value: number) => value.toFixed(digits)
const percent = (value: number) => `${Math.round(value * 100)}%`

function Lines() {
  const items = useStore((state) => state.items)
  const active = useStore((state) => state.active)
  const setActive = useStore((state) => state.setActive)
  const setText = useStore((state) => state.setText)
  const setErase = useStore((state) => state.setErase)
  const removeItem = useStore((state) => state.removeItem)
  const clearItems = useStore((state) => state.clearItems)
  const resetShape = useStore((state) => state.resetShape)
  const clearStrokes = useStore((state) => state.clearStrokes)
  const joinItems = useStore((state) => state.joinItems)
  const splitItem = useStore((state) => state.splitItem)
  const look = useStore((state) => state.look)

  return (
    <Section
      title="Text"
      aside={
        items.length > 0 && (
          <div className="flex items-center gap-1">
            {items.length > 1 && (
              <Tooltip content="Take all the selected lines as one block, as in a speech bubble or a sign: one text with line breaks">
                <Button variant="ghost" size="sm" onClick={() => void joinItems()} className="h-6 px-2 text-muted-foreground">
                  <Combine className="size-3.5" /> Join
                </Button>
              </Tooltip>
            )}
            <Button variant="ghost" size="sm" onClick={clearItems} className="h-6 px-2 text-muted-foreground">
              Clear
            </Button>
          </div>
        )
      }
    >
      {items.length === 0 ? (
        <p className="rounded-md border border-dashed px-3 py-4 text-center text-xs leading-relaxed text-muted-foreground">
          Click the text to replace on the image. Each line you pick gets a number here and a field for its new text.
        </p>
      ) : (
        <ol className="space-y-2">
          {items.map((item, index) => {
            const isActive = item.key === active
            const lines = Math.min(6, Math.max(1, item.text.split('\n').length))
            return (
              <li
                key={item.key}
                onPointerDown={() => setActive(item.key)}
                className={cn(
                  'rounded-md border border-transparent p-1.5 transition-colors',
                  isActive && 'border-chosen/50 bg-chosen/5',
                )}
              >
                <div className="flex items-start gap-2">
                  <span
                    className={cn(
                      'mt-1 flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-bold text-[#06281a]',
                      item.erase ? 'bg-destructive' : 'bg-chosen',
                    )}
                  >
                    {index + 1}
                  </span>
                  <Textarea
                    autoFocus={index === items.length - 1 && !item.text && !item.erase}
                    value={item.text}
                    rows={lines}
                    disabled={item.erase}
                    onChange={(event) => setText(item.key, event.target.value)}
                    placeholder={item.erase ? 'Erased: nothing is written here' : item.recipe.join ? 'One line per line of the block' : 'New text'}
                    style={{ fontFamily: fontFamilyOf(look.font) }}
                    className="min-h-8 resize-none py-1 text-[15px] leading-snug"
                  />
                  <Tooltip content={`Old letters: ${item.shape.color}, ${item.shape.width} × ${item.shape.height} px`}>
                    <span
                      className="mt-1.5 size-5 shrink-0 rounded border"
                      style={{ background: look.ownColor ? item.shape.color : look.color }}
                    />
                  </Tooltip>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => removeItem(item.key)}
                    aria-label={`Remove line ${index + 1}`}
                  >
                    <X />
                  </Button>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-1 pl-8">
                  <Tooltip content="Erase the old letters and write nothing in their place">
                    <Button
                      variant={item.erase ? 'destructive' : 'ghost'}
                      size="sm"
                      className="h-6 px-2 text-xs"
                      onClick={() => setErase(item.key, !item.erase)}
                    >
                      <Eraser className="size-3" /> Erase only
                    </Button>
                  </Tooltip>
                  {item.recipe.shape && (
                    <Tooltip content="Put the place for the new text back where the letters gave it">
                      <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={() => void resetShape(item.key)}>
                        <RotateCcw className="size-3" /> Shape
                      </Button>
                    </Tooltip>
                  )}
                  {item.recipe.paint && (
                    <Tooltip content="Remove the brush strokes of this line">
                      <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={() => void clearStrokes(item.key)}>
                        <Brush className="size-3" /> Strokes {item.recipe.paint.length}
                      </Button>
                    </Tooltip>
                  )}
                  {item.recipe.join && (
                    <Tooltip content="Take the block apart into its lines again">
                      <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={() => void splitItem(item.key)}>
                        <Split className="size-3" /> Split {item.recipe.join.length}
                      </Button>
                    </Tooltip>
                  )}
                </div>
              </li>
            )
          })}
        </ol>
      )}
    </Section>
  )
}

function Letters() {
  const options = useStore((state) => state.options)
  const look = useStore((state) => state.look)
  const setLook = useStore((state) => state.setLook)
  const fonts = options?.fonts ?? [look.font]

  return (
    <Section title="Letters">
      <Field label="Font">
        <Select
          value={look.font}
          onValueChange={(font) => setLook({ font })}
          options={fonts}
          renderOption={(font) => <span style={{ fontFamily: fontFamilyOf(font) }}>{font}</span>}
        />
      </Field>
      <div className="flex items-end gap-3">
        <Field label="Color">
          <label
            className={cn(
              'flex h-8 w-24 cursor-pointer items-center gap-2 rounded-md border border-input px-2',
              look.ownColor && 'opacity-50',
            )}
          >
            <input
              type="color"
              value={look.color}
              onChange={(event) => setLook({ color: event.target.value, ownColor: false })}
              className="size-5 cursor-pointer appearance-none border-0 bg-transparent p-0 [&::-webkit-color-swatch]:rounded [&::-webkit-color-swatch]:border-0 [&::-webkit-color-swatch-wrapper]:p-0"
            />
            <span className="font-mono text-xs uppercase">{look.color}</span>
          </label>
        </Field>
        <div className="flex-1 pb-1.5">
          <SwitchField
            label="Old letters' color"
            hint="Every line keeps the color its old letters had. Picking a color turns this off."
            checked={look.ownColor}
            onChange={(ownColor) => setLook({ ownColor })}
          />
        </div>
      </div>
      <SliderField
        label="Size"
        hint="1.00 gives letters as tall as the old ones"
        value={look.size}
        onChange={(size) => setLook({ size })}
        min={0.5}
        max={2}
        step={0.01}
        format={fixed(2)}
      />
      <SliderField
        label="Spread to the old width"
        hint="A text shorter than the old one is spread towards the old width: spacing first, then wider letters"
        value={look.fill}
        onChange={(fill) => setLook({ fill })}
        min={0}
        max={1}
        step={0.05}
        format={percent}
      />
      <SwitchField
        label="Strokes as thick as the old letters'"
        checked={look.matchWeight}
        onChange={(matchWeight) => setLook({ matchWeight })}
      />
      <SliderField
        label="Thinner / bolder"
        value={look.weight}
        onChange={(weight) => setLook({ weight })}
        min={-1}
        max={1}
        step={0.05}
        format={fixed(2)}
        disabled={look.matchWeight}
      />
      <div className="grid grid-cols-[1fr_auto] items-end gap-3">
        <SliderField
          label="Hand-made unevenness"
          hint="Tilts, shifts and resizes each letter a little, as hand lettering is"
          value={look.uneven}
          onChange={(uneven) => setLook({ uneven })}
          min={0}
          max={1}
          step={0.05}
          format={percent}
        />
        <Tooltip content="Another roll of the dice for the unevenness">
          <Button
            variant="outline"
            size="sm"
            disabled={!look.uneven}
            onClick={() => setLook({ seed: (look.seed + 1) % 1000 })}
          >
            <Sparkles /> {look.seed}
          </Button>
        </Tooltip>
      </div>
    </Section>
  )
}

function Surface() {
  const look = useStore((state) => state.look)
  const setLook = useStore((state) => state.setLook)
  return (
    <Section
      title="On the surface"
      aside={
        (look.shiftX !== 0 || look.shiftY !== 0) && (
          <Button
            variant="ghost"
            size="sm"
            className="h-6 px-2 text-muted-foreground"
            onClick={() => setLook({ shiftX: 0, shiftY: 0 })}
          >
            <RotateCcw className="size-3" /> Place
          </Button>
        )
      }
    >
      <SliderField
        label="Light and shadow of the surface"
        hint="Where the surface under a letter is brighter or darker, so is the letter"
        value={look.shading}
        onChange={(shading) => setLook({ shading })}
        min={0}
        max={1}
        step={0.05}
        format={percent}
      />
      <div className="grid grid-cols-2 gap-3">
        <SliderField
          label="Opacity"
          value={look.opacity}
          onChange={(opacity) => setLook({ opacity })}
          min={0.3}
          max={1}
          step={0.01}
          format={percent}
        />
        <SliderField
          label="Soft edges"
          value={look.soften}
          onChange={(soften) => setLook({ soften })}
          min={0}
          max={3}
          step={0.1}
          format={(value) => `${value.toFixed(1)} px`}
        />
        <SliderField
          label="Move right"
          hint="In letter heights"
          value={look.shiftX}
          onChange={(shiftX) => setLook({ shiftX })}
          min={-2}
          max={2}
          step={0.02}
          format={fixed(2)}
        />
        <SliderField
          label="Move down"
          hint="In letter heights"
          value={look.shiftY}
          onChange={(shiftY) => setLook({ shiftY })}
          min={-2}
          max={2}
          step={0.02}
          format={fixed(2)}
        />
      </div>
    </Section>
  )
}

function ModelPass() {
  const options = useStore((state) => state.options)
  const model = useStore((state) => state.model)
  const setModel = useStore((state) => state.setModel)
  const prompt = useStore((state) => state.prompt)
  const negative = useStore((state) => state.negative)
  const setPrompt = useStore((state) => state.setPrompt)
  const setNegative = useStore((state) => state.setNegative)

  if (options && !options.canBlend) {
    return (
      <Section title="Model pass">
        <p className="text-xs leading-relaxed text-muted-foreground">
          In ComfyUI the model pass belongs to the workflow: feed the node's <b>image</b> and <b>mask</b> outputs to an
          inpainting pass at a denoise of 0.25 to 0.35. What you select and type here is kept in the node.
        </p>
      </Section>
    )
  }

  const samplers = options?.samplers.length ? options.samplers : [model.sampler]
  return (
    <Section title="Model pass">
      <SliderField
        label="Denoising strength"
        hint="0.25 to 0.35 keeps the letters readable; higher brings the gibberish back"
        value={model.strength}
        onChange={(strength) => setModel({ strength })}
        min={0.05}
        max={0.6}
        step={0.01}
        format={fixed(2)}
      />
      <Field label="Prompt" hint="Taken from the image when it carries one. Leave out words that ask for text.">
        <Textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={3} placeholder="Empty works too" />
      </Field>
      <Field label="Negative prompt">
        <Textarea value={negative} onChange={(event) => setNegative(event.target.value)} rows={2} />
      </Field>
      <Field label="Sampler">
        <Select value={model.sampler} onValueChange={(sampler) => setModel({ sampler })} options={samplers} />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <SliderField label="Steps" value={model.steps} onChange={(steps) => setModel({ steps })} min={4} max={60} step={1} />
        <SliderField label="CFG" value={model.cfg} onChange={(cfg) => setModel({ cfg })} min={1} max={15} step={0.5} />
        <SliderField
          label="Resolution"
          hint="The size the spot is enlarged to: 1024 for SDXL, 512 to 768 for SD 1.5"
          value={model.resolution}
          onChange={(resolution) => setModel({ resolution })}
          min={512}
          max={1536}
          step={64}
        />
        <SliderField
          label="Context"
          hint="How much of the surroundings the model sees, in pixels"
          value={model.padding}
          onChange={(padding) => setModel({ padding })}
          min={16}
          max={256}
          step={8}
          format={(value) => `${value} px`}
        />
      </div>
    </Section>
  )
}

/** Everything that is set rather than clicked: the texts, the look, the model pass. */
export function SidePanel() {
  const options = useStore((state) => state.options)
  const session = useStore((state) => state.session)
  const items = useStore((state) => state.items)
  const blending = useStore((state) => state.blending)
  const blend = useStore((state) => state.blend)
  const ready = !!session && items.some((item) => item.text.trim() || item.erase)

  return (
    <aside className="flex w-[340px] shrink-0 flex-col border-l bg-card">
      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
        <Lines />
        <Letters />
        <Surface />
        <ModelPass />
      </div>
      {options?.canBlend !== false && (
        <div className="border-t p-3">
          <Button size="lg" className="w-full" disabled={!ready || blending} onClick={() => void blend()}>
            {blending ? <LoaderCircle className="animate-spin" /> : <Sparkles />}
            Blend in with the model
          </Button>
          <p className="mt-1.5 text-center text-[11px] text-muted-foreground">Ctrl + Enter</p>
        </div>
      )}
    </aside>
  )
}
