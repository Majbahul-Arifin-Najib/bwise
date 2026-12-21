import { useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { Line, OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import { feetInches, FLOOR_TINTS } from '../lib/design_.js'

// One shared box shape and one material per colour keep the scene fast.
const UNIT_BOX = new THREE.BoxGeometry(1, 1, 1)
const MATERIALS = new Map()
function material(colour, { opacity = 1, emissive } = {}) {
  const key = `${colour}|${opacity}|${emissive}`
  if (!MATERIALS.has(key)) {
    MATERIALS.set(
      key,
      new THREE.MeshStandardMaterial({
        color: colour,
        roughness: 0.85,
        transparent: opacity < 1,
        opacity,
        depthWrite: opacity === 1,
        ...(emissive && { emissive, emissiveIntensity: 0.35 }),
      }),
    )
  }
  return MATERIALS.get(key)
}

const WALL = '#f1ede6'
const GLASS = '#8ec5e8'
const SELECTED = '#f97316'
const DIM = '#0891b2'
const CUT = 4
const FURNITURE = {
  bed: '#bfa58a', wardrobe: '#8b6f4e', table: '#a47e5a', sofa: '#7c8aa5', tv: '#3f3f46', chair: '#a47e5a',
  counter: '#a8a29e', fridge: '#e5e7eb', wc: '#f8fafc', basin: '#f8fafc', shower: '#bfdbfe', desk: '#a47e5a',
  shelf: '#8b6f4e', mat: '#15803d', car: '#475569', step: '#d6d3d1', landing: '#d6d3d1', machine: '#52525b', panel: '#71717a',
}

/** Plan coordinates (feet: x along the front, y from the front to the back, z up) to the 3D scene. */
const toScene = (geometry, x, y, z) => [x - geometry.width / 2, z, geometry.depth / 2 - y]

function Block({ box, base, geometry, colour, opts, onPick }) {
  return (
    <mesh
      geometry={UNIT_BOX}
      material={material(colour, opts)}
      position={toScene(geometry, (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2, base + (box.z0 + box.z1) / 2)}
      scale={[Math.max(box.x1 - box.x0, 0.01), Math.max(box.z1 - box.z0, 0.01), Math.max(box.y1 - box.y0, 0.01)]}
      onClick={onPick}
    />
  )
}

/**
 * Moves the HTML labels over the canvas to where their 3D points are on screen, every frame.
 * Plain HTML on top of the canvas, so the labels never become part of the 3D scene.
 */
function LabelProjector({ labels, elements }) {
  const point = new THREE.Vector3()
  useFrame(({ camera, size }) => {
    for (const label of labels) {
      const element = elements.current.get(label.key)
      if (!element) continue
      point.set(...label.position).project(camera)
      const behind = point.z > 1
      element.style.visibility = behind ? 'hidden' : 'visible'
      element.style.transform = `translate(${((point.x + 1) / 2) * size.width}px, ${((1 - point.y) / 2) * size.height}px) translate(-50%, -50%)`
    }
  })
  return null
}

function DimensionLines({ geometry, floor, height }) {
  const side = -3
  const at = (x, y, z) => toScene(geometry, x, y, z)
  return (
    <group>
      <Line points={floor.dims.front.map((x) => at(x, -3, 0.05))} color={DIM} lineWidth={1.5} />
      {floor.dims.front.map((x) => (
        <Line key={`f${x}`} points={[at(x, -2.4, 0.05), at(x, -3.6, 0.05)]} color={DIM} lineWidth={1.5} />
      ))}
      <Line points={floor.dims.left.map((y) => at(side, y, 0.05))} color={DIM} lineWidth={1.5} />
      {floor.dims.left.map((y) => (
        <Line key={`l${y}`} points={[at(side - 0.6, y, 0.05), at(side + 0.6, y, 0.05)]} color={DIM} lineWidth={1.5} />
      ))}
      <Line points={[at(side, -3, 0), at(side, -3, height)]} color={DIM} lineWidth={1.5} />
    </group>
  )
}

function dimensionLabels(geometry, floor, height) {
  const at = (x, y, z) => toScene(geometry, x, y, z)
  const { front, left } = floor.dims
  return [
    ...front.slice(1).map((x, k) => ({ key: `df${k}`, position: at((x + front[k]) / 2, -4.3, 0.05), text: feetInches(x - front[k]) })),
    ...left.slice(1).map((y, k) => ({ key: `dl${k}`, position: at(-4.6, (y + left[k]) / 2, 0.05), text: feetInches(y - left[k]) })),
    {
      key: 'dh',
      position: at(-4.2, -3, height / 2),
      text: height === geometry.floorHeight ? `${feetInches(height)} floor to floor` : `${feetInches(height)} high`,
    },
  ]
}

function Floor({ geometry, floor, base, detailed, cutaway, selection, onSelect }) {
  const pick = (room) => (event) => {
    // Ignore the click that ends a drag to turn the model.
    if (event.delta > 4) return
    event.stopPropagation()
    onSelect(floor.level, room)
  }
  return (
    <group>
      {floor.rooms.map((room) => {
        const isSelected = selection.floor === floor.level && selection.room === room.index
        const { clear } = room
        return (
          <Block
            key={`r${room.index}`}
            box={{ x0: clear.x0, x1: clear.x1, y0: clear.y0, y1: clear.y1, z0: 0, z1: 0.06 }}
            base={base}
            geometry={geometry}
            colour={isSelected ? SELECTED : FLOOR_TINTS[room.use] ?? '#e7e5e4'}
            opts={isSelected ? { emissive: SELECTED } : undefined}
            onPick={pick(room.index)}
          />
        )
      })}
      {floor.walls.map((piece, k) => {
        if (detailed && cutaway && piece.z0 >= CUT) return null
        const box = detailed && cutaway ? { ...piece, z1: Math.min(piece.z1, CUT) } : piece
        const opts = !detailed ? { opacity: 0.22 } : piece.kind === 'glass' ? { opacity: 0.45 } : undefined
        return <Block key={`w${k}`} box={box} base={base} geometry={geometry} colour={piece.kind === 'glass' ? GLASS : WALL} opts={opts} />
      })}
      {detailed &&
        floor.furniture.map((item, k) => {
          const isSelected = selection.floor === floor.level && selection.room === item.room
          return (
            <Block
              key={`f${k}`}
              box={item}
              base={base}
              geometry={geometry}
              colour={FURNITURE[item.kind] ?? '#a8a29e'}
              opts={isSelected && item.kind !== 'step' && item.kind !== 'landing' ? { emissive: SELECTED } : undefined}
              onPick={pick(item.room)}
            />
          )
        })}
    </group>
  )
}

export default function DesignViewer3D({ geometry, view, selection, onSelect }) {
  const [cutaway, setCutaway] = useState(false)
  const [dims, setDims] = useState(true)
  const elements = useRef(new Map())
  const { width: W, depth: D, floorHeight: H, slab } = geometry
  const all = view === 'all'
  const floors = all ? geometry.floors : [geometry.floors[view]]
  const height = all ? H * geometry.floors.length : H
  const reach = Math.max(W, D, height)
  // Start from the front-left (the road side), far enough back to see the whole building.
  const radius = Math.hypot(W, D, height) / 2
  const distance = (radius / Math.sin((20 * Math.PI) / 180)) * 1.05
  const direction = new THREE.Vector3(-0.55, 0.62, 0.8).normalize()
  const camera = direction.multiplyScalar(distance).add(new THREE.Vector3(0, height / 3, 0)).toArray()
  const toggle = 'h-9 rounded-lg px-3 text-sm font-medium focus-visible:outline-2 focus-visible:outline-action'

  // Room labels (name and clear size); small rooms only when selected. Not in the all-floors view.
  const labels = all
    ? []
    : floors[0].rooms
        .filter((room) => room.clear.area >= 50 || (selection.floor === floors[0].level && selection.room === room.index))
        .map((room) => {
          const { clear } = room
          return {
            key: `room${room.index}`,
            position: toScene(geometry, (clear.x0 + clear.x1) / 2, (clear.y0 + clear.y1) / 2, 1),
            name: room.name,
            text: clear.text,
            strong: selection.floor === floors[0].level && selection.room === room.index,
          }
        })
  if (dims) labels.push(...dimensionLabels(geometry, floors[0], height))

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
        <div className="flex rounded-lg border border-line p-0.5" role="group" aria-label="Walls">
          {[
            [false, 'Full walls'],
            [true, 'Cutaway at 4 ft'],
          ].map(([value, label]) => (
            <button
              key={label}
              type="button"
              aria-pressed={cutaway === value}
              disabled={all}
              onClick={() => setCutaway(value)}
              className={`${toggle} h-8 disabled:opacity-50 ${cutaway === value ? 'bg-ink text-white' : 'hover:bg-gray-100'}`}
            >
              {label}
            </button>
          ))}
        </div>
        <button
          type="button"
          aria-pressed={dims}
          onClick={() => setDims(!dims)}
          className={`${toggle} border border-line ${dims ? 'bg-ink text-white' : 'hover:bg-gray-100'}`}
        >
          Dimensions
        </button>
        <p className="ml-auto text-[13px] text-muted">Drag to turn · scroll to zoom · click a room</p>
      </div>
      <div className="relative h-[460px] overflow-hidden bg-gradient-to-b from-sky-100 to-stone-100 sm:h-[560px]" data-testid="design-3d">
        <Canvas
          frameloop="demand"
          dpr={[1, 2]}
          camera={{ position: camera, fov: 40, near: 0.5, far: reach * 20 }}
          onPointerMissed={() => onSelect(selection.floor, null)}
        >
          <ambientLight intensity={1.6} />
          <directionalLight position={[W, height * 3, D * 1.5]} intensity={1.6} />
          <directionalLight position={[-W, height, -D]} intensity={0.5} />
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} material={material('#e7e5e4')}>
            <planeGeometry args={[W + 30, D + 30]} />
          </mesh>
          {floors.map((floor) => (
            <Floor
              key={floor.level}
              geometry={geometry}
              floor={floor}
              base={all ? floor.level * H : 0}
              detailed={!all}
              cutaway={cutaway}
              selection={selection}
              onSelect={onSelect}
            />
          ))}
          {all &&
            geometry.floors.map((floor) => (
              <Block
                key={`s${floor.level}`}
                box={{ x0: 0, y0: 0, x1: W, y1: D, z0: H - slab, z1: H }}
                base={floor.level * H}
                geometry={geometry}
                colour="#d6d3d1"
                opts={{ opacity: 0.35 }}
              />
            ))}
          {dims && <DimensionLines geometry={geometry} floor={floors[0]} height={height} />}
          <LabelProjector labels={labels} elements={elements} />
          <OrbitControls makeDefault target={[0, height / 3, 0]} maxPolarAngle={Math.PI / 2.05} />
        </Canvas>
        <div className="pointer-events-none absolute inset-0" aria-hidden="true">
          {labels.map((label) => (
            <div
              key={label.key}
              ref={(element) => (element ? elements.current.set(label.key, element) : elements.current.delete(label.key))}
              className={`absolute top-0 left-0 rounded-md px-1.5 py-0.5 text-center text-[11px] leading-tight whitespace-nowrap shadow-sm ${
                label.strong ? 'bg-action text-white' : label.name ? 'bg-white/90 text-ink' : 'bg-cyan-50/90 text-cyan-800'
              }`}
              style={{ transform: 'translate(-9999px, 0)' }}
            >
              {label.name && <span className="block font-semibold">{label.name}</span>}
              {label.text}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
