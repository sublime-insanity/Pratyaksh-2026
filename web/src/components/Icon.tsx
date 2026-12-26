const PATHS = {
  home: 'M4 11.5 12 5l8 6.5M6.5 10v9h11v-9',
  camera: 'M4 8h4l1.5-2.5h5L16 8h4v11H4zM12 16.5a3.25 3.25 0 1 0 0-6.5 3.25 3.25 0 0 0 0 6.5z',
  torch: 'M7 3.5h10v4l-2.5 3.5v9.5h-5V11L7 7.5zM7 7.5h10M12 13.5v2.5',
  list: 'M4 6.5h2M9.5 6.5H20M4 12h2M9.5 12H20M4 17.5h2M9.5 17.5H20',
  pin: 'M12 20.5s6.5-5.7 6.5-10.6a6.5 6.5 0 0 0-13 0c0 4.9 6.5 10.6 6.5 10.6zM12 12.2a2.3 2.3 0 1 0 0-4.6 2.3 2.3 0 0 0 0 4.6z',
  person: 'M12 11.5a3.75 3.75 0 1 0 0-7.5 3.75 3.75 0 0 0 0 7.5zM4.5 20c.4-3.6 3.6-5.5 7.5-5.5s7.1 1.9 7.5 5.5',
  cone: 'M10.2 4h3.6L18 19H6zM8.7 9.5h6.6M7.3 14.5h9.4M3.5 19.5h17',
  plus: 'M12 5v14M5 12h14',
  arrow: 'M5 12h14M13 6l6 6-6 6',
}

export type IconName = keyof typeof PATHS

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}
