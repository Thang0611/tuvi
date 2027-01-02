const paths = {
  lock: "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3",
  user: "M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2",
  eye: "M2 12Q12 -3 22 12Q12 27 2 12Z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
  hide: "M3 3l18 18 M9 5.7Q16 3 22 12l-3 4 M6 7q-2 1-4 5 6 9 14 6 M9 10a3 3 0 0 0 4 5",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  logout: "M10 4H4v16h6 M9 12h12m-5-5 5 5-5 5",
  refresh: "M20 4v6h-6 M4 20v-6h6 M4 10a8 8 0 0 1 16 0 M20 14a8 8 0 0 1-16 0",
  shield: "M12 2 4 5v6q0 7 8 11 8-4 8-11V5z M8 12l3 3 5-6",
  close: "M5 5l14 14M19 5 5 19",
  alert: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 7v6m0 4v.1",
  api: "M8 6l-6 6 6 6 M16 6l6 6-6 6 M14 4l-4 16",
  database: "M4 6a8 3 0 1 1 16 0 8 3 0 1 1-16 0v12a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0",
  redis: "M12 3 2 8l10 5 10-5z M2 12l10 5 10-5 M2 16l10 5 10-5",
  worker: "M2 12h5l3-9 4 18 3-9h5",
  check: "M5 12l5 5L20 6",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 6v6l4 2",
  menu: "M4 7h16M4 12h16M4 17h16",
  board: "M3 3h18v18H3z M9 3v6H3m12-6v6h6M3 15h6v6m12-6h-6v6 M9 9h6v6H9z",
  calendar: "M4 5h16v16H4z M4 10h16 M8 3v4m8-4v4 M8 14h2m4 0h2m-8 3h2",
  check_day: "M4 5h16v16H4z M4 10h16 M8 3v4m8-4v4 M8 15l3 3 5-5",
  pillars: "M4 3h3v18H4z M9 3h3v18H9z M14 3h2v18h-2z M18 3h2v18h-2z",
  coin: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M9.5 9.5h5v5h-5z",
  hexagram: "M4 4h16M4 8h6m4 0h6M4 12h16M4 16h6m4 0h6M4 20h16",
  star: "M12 2q.8 9.2 10 10-9.2.8-10 10-.8-9.2-10-10 9.2-.8 10-10",
  book: "M12 6q-3-3-9-2v14q6-1 9 2 3-3 9-2V4q-6-1-9 2v14",
  chat: "M4 4h16v12H11l-5 4v-4H4z M8 9h8m-8 3h5",
  page: "M6 2h8l5 5v15H6z M14 2v5h5 M9 12h7m-7 4h7",
  sun: "M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2",
  search: "M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0 M15.2 15.2 21 21",
  gift: "M3 8h18v4H3z M5 12v9h14v-9 M12 8v13 M12 8q-6-1-4-4 3-2 4 4 1-6 4-4 2 3-4 4",
};
export type IconName = keyof typeof paths;
export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={paths[name]} />
  </svg>;
}

export function Brand() {
  return <div className="brand">
    <svg viewBox="-22 -22 44 44" width="42" height="42" aria-hidden="true">
      <circle r="16" fill="none" stroke="currentColor" />
      <path fill="currentColor" d="M0-22Q2-2 22 0Q2 2 0 22Q-2 2-22 0Q-2-2 0-22" />
      <path fill="none" stroke="currentColor" d="M-12-12 12 12M12-12-12 12"/>
    </svg>Tử Vi AI
  </div>;
}

// Original decorative night sky. No chart or personal data.
export function Sky() {
  return <svg className="sky" aria-hidden="true" viewBox="0 0 460 610" preserveAspectRatio="xMidYMid slice">
    <defs>
      <radialGradient id="night" cx=".48" cy=".6" r=".7">
        <stop stopColor="#20706c"/><stop offset=".7" stopColor="#103e44"/><stop offset="1" stopColor="#0a3037"/>
      </radialGradient>
      <linearGradient id="moon" x2=".75" y2="1">
        <stop stopColor="#fff3c5"/><stop offset="1" stopColor="#daac68"/>
      </linearGradient>
      <path id="spark" d="M0-10Q1-1 8 0Q1 1 0 10Q-1 1-8 0Q-1-1 0-10" />
      <pattern id="dots" width="91" height="81" patternUnits="userSpaceOnUse">
        <circle cx="15" cy="34" r=".9"/><circle cx="76" cy="13" r=".6"/><circle cx="50" cy="60" r="1.1"/>
        <circle cx="27" cy="6" r=".5"/><circle cx="10" cy="65" r=".65"/>
      </pattern>
      <pattern id="hatch" width="5" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)">
        <path d="M0 0V6" stroke="#e5ce92" strokeWidth=".7"/>
      </pattern>
    </defs>
    <rect width="460" height="610" fill="url(#night)"/>
    <rect width="460" height="610" fill="url(#dots)" opacity=".6"/>
    <g transform="translate(230 288)" stroke="currentColor" fill="none">
      {[86,113,137,164,169,211].map(r=><circle r={r} key={r} opacity={r===164 ? .65:.32} strokeWidth=".8"/>)}
      <circle r="157" strokeDasharray="1 7.22" strokeWidth="6" opacity=".68"/>
      <circle r="104" strokeDasharray="1 4.44" opacity=".75"/>
      {Array.from({length:12},(_,i)=><g key={i} transform={`rotate(${i*30})`}>
        <path d="M0-113V-163M-3-146 0-153 3-146 0-139Z" strokeWidth=".8" opacity=".68"/>
        <circle cy="-113" r="2" fill="currentColor"/>
      </g>)}
      <ellipse rx="263" ry="76" transform="rotate(-33)" strokeWidth=".8" opacity=".65"/>
      <path d="M-245 0H245M0-198V198" strokeWidth=".5" opacity=".55"/>
    </g>
    <path fill="url(#moon)" d="M252 220a72 72 0 1 0 44 99 65 65 0 0 1-44-99"/>
    <path fill="url(#hatch)" opacity=".65" d="M252 220a72 72 0 1 0 44 99 65 65 0 0 1-44-99"/>
    <use href="#spark" transform="translate(255 268) scale(2.2)"/>
    <use href="#spark" x="282" y="247"/>
    <use href="#spark" x="234" y="302"/>
    <use href="#spark" x="230" y="119"/>
    <use href="#spark" x="61" y="288"/>
    <use href="#spark" x="399" y="288"/>
    <path d="M-4 121l47 32 44-57 22 8M329 134l26-45 31 13 25-33 49 14M12 390l50-16 29 26 14 45" stroke="currentColor" fill="none" opacity=".5"/>
    {[[43,153],[87,96],[109,104],[329,134],[355,89],[386,102],[411,69],[62,374],[91,400],[105,445]].map(([x,y])=><circle key={x} cx={x} cy={y} r="2.6"/>)}
    <path fill="#53867b" d="M0 436l40-15 52 24 25-11 38 20 45-11 29 8 63-33 45 20 38-27 42 22 43-24v202H0Z"/>
    <path fill="#26615e" d="M0 415l61 41 58-3 62 30 49-9 49-17 44 15 62-26 75-12v177H0Z"/>
    <path fill="#12454a" d="M0 454l60 14 21 20 62 10 76 26 99-62 45-8 34-26 63-27v210H0Z"/>
    <path fill="#092e36" d="M0 469l52 34 76 16 82 41 53 7 48-37 31-5 70-42 48-9v137H0Z"/>
    <g stroke="currentColor" opacity=".36" fill="none" strokeWidth=".7">
      {Array.from({length:18},(_,i)=><path key={i} transform={`translate(0 ${i*5})`} d="M-10 470Q45 505 110 514T242 565Q297 563 328 535T470 470"/>)}
    </g>
  </svg>;
}
