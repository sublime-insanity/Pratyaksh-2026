import type { ReactNode } from 'react'
import type { Role } from '../lib/session'
import { NightRoad } from './NightRoad'

/** The same pit, as each party meets it. */
export function RoleScene({ role }: { role?: Role }) {
  return (
    <NightRoad torch={role === 'rider' || role === 'contractor'} view="800 200 840 700" place="xMidYMax slice">
      {role && <g key={role} className="foreground">{FOREGROUNDS[role]}</g>}
    </NightRoad>
  )
}

function Mirror({ x, turn }: { x: number; turn: number }) {
  return (
    <g transform={`translate(${x} 756) rotate(${turn})`}>
      <rect x="-62" y="-38" width="124" height="76" rx="30" fill="#0b0c10" />
      <rect x="-52" y="-29" width="104" height="58" rx="22" fill="#3b3d4b" />
      <path d="M-52 4 20-29h20L-30 29h-10q-12-6-12-25z" fill="#585b6d" />
    </g>
  )
}

const FOREGROUNDS: Record<Role, ReactNode> = {
  // Over the handlebars
  rider: (
    <>
      <path d="M1080 862 976 772M1360 862 1464 772" stroke="#0b0c10" strokeWidth="11" strokeLinecap="round" />
      <Mirror x={962} turn={-9} />
      <Mirror x={1478} turn={9} />
      <path d="M900 892c90 0 150-34 220-34h200c70 0 130 34 220 34" fill="none" stroke="#0b0c10" strokeWidth="24" strokeLinecap="round" />
      <path d="M868 892h92M1480 892h92" stroke="#2c2e39" strokeWidth="42" strokeLinecap="round" />
      <path d="M1112 900c0-66 40-104 108-104s108 38 108 104z" fill="#101117" />
      <path d="M1124 880c6-46 42-72 96-72s90 26 96 72" fill="none" stroke="#5d6072" strokeWidth="4" />
      <circle cx="1220" cy="868" r="42" fill="#fff3c9" />
      <path d="M1190 880a32 32 0 1 1 60 0" fill="none" stroke="#17181f" strokeWidth="5" strokeDasharray="4 9" />
      <path d="M1220 868l-17-19" stroke="#d9341c" strokeWidth="6" strokeLinecap="round" />
    </>
  ),
  // Through the phone that records the proof
  contractor: (
    <>
      <path d="M700 200h1040v700H700zM1000 494v286h440V494z" fill="#0c0d12" fillOpacity=".62" fillRule="evenodd" />
      <rect x="976" y="482" width="488" height="310" rx="30" fill="none" stroke="#0b0c10" strokeWidth="26" />
      <rect x="962" y="468" width="516" height="338" rx="42" fill="none" stroke="#6b6e80" strokeWidth="4" />
      <path d="M1018 524v226M1422 524v226" stroke="#fff" strokeWidth="5" />
      <circle cx="1220" cy="754" r="17" fill="#ff4b30" stroke="#fff" strokeWidth="5" />
      <path d="M836 900c12-74 46-128 100-164 26-18 58-22 70-2 11 19-4 40-24 56-32 26-46 62-48 110z" fill="#8d5b3d" />
      <path d="M1604 900c-12-74-46-128-100-164-26-18-58-22-70-2-11 19 4 40 24 56 32 26 46 62 48 110z" fill="#7a4d33" />
    </>
  ),
  // As an alert
  engineer: (
    <>
      <path d="M1194 782l26-34 26 34z" fill="#fff" />
      <rect x="1006" y="780" width="428" height="96" rx="8" fill="#fff" />
      <svg x="1026" y="802" width="52" height="52" viewBox="0 0 52 52">
        <rect width="52" height="52" rx="6" fill="#d9341c" />
        <path d="M-6 40 40-6M4 56 56 4M24 62 62 24" stroke="#fff" strokeWidth="8" />
      </svg>
      <text x="1098" y="822" fill="#1b1a1d" fontSize="33" fontWeight="700">No proof by 8:00 pm</text>
      <text x="1098" y="856" fill="#5e5b60" fontSize="27">Example alert</text>
    </>
  ),
}
