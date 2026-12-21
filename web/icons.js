const paths = {
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  list: "M10 5h11M10 12h11M10 19h11M3 4l2 2 3-3M3 11l2 2 3-3M3 18l2 2 3-3",
  person: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2q0-4 8-4t8 4v2",
  plane:
    "M12 3q2-3 2 2v4l8 5v2l-8-2v5l2 2v1l-4-1-4 1v-1l2-2v-5l-8 2v-2l8-5V5q0-5 2-2Z",
  shield: "M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 12l3 3 5-6",
  box: "M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
  network: "M9 2h6v6H9zM2 16h6v6H2zM16 16h6v6h-6zM12 8v4M5 16v-4h14v4",
  bars: "M3 3v18h18M8 16v-4M13 16V5M18 16V9",
  spark: "M10 3q1 9 9 10-8 1-9 9-1-8-9-9 8-1 9-10ZM19 2v6M16 5h6",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2q-2 1-2 3M12 17h.01",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6M12 7h.01",
  arrow: "M4 12h16M14 6l6 6-6 6",
  external: "M9 5H5v14h14v-4M13 4h7v7M20 4l-10 10",
  right: "M9 6l6 6-6 6",
  down: "M6 9l6 6 6-6",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2",
  calendar: "M4 5h16v16H4zM8 3v5M16 3v5M4 11h16",
  alert: "M10.5 4q1.5-3 3 0l8.5 15q1 2-2 2H4q-3 0-2-2zM12 10v4M12 17h.01",
  check: "M4 12l5 5L20 6",
  close: "M6 6l12 12M6 18L18 6",
  menu: "M3 6h18M3 12h18M3 18h18",
  trend: "M2 18l7-7 4 4 9-10M15 5h7v7",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3",
  filter: "M3 6h18M3 12h18M3 18h18M8 4v4M16 10v4M10 16v4",
  send: "M3 3l19 9-19 9 3-9zM6 12h16",
  plus: "M12 4v16M4 12h16",
  flag: "M5 22V4q4-3 8 0t8 0v10q-4 3-8 0t-8 0",
  database:
    "M4 6a8 3 0 1 1 16 0 8 3 0 1 1-16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0",
  headset: "M3 13v-2a9 9 0 0 1 18 0v6q0 4-6 4M3 12h4v6H3zM17 12h4v6h-4z",
  download: "M12 3v12M7 10l5 5 5-5M3 16v5h18v-5",
};
function ico(name, size = 18) {
  return (
    '<svg aria-hidden="true" width="' +
    size +
    '" height="' +
    size +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    paths[name] +
    '"/></svg>'
  );
}
