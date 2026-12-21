import { Download, Printer } from 'lucide-react'
import { feetInches, NORTH_ROTATION, USE_LABELS } from '../lib/design_.js'
import { Button } from './ui.jsx'

const LAYERS = [
  ['A-WALL', 'Walls', 'var(--cad-wall)'],
  ['A-DOOR', 'Doors and arches', 'var(--cad-door)'],
  ['A-GLAZ', 'Windows', 'var(--cad-glass)'],
  ['A-FURN', 'Furniture', 'var(--cad-furn)'],
  ['A-AREA', 'Room names and sizes', 'var(--cad-size)'],
  ['A-DIMS', 'Dimensions', 'var(--cad-dim)'],
]
const thin = { vectorEffect: 'non-scaling-stroke', fill: 'none' }

/** A chain of dimensions along the front (bottom) or the left side, with architectural ticks. */
function DimChain({ points, side, offset, depth }) {
  const at = (p) => (side === 'front' ? [p, depth + offset] : [-offset, depth - p])
  const face = (p) => (side === 'front' ? [p, depth + 0.4] : [-0.4, depth - p])
  const first = at(points[0])
  const last = at(points[points.length - 1])
  return (
    <g stroke="var(--cad-dim)" fill="var(--cad-dim)">
      <line x1={first[0]} y1={first[1]} x2={last[0]} y2={last[1]} strokeWidth={1} style={thin} />
      {points.map((p) => {
        const [x, y] = at(p)
        const [fx, fy] = face(p)
        return (
          <g key={p}>
            <line x1={fx} y1={fy} x2={side === 'front' ? x : x - 0.4} y2={side === 'front' ? y + 0.4 : y} strokeWidth={0.75} style={thin} />
            <line x1={x - 0.3} y1={y + 0.3} x2={x + 0.3} y2={y - 0.3} strokeWidth={1.5} style={thin} />
          </g>
        )
      })}
      {points.slice(1).map((p, k) => {
        const a = points[k]
        const label = feetInches(p - a)
        if (side === 'front') {
          return (
            <text key={p} x={(a + p) / 2} y={depth + offset - 0.35} fontSize={0.7} textAnchor="middle" stroke="none">
              {label}
            </text>
          )
        }
        const y = depth - (a + p) / 2
        return (
          <text key={p} x={-offset - 0.35} y={y} fontSize={0.7} textAnchor="middle" stroke="none" transform={`rotate(-90 ${-offset - 0.35} ${y})`}>
            {label}
          </text>
        )
      })}
    </g>
  )
}

function RoomText({ room, selected }) {
  const { clear } = room
  const sideways = clear.width < 5
  const across = sideways ? clear.length : clear.width
  const cx = (clear.x0 + clear.x1) / 2
  const name = room.name.toUpperCase()
  const size = Math.max(0.35, Math.min(0.75, (across * 0.85) / (name.length * 0.62)))
  const small = Math.max(0.3, Math.min(0.6, (across * 0.85) / (clear.text.length * 0.55)))
  const lines = [
    [name, size, 'var(--cad-name)', 600],
    [clear.text, small, 'var(--cad-size)', 400],
    [`${clear.area} sqft`, small, 'var(--cad-area)', 400],
  ]
  return (
    <g data-room-text={room.index} opacity={selected ? 1 : 0.95}>
      {lines.map(([text, fontSize, fill, weight], k) => {
        const shift = (k - 1) * Math.max(size, 0.6) * 1.35
        return (
          <text
            key={k}
            fontSize={fontSize}
            fill={fill}
            fontWeight={weight}
            textAnchor="middle"
            dominantBaseline="middle"
            transform={sideways ? `translate(${cx + shift} 0) rotate(-90)` : undefined}
            x={sideways ? 0 : cx}
            y={sideways ? 0 : shift}
          >
            {text}
          </text>
        )
      })}
    </g>
  )
}

export default function FloorPlanCad({ geometry, floorIndex, selectedRoom, onSelectRoom, project, dxfHref }) {
  const floor = geometry.floors[floorIndex]
  const { width: W, depth: D } = geometry
  const sy = (y) => D - y
  const selected = selectedRoom == null ? null : floor.rooms[selectedRoom]
  const north = NORTH_ROTATION[geometry.roadSide] ?? 0

  return (
    <div className="cad print-plan overflow-hidden rounded-xl border border-line" style={{ background: 'var(--cad-bg)' }}>
      <div className="no-print flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
        <p className="text-sm text-gray-300">
          {floor.name} plan · click a room to see its details
        </p>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" href={dxfHref} download icon={Download}>
            Download DXF for AutoCAD
          </Button>
          <Button variant="secondary" icon={Printer} onClick={() => window.print()}>
            Download PDF
          </Button>
        </div>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_220px]">
        <svg
          viewBox={`-8 -3 ${W + 11} ${D + 16.5}`}
          className="block h-auto max-h-[78vh] w-full"
          role="img"
          aria-label={`${floor.name} floor plan, ${feetInches(W)} by ${feetInches(D)}`}
          style={{ fontFamily: 'Consolas, ui-monospace, monospace' }}
        >
          <rect x={-8} y={-3} width={W + 11} height={D + 16.5} fill="var(--cad-bg)" />

          {floor.rooms.map((room) => {
            const isSelected = room.index === selectedRoom
            return (
              <rect
                key={room.index}
                x={room.x}
                y={sy(room.y + room.length)}
                width={room.width}
                height={room.length}
                fill={isSelected ? 'var(--cad-select)' : 'transparent'}
                className="cursor-pointer outline-none focus-visible:fill-[var(--cad-select)]"
                role="button"
                tabIndex={0}
                aria-label={`${room.name}, ${room.clear.text}`}
                aria-pressed={isSelected}
                onClick={() => onSelectRoom(room.index)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    onSelectRoom(room.index)
                  }
                }}
              />
            )
          })}

          <g pointerEvents="none">
            {floor.furniture.map((item, k) => (
              <rect
                key={k}
                x={item.x0}
                y={sy(item.y1)}
                width={item.x1 - item.x0}
                height={item.y1 - item.y0}
                stroke="var(--cad-furn)"
                strokeWidth={item.kind === 'step' ? 0.6 : 0.9}
                style={thin}
              />
            ))}
            <path
              d={floor.plan.walls.map((loop) => `M${loop.map(([x, y]) => `${x},${sy(y)}`).join('L')}Z`).join('')}
              fill="var(--cad-wall)"
              fillRule="evenodd"
              stroke="var(--cad-line)"
              strokeWidth={0.75}
              vectorEffect="non-scaling-stroke"
            />
            {floor.plan.low.map(([x0, y0, x1, y1], k) => (
              <rect key={k} x={x0} y={sy(y1)} width={x1 - x0} height={y1 - y0} stroke="var(--cad-wall)" strokeWidth={1} style={thin} />
            ))}
            {floor.plan.glazing.map(([x0, y0, x1, y1], k) => (
              <line key={k} x1={x0} y1={sy(y0)} x2={x1} y2={sy(y1)} stroke="var(--cad-glass)" strokeWidth={1.25} style={thin} />
            ))}
            {floor.plan.dashed.map(([x0, y0, x1, y1], k) => (
              <line key={k} x1={x0} y1={sy(y0)} x2={x1} y2={sy(y1)} stroke="var(--cad-door)" strokeWidth={1} strokeDasharray="4 3" style={thin} />
            ))}
            {floor.plan.doors.map((door, k) => {
              const [hx, hy] = [door.hinge[0], sy(door.hinge[1])]
              const [cx, cy] = [door.closed[0], sy(door.closed[1])]
              const [ox, oy] = [door.open[0], sy(door.open[1])]
              const sweep = (cx - hx) * (oy - hy) - (cy - hy) * (ox - hx) > 0 ? 1 : 0
              return (
                <g key={k} stroke="var(--cad-door)">
                  <line x1={hx} y1={hy} x2={ox} y2={oy} strokeWidth={1.5} style={thin} />
                  <path d={`M${cx},${cy}A${door.width},${door.width} 0 0 ${sweep} ${ox},${oy}`} strokeWidth={0.9} style={thin} />
                </g>
              )
            })}
            {floor.rooms.map((room) => (
              <g key={room.index} transform={`translate(0 ${sy((room.clear.y0 + room.clear.y1) / 2)})`}>
                <RoomText room={room} selected={room.index === selectedRoom} />
              </g>
            ))}

            <DimChain points={floor.dims.front} side="front" offset={3} depth={D} />
            <DimChain points={[0, W]} side="front" offset={5.5} depth={D} />
            <DimChain points={floor.dims.left} side="left" offset={3} depth={D} />
            <DimChain points={[0, D]} side="left" offset={5.5} depth={D} />

            <g transform={`translate(${W + 1.5} 0.5) rotate(${north})`} stroke="var(--cad-line)" fill="var(--cad-line)">
              <circle r={1.1} strokeWidth={0.75} style={thin} />
              <path d="M0,-1.6 L0.55,0.6 L0,0.25 L-0.55,0.6Z" stroke="none" />
              <text y={-1.9} fontSize={0.8} textAnchor="middle" stroke="none" transform={`rotate(${-north} 0 -2.2)`}>
                N
              </text>
            </g>
            <text x={W / 2} y={D + 1.6} fontSize={0.6} textAnchor="middle" fill="var(--cad-dim)">
              ROAD ({(geometry.roadSide ?? 'south').toUpperCase()})
            </text>

            <g stroke="var(--cad-line)" fill="var(--cad-line)">
              <rect x={-6} y={D + 8} width={W + 6} height={7.5} strokeWidth={1} style={thin} />
              <line x1={W * 0.55} y1={D + 8} x2={W * 0.55} y2={D + 15.5} strokeWidth={1} style={thin} />
              <text x={-5.3} y={D + 9.6} fontSize={1} fontWeight={700} stroke="none">
                BuildWise
              </text>
              <text x={-5.3} y={D + 11.2} fontSize={0.6} stroke="none">
                {project.name} ({project.id})
              </text>
              <text x={-5.3} y={D + 12.4} fontSize={0.55} stroke="none">
                {floor.name} plan · {feetInches(W)} x {feetInches(D)} · units: feet
              </text>
              <text x={-5.3} y={D + 13.6} fontSize={0.5} stroke="none" opacity={0.8}>
                Layers: {LAYERS.map(([name]) => name).join(', ')}
              </text>
              <text x={(W * 0.55 + W) / 2} y={D + 11.4} fontSize={0.55} fontWeight={700} textAnchor="middle" fill="#ef4444" stroke="none">
                CONCEPT BY AI
              </text>
              <text x={(W * 0.55 + W) / 2} y={D + 12.4} fontSize={0.55} fontWeight={700} textAnchor="middle" fill="#ef4444" stroke="none">
                NOT FOR CONSTRUCTION
              </text>
            </g>
          </g>
        </svg>

        <aside className="grid content-start gap-5 border-t border-white/10 p-4 text-[13px] text-gray-200 lg:border-t-0 lg:border-l">
          <section>
            <h3 className="mb-2 text-xs font-semibold tracking-wide text-gray-400 uppercase">Layers</h3>
            <ul className="grid gap-1.5">
              {LAYERS.map(([name, label, colour]) => (
                <li key={name} className="flex items-center gap-2">
                  <span className="h-0.5 w-5 shrink-0" style={{ background: colour }} aria-hidden="true" />
                  <span className="font-mono text-gray-400">{name}</span> {label}
                </li>
              ))}
            </ul>
          </section>
          <section aria-live="polite">
            <h3 className="mb-2 text-xs font-semibold tracking-wide text-gray-400 uppercase">Selected room</h3>
            {selected ? (
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                <dt className="text-gray-400">Name</dt>
                <dd className="font-semibold">{selected.name}</dd>
                <dt className="text-gray-400">Type</dt>
                <dd>{USE_LABELS[selected.use]}</dd>
                <dt className="text-gray-400">Clear</dt>
                <dd style={{ color: 'var(--cad-size)' }}>{selected.clear.text}</dd>
                <dt className="text-gray-400">Grid</dt>
                <dd>{selected.grid}</dd>
                <dt className="text-gray-400">Area</dt>
                <dd style={{ color: 'var(--cad-area)' }}>{selected.clear.area} sqft</dd>
              </dl>
            ) : (
              <p className="text-gray-400">Click a room on the plan, in the 3D view or in the table.</p>
            )}
          </section>
        </aside>
      </div>
    </div>
  )
}
