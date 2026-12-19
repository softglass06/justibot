// Inline vector symbols keep the workstation usable offline.
const paths = {
 inbox:'M4 4h16l2 11v4a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1v-4L4 4ZM2 14h6l2 3h4l2-3h6M9 9h6',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18M8 14h1m3 0h1m3 0h1m-9 3h1m3 0h1',
 folder:'M3 6q0-2 2-2h5l3 3h6q2 0 2 2v9q0 2-2 2H5q-2 0-2-2ZM3 10h18',
 file:'M6 3h8l5 5v13H5V3h1Zm7 0v6h6M9 13h6m-6 4h4',
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
 down:'m6 9 6 6 6-6',right:'m9 6 6 6-6 6',back:'M19 12H5m6-6-6 6 6 6',
 plus:'M5 12h14m-7-7v14',close:'m6 6 12 12M6 18 18 6',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
 check:'m4 12 5 5L20 6',edit:'m14 5 5 5M4 16 17 3q1-1 2 0l2 2q1 1 0 2L8 20l-5 1 1-5Z',
 eye:'M2 12q10-15 20 0-10 15-20 0Zm13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5m0-9v.5',
 help:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM9 9a3 3 0 1 1 5 2c-1 .9-2 .7-2 2.5m0 3v.2',
 history:'M3 12a9 9 0 1 0 2-6L3 9m0-5v5h5m4-2v5l3 2',
 time:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2',
 alert:'M10 5q2-4 4 0l8 14q.5 2-2 2H4q-2.5 0-2-2L10 5ZM12 10v4m0 3v.2',
 shield:'m12 2 8 3v6q0 7-8 11-8-4-8-11V5Zm-4 9 3 3 5-5',
 monitor:'M5 4h14q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 21h6m-3-3v3',
 book:'M12 6Q6 3 2 5v14q4-2 10 1 6-3 10-1V5q-4-2-10 1Zm0 0v14',
 print:'M6 8V3h12v5M6 16H3V8h18v8h-3M6 13h12v8H6zM17 10.5h1',
 chart:'M3 20h18M4 5h10v4H4zm5 8h11v4H9z',
 arrow:'M4 12h16m-6-6 6 6-6 6',open:'M14 4h6v6m0-6-9 9M10 5H5v14h14v-5',
 scales:'M12 3v17m-5 1h10M3 7l9-3 9 3M5 7l-4 8h8L5 7Zm14 0-4 8h8l-4-8Z',
 refresh:'M20 9a8 8 0 1 0 0 6m0-11v5h-5',
};
function icon(name, size=17) {
 return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
}
