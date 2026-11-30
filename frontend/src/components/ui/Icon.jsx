/**
 * WorkSphere icon set: 24px grid, 1.75 stroke, round caps (design board "Type, space, icons and motion").
 * Usage: <Icon name="board" size={16} />
 */
export const ICON_PATHS = Object.freeze({
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
  board: "M4 4h6v16H4zM14 4h6v10h-6z",
  list: "M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01",
  review: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 9.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5",
  leave: "M4 6h16v14H4zM4 10h16M9 3v4M15 3v4",
  risk: "M12 3l9 16H3zM12 10v4M12 17v.01",
  team: "M9 11a3.5 3.5 0 1 0 0-7a3.5 3.5 0 1 0 0 7M3 20c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.8c1.8.7 3 2.6 3 5.2",
  project: "M3 7h18v13H3zM8 7V4h8v3",
  milestone: "M5 21V4M5 4h11l-2 4 2 4H5",
  report: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h6M9 17h6",
  ticket: "M3 8a2 2 0 0 0 0 4v4h18v-4a2 2 0 0 1 0-4V4H3zM14 4v12",
  shield: "M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z",
  key: "M8 15a4 4 0 1 0 0-8a4 4 0 1 0 0 8M11 11h10M18 11v3M15 11v2",
  audit: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 7v5l3.5 2",
  settings: "M4 7h10M18 7h2M4 17h4M12 17h8M16 5v4M10 15v4",
  bell: "M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 21h4",
  search: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M20 20l-4-4",
  filter: "M4 6h16M7 12h10M10 18h4",
  comment: "M4 5h16v11H9l-5 4z",
  export: "M12 3v12M7 10l5 5 5-5M4 21h16",
  reassign: "M4 8h13l-3-3M20 16H7l3 3",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  person: "M12 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5",
  people: "M9 11a3.5 3.5 0 1 0 0-7a3.5 3.5 0 1 0 0 7M3 20c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.8c1.8.7 3 2.6 3 5.2",
  building: "M4 4h16v16H4zM4 10h16M10 4v16",
  policy: "M4 4h16v16H4zM8 9h8M8 13h8M8 17h5",
  star: "M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  check: "M5 12l5 5 9-10",
  close: "M6 6l12 12M18 6L6 18",
  menu: "M4 7h16M4 12h16M4 17h16",
  chevronLeft: "M15 6l-6 6 6 6",
  chevronRight: "M9 6l6 6-6 6",
  logout: "M14 4h5v16h-5M10 8l-4 4 4 4M6 12h11",
  sun: "M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
  moon: "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z",
  lock: "M6 11h12v10H6zM8.5 11V7.5a3.5 3.5 0 0 1 7 0V11",
  plus: "M12 5v14M5 12h14",
  arrowRight: "M5 12h14M13 6l6 6-6 6",
});

export default function Icon({ name, size = 16, strokeWidth = 1.75, className = "", title }) {
  const d = ICON_PATHS[name] || ICON_PATHS.more;
  return (
    <svg
      className={`ws-icon ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={title ? undefined : true}
      role={title ? "img" : undefined}
    >
      {title ? <title>{title}</title> : null}
      <path d={d} />
    </svg>
  );
}

/** WorkSphere globe mark from the design. */
export function LogoMark({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 26 26" aria-hidden="true" className="ws-logo-mark">
      <circle cx="13" cy="13" r="11.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M1.5 13h23M13 1.5c3.6 3.2 5.4 7 5.4 11.5S16.6 21.3 13 24.5" fill="none" stroke="var(--ws-accent)" strokeWidth="1.6" />
    </svg>
  );
}
