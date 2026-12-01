/**
 * Helper pembagian komposisi kesulitan paket (termasuk aturan sisa 4/7/8)
 * diselaraskan dengan backend/core/difficulty.py.
 */
export function computeClientComposition(
  totalSoal: number,
  baseComposition: Record<string, number>,
  allowedLevels?: string[]
): Record<string, number> {
  const levels =
    allowedLevels && allowedLevels.length > 0
      ? [...allowedLevels]
      : Object.keys(baseComposition);

  for (const key of Object.keys(baseComposition)) {
    if (!levels.includes(key)) {
      levels.push(key);
    }
  }

  const orderedLevels = levels.filter((lvl) => lvl in baseComposition);
  const result: Record<string, number> = {};
  for (const lvl of orderedLevels) {
    result[lvl] = 0;
  }

  if (totalSoal <= 0 || orderedLevels.length === 0) {
    return result;
  }

  const groupSize = orderedLevels.reduce(
    (sum, lvl) => sum + Math.max(0, Number(baseComposition[lvl] || 0)),
    0
  );

  if (groupSize <= 0) {
    result[orderedLevels[0]] = totalSoal;
    return result;
  }

  const fullGroups = Math.floor(totalSoal / groupSize);
  let remainder = totalSoal % groupSize;

  for (const lvl of orderedLevels) {
    result[lvl] += fullGroups * Math.max(0, Number(baseComposition[lvl] || 0));
  }

  for (const lvl of orderedLevels) {
    if (remainder <= 0) break;
    const cap = Math.max(0, Number(baseComposition[lvl] || 0));
    const take = Math.min(remainder, cap);
    result[lvl] += take;
    remainder -= take;
  }

  return result;
}

export function formatRuleDisplay(rule: string): string {
  const trimmed = (rule || "").trim().toUpperCase();
  if (/^[A-Z]+\s*=\s*[A-Z]+$/.test(trimmed)) {
    const [left, right] = trimmed.split("=").map((s) => s.trim());
    return `${left} = ${right}`;
  }
  return trimmed;
}

export function evaluateCellPreview(cell: {
  tipe: "ikon" | "huruf";
  kata?: string;
  coret?: string | null;
  ganti?: string | null;
  teks?: string;
}): string | null {
  if (cell.tipe === "huruf") {
    const teks = (cell.teks || "").toUpperCase().replace(/[^A-Z]/g, "");
    if (teks.length < 1 || teks.length > 3) return null;
    return teks;
  }

  const kata = (cell.kata || "").toUpperCase().replace(/[^A-Z]/g, "");
  if (!kata) return null;
  const coret = (cell.coret || "").toUpperCase().replace(/[^A-Z]/g, "");
  if (!coret) return kata;
  if (coret.length > 3 || !kata.includes(coret)) return null;
  const ganti = (cell.ganti || "").toUpperCase().replace(/[^A-Z]/g, "");
  if (ganti) {
    if (ganti.length > 3) return null;
    return kata.replace(coret, ganti);
  }
  const res = kata.replace(coret, ""); // hanya kemunculan pertama
  return res.length > 0 ? res : null;
}

export function twemojiSvgUrl(
  kodeHex?: string | null,
  cacheBust?: number | string
): string | null {
  if (!kodeHex) return null;
  const clean = kodeHex.trim().toLowerCase();
  if (!clean) return null;
  const base = `/api/backend/icons/${encodeURIComponent(clean)}/image`;
  return cacheBust ? `${base}?v=${encodeURIComponent(String(cacheBust))}` : base;
}
