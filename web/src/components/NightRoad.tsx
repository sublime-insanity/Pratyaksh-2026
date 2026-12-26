import type { ReactNode } from 'react'

/** A dark road with a pit and two barricades. With the torch on, only the reflectors shine back. */
const NIGHT = { stripe: '#3d2629', board: '#3f3f49', frame: '#2b2b33' }
const LIT = { stripe: '#ff5a3a', board: '#fffdf2', frame: '#5b5a62' }

function Barricade({ x, y, scale, torch }: { x: number; y: number; scale: number; torch: boolean }) {
  const c = torch ? LIT : NIGHT
  return (
    <g className="hazard" transform={`translate(${x} ${y}) scale(${scale})`}>
      <path d="M-72-122V0M72-122V0M-94 0h44M50 0h44" stroke={c.frame} strokeWidth="9" />
      <g clipPath="url(#boards)">
        <rect className="glow" x="-90" y="-112" width="180" height="90" fill={c.board} />
        {[-130, -70, -10, 50, 110].map((a) => (
          <path key={a} className="glow" d={`M${a}-20l46-96h30l-46 96z`} fill={c.stripe} />
        ))}
      </g>
    </g>
  )
}

const HOUSES = [
  [0, 150, 170, '#1e2029'], [150, 120, 120, '#1a1b23'], [270, 170, 210, '#22242e'], [440, 110, 140, '#1e2029'],
  [550, 100, 90, '#1a1b23'], [950, 110, 90, '#22242e'], [1060, 130, 140, '#1a1b23'], [1190, 160, 200, '#1e2029'],
  [1350, 110, 130, '#22242e'], [1460, 140, 175, '#1a1b23'],
] as const
const WINDOWS = [[40, 300], [320, 265], [365, 320], [1235, 275], [1100, 335], [1500, 300]]

type Props = { torch: boolean; view?: string; place?: string; children?: ReactNode }

export function NightRoad({ torch, view = '0 0 1600 900', place = 'xMaxYMax slice', children }: Props) {
  return (
    <svg className="night-road" viewBox={view} preserveAspectRatio={place} aria-hidden="true">
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#101118" />
          <stop offset="1" stopColor="#2a2b38" />
        </linearGradient>
        <radialGradient id="beam" cx=".5" cy="1" r="1">
          <stop stopColor="#fff3c9" stopOpacity=".55" />
          <stop offset=".6" stopColor="#fff3c9" stopOpacity=".13" />
          <stop offset="1" stopColor="#fff3c9" stopOpacity="0" />
        </radialGradient>
        <clipPath id="boards">
          <path d="M-90-112H90v34H-90zM-90-62H90v34H-90z" />
        </clipPath>
      </defs>
      <rect x="-800" y="-900" width="3200" height="1350" fill="#101118" />
      <rect x="-800" width="3200" height="450" fill="url(#sky)" />
      {HOUSES.map(([x, w, h, fill]) => (
        <rect key={x} x={x} y={440 - h} width={w} height={h} fill={fill} />
      ))}
      {WINDOWS.map(([x, y]) => (
        <rect key={x} x={x} y={y} width="20" height="28" fill="#c9a35c" />
      ))}
      <rect x="-800" y="438" width="3200" height="462" fill="#1c1d24" />
      <path d="M1130 438h120l430 462H760z" fill="#22232b" />
      <path d="M1186 452h7l3 28h-13zM1181 505h18l7 50h-33zM1168 760h46l22 140h-92z" fill="#33343d" />
      <path className="hazard" d="M1050 690c8-52 80-68 160-64s168 6 176 58-78 84-178 82-168-18-158-76z" fill="#24211f" />
      <path d="M1072 690c10-40 72-54 140-50s148 8 154 48-70 64-156 64-148-16-138-62z" fill="#08080b" />
      <path className="beam" d="M1220 960 880 470Q1220 380 1580 470z" fill="url(#beam)" opacity={torch ? 1 : 0} />
      <Barricade x={1115} y={628} scale={0.88} torch={torch} />
      <Barricade x={1325} y={628} scale={0.88} torch={torch} />
      {children}
    </svg>
  )
}
