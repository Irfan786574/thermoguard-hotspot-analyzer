function interpolateStops(stops) {
  const lut = new Uint8Array(256 * 3);
  for (let i = 0; i < 256; i++) {
    let seg = 0;
    while (seg < stops.length - 2 && i > stops[seg + 1][0]) seg++;
    const [x0, c0] = stops[seg];
    const [x1, c1] = stops[seg + 1];
    const t = x1 === x0 ? 0 : (i - x0) / (x1 - x0);
    lut[i * 3] = Math.round(c0[0] + t * (c1[0] - c0[0]));
    lut[i * 3 + 1] = Math.round(c0[1] + t * (c1[1] - c0[1]));
    lut[i * 3 + 2] = Math.round(c0[2] + t * (c1[2] - c0[2]));
  }
  return lut;
}

const LUTS = {
  inferno: interpolateStops([
    [0, [0, 0, 4]],
    [36, [40, 11, 84]],
    [72, [101, 21, 110]],
    [108, [159, 42, 99]],
    [144, [212, 72, 66]],
    [180, [245, 125, 21]],
    [216, [250, 194, 40]],
    [255, [252, 255, 164]],
  ]),
  iron: interpolateStops([
    [0, [0, 0, 0]],
    [42, [30, 0, 120]],
    [95, [150, 0, 160]],
    [150, [230, 60, 40]],
    [205, [255, 170, 0]],
    [235, [255, 240, 120]],
    [255, [255, 255, 255]],
  ]),
  jet: interpolateStops([
    [0, [0, 0, 131]],
    [32, [0, 0, 255]],
    [96, [0, 255, 255]],
    [160, [255, 255, 0]],
    [224, [255, 0, 0]],
    [255, [128, 0, 0]],
  ]),
  gray: interpolateStops([
    [0, [0, 0, 0]],
    [255, [255, 255, 255]],
  ]),
};

export const COLORMAP_OPTIONS = [
  { id: "inferno", label: "Inferno" },
  { id: "iron", label: "FLIR Iron" },
  { id: "jet", label: "Jet" },
  { id: "gray", label: "White-Hot" },
];

export function renderTempsToCanvas(canvas, temps, colormap = "inferno") {
  if (!canvas || !temps?.grid?.length) return;
  const { width, height, grid } = temps;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  const imgData = ctx.createImageData(width, height);
  const data = imgData.data;

  // Match detect.py percentile(valid, 1) -> max scaling
  const valid = [];
  let hi = -Infinity;
  for (let r = 0; r < height; r++) {
    const row = grid[r];
    for (let c = 0; c < width; c++) {
      const v = row[c];
      if (v > hi) hi = v;
      if (v > -10) valid.push(v);
    }
  }
  let lo = hi;
  if (valid.length > 0) {
    valid.sort((a, b) => a - b);
    const idx = Math.floor((valid.length - 1) * 0.01);
    lo = valid[idx];
  } else {
    lo = Math.min(...grid.flat());
  }
  const span = Math.max(hi - lo, 1e-6);
  const lut = LUTS[colormap] || LUTS.inferno;

  let p = 0;
  for (let r = 0; r < height; r++) {
    const row = grid[r];
    for (let c = 0; c < width; c++) {
      const norm = Math.max(0, Math.min(1, (row[c] - lo) / span));
      const idx = Math.round(norm * 255) * 3;
      data[p++] = lut[idx];
      data[p++] = lut[idx + 1];
      data[p++] = lut[idx + 2];
      data[p++] = 255;
    }
  }
  ctx.putImageData(imgData, 0, 0);
}
