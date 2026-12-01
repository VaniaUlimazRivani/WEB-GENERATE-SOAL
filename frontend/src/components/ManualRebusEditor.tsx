"use client";

import React, { useMemo, useState } from "react";
import { Plus, Save, Search, Trash2, X } from "lucide-react";
import { evaluateCellPreview, twemojiSvgUrl } from "@/lib/composition";
import type { IconItem, RebusItem } from "@/lib/types";

interface ManualRebusEditorProps {
  jawabanUtama: string;
  initialRebus: RebusItem[];
  icons: IconItem[];
  saving: boolean;
  onSave: (rebus: RebusItem[], autoBuildTexts: boolean) => Promise<void>;
  onCancel: () => void;
}

interface SlotState {
  tipe: "ikon" | "huruf";
  ikon_id: number | null;
  kode_hex: string;
  kata: string;
  coret: string;
  ganti: string;
  gaya_balon: "coret" | "posisi" | "ganti";
  teks: string;
}

const POSITION_LABELS_3 = ["Kiri Atas", "Kanan Atas", "Tengah Bawah"];
const POSITION_LABELS_4 = ["Kiri Atas", "Kanan Atas", "Kiri Bawah", "Kanan Bawah"];

export function ManualRebusEditor({
  jawabanUtama,
  initialRebus,
  icons,
  saving,
  onSave,
  onCancel,
}: ManualRebusEditorProps) {
  const [slots, setSlots] = useState<SlotState[]>(() => {
    if (initialRebus && initialRebus.length >= 3) {
      return initialRebus.slice(0, 4).map((r) => ({
        tipe: r.tipe === "huruf" ? "huruf" : "ikon",
        ikon_id: r.ikon_id ?? null,
        kode_hex: r.kode_hex || "",
        kata: r.kata || "",
        coret: r.coret || "",
        ganti: r.ganti || "",
        gaya_balon:
          r.ganti || r.gaya_balon === "ganti"
            ? "ganti"
            : r.gaya_balon === "posisi"
              ? "posisi"
              : "coret",
        teks: r.teks || "",
      }));
    }
    return [
      { tipe: "ikon", ikon_id: null, kode_hex: "", kata: "", coret: "", ganti: "", gaya_balon: "coret", teks: "" },
      { tipe: "ikon", ikon_id: null, kode_hex: "", kata: "", coret: "", ganti: "", gaya_balon: "coret", teks: "" },
      { tipe: "huruf", ikon_id: null, kode_hex: "", kata: "", coret: "", ganti: "", gaya_balon: "coret", teks: "" },
    ];
  });
  const [searchTerms, setSearchTerms] = useState<string[]>(() =>
    Array(Math.max(3, initialRebus.length)).fill("")
  );
  const [autoBuildTexts, setAutoBuildTexts] = useState(true);
  const [localError, setLocalError] = useState<string | null>(null);

  const iconsById = useMemo(() => {
    const map: Record<number, IconItem> = {};
    for (const ic of icons) map[ic.id] = ic;
    return map;
  }, [icons]);

  const iconsByHex = useMemo(() => {
    const map: Record<string, IconItem> = {};
    for (const ic of icons) map[ic.kode_hex.toLowerCase()] = ic;
    return map;
  }, [icons]);

  function updateSlot(index: number, patch: Partial<SlotState>) {
    setSlots((prev) =>
      prev.map((slot, i) => (i === index ? { ...slot, ...patch } : slot))
    );
  }

  function handleSelectIcon(index: number, iconIdRaw: string) {
    const iconId = iconIdRaw ? Number(iconIdRaw) : null;
    const icon = iconId ? iconsById[iconId] : undefined;
    updateSlot(index, {
      ikon_id: iconId,
      kode_hex: icon ? icon.kode_hex : "",
      kata: icon ? (icon.kata_utama || icon.nama_id).toUpperCase() : "",
    });
  }

  function handleAddSlot() {
    if (slots.length >= 4) return;
    setSlots((prev) => [
      ...prev,
      { tipe: "huruf", ikon_id: null, kode_hex: "", kata: "", coret: "", ganti: "", gaya_balon: "coret", teks: "" },
    ]);
    setSearchTerms((prev) => [...prev, ""]);
  }

  function handleRemoveSlot(index: number) {
    if (slots.length <= 3) return;
    setSlots((prev) => prev.filter((_, i) => i !== index));
    setSearchTerms((prev) => prev.filter((_, i) => i !== index));
  }

  const previewParts = slots.map((slot) =>
    evaluateCellPreview({
      tipe: slot.tipe,
      kata: slot.kata,
      coret: slot.coret || null,
      ganti: slot.ganti || null,
      teks: slot.teks,
    })
  );
  const combinedPreview = previewParts.every((p) => p !== null)
    ? previewParts.join("")
    : null;
  const targetCompact = jawabanUtama.toUpperCase().replace(/[\s\-]+/g, "");
  const previewMatches =
    combinedPreview !== null && combinedPreview === targetCompact;

  const posLabels = slots.length === 3 ? POSITION_LABELS_3 : POSITION_LABELS_4;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLocalError(null);

    if (slots.length < 3 || slots.length > 4) {
      setLocalError("Jumlah sel rebus harus 3 atau 4.");
      return;
    }

    const payload: RebusItem[] = [];
    for (let i = 0; i < slots.length; i++) {
      const slot = slots[i];
      if (slot.tipe === "huruf") {
        const teks = slot.teks.trim().toUpperCase().replace(/[^A-Z]/g, "");
        if (teks.length < 1 || teks.length > 3) {
          setLocalError(`Sel ke-${i + 1} (Huruf) harus berisi 1 sampai 3 huruf A-Z.`);
          return;
        }
        payload.push({ tipe: "huruf", teks });
      } else {
        const icon =
          (slot.ikon_id ? iconsById[slot.ikon_id] : undefined) ||
          (slot.kode_hex ? iconsByHex[slot.kode_hex.toLowerCase()] : undefined);
        const kode_hex = slot.kode_hex || icon?.kode_hex || "";
        const kata = (slot.kata || icon?.kata_utama || icon?.nama_id || "")
          .trim()
          .toUpperCase();
        if (!kode_hex || !kata) {
          setLocalError(`Sel ke-${i + 1} (Ikon) harus memilih ikon dari katalog.`);
          return;
        }
        const coret = slot.coret.trim().toUpperCase().replace(/[^A-Z]/g, "");
        if (coret && coret.length > 3) {
          setLocalError(`Coretan pada sel ke-${i + 1} maksimal 3 huruf.`);
          return;
        }
        const ganti = slot.ganti.trim().toUpperCase().replace(/[^A-Z]/g, "");
        if (ganti && ganti.length > 3) {
          setLocalError(`Huruf pengganti pada sel ke-${i + 1} maksimal 3 huruf.`);
          return;
        }
        payload.push({
          tipe: "ikon",
          kode_hex,
          kata,
          coret: coret || null,
          ...(ganti
            ? { ganti, gaya_balon: "ganti" }
            : coret && slot.gaya_balon === "posisi"
              ? { gaya_balon: "posisi" }
              : {}),
          ikon_id: icon?.id ?? slot.ikon_id,
        });
      }
    }

    try {
      await onSave(payload, autoBuildTexts);
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Gagal menyimpan susunan rebus."
      );
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border-2 border-brand-navy/30 bg-brand-navy-light/50 p-4 space-y-4"
      aria-label="Penyusun rebus manual 2x2"
    >
      <div className="flex items-center justify-between gap-2">
        <div>
          <h4 className="text-sm font-bold text-brand-navy">
            Penyusun Rebus Manual (3–4 Sel, Kotak 2×2)
          </h4>
          <p className="text-xs text-slate-600">
            Target gabungan huruf:{" "}
            <strong className="text-brand-ink">{targetCompact}</strong>
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-200"
          aria-label="Tutup penyusun rebus manual"
        >
          <X className="h-4 w-4" aria-hidden="true" />
          <span>Tutup</span>
        </button>
      </div>

      {localError && (
        <div
          role="alert"
          className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-900 font-medium"
        >
          {localError}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {slots.map((slot, idx) => {
          const term = (searchTerms[idx] || "").trim().toLowerCase();
          const filteredIcons = term
            ? icons.filter((ic) => {
                const hay = [
                  ic.kata_utama,
                  ic.nama_id,
                  ic.nama_en,
                  ic.kode_hex,
                  ...ic.sinonim,
                ]
                  .join(" ")
                  .toLowerCase();
                return hay.includes(term);
              })
            : icons;
          const selectedIcon =
            (slot.ikon_id ? iconsById[slot.ikon_id] : undefined) ||
            (slot.kode_hex ? iconsByHex[slot.kode_hex.toLowerCase()] : undefined);
          const stepResult = previewParts[idx];

          return (
            <div
              key={idx}
              className="rounded-lg border border-slate-200 bg-white p-3 space-y-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-brand-navy">
                  Sel #{idx + 1} — {posLabels[idx]}
                </span>
                <div className="flex items-center gap-2">
                  <select
                    aria-label={`Tipe sel ke-${idx + 1}`}
                    value={slot.tipe}
                    onChange={(e) =>
                      updateSlot(idx, {
                        tipe: e.target.value as "ikon" | "huruf",
                      })
                    }
                    className="rounded border border-slate-300 px-2 py-0.5 text-xs font-semibold bg-slate-50"
                  >
                    <option value="ikon">Sel Ikon</option>
                    <option value="huruf">Sel Huruf (1–3)</option>
                  </select>
                  {slots.length > 3 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveSlot(idx)}
                      className="inline-flex items-center text-xs text-rose-700 hover:underline"
                      aria-label={`Hapus sel ke-${idx + 1}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>

              {slot.tipe === "huruf" ? (
                <div>
                  <label
                    htmlFor={`cell-teks-${idx}`}
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Huruf Tambahan (1–3 huruf besar)
                  </label>
                  <input
                    id={`cell-teks-${idx}`}
                    type="text"
                    maxLength={3}
                    value={slot.teks}
                    onChange={(e) =>
                      updateSlot(idx, { teks: e.target.value.toUpperCase() })
                    }
                    placeholder="Contoh: OJA atau K"
                    className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm uppercase font-bold"
                  />
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="relative">
                    <Search
                      className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5"
                      aria-hidden="true"
                    />
                    <input
                      type="text"
                      value={searchTerms[idx] || ""}
                      onChange={(e) =>
                        setSearchTerms((prev) =>
                          prev.map((v, i) => (i === idx ? e.target.value : v))
                        )
                      }
                      placeholder="Cari ikon..."
                      aria-label={`Cari ikon sel ke-${idx + 1}`}
                      className="w-full rounded-md border border-slate-300 pl-8 pr-2 py-1.5 text-xs"
                    />
                  </div>
                  <select
                    aria-label={`Pilih ikon ke-${idx + 1}`}
                    value={selectedIcon?.id ?? ""}
                    onChange={(e) => handleSelectIcon(idx, e.target.value)}
                    className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs bg-white"
                  >
                    <option value="">
                      -- Pilih ikon ({filteredIcons.length}) --
                    </option>
                    {[...filteredIcons]
                      .sort((a, b) => {
                        const aAi =
                          a.kode_hex.startsWith("ai_") ||
                          (a.tag || []).includes("kartun_ai")
                            ? 0
                            : 1;
                        const bAi =
                          b.kode_hex.startsWith("ai_") ||
                          (b.tag || []).includes("kartun_ai")
                            ? 0
                            : 1;
                        if (aAi !== bAi) return aAi - bAi;
                        return a.id - b.id;
                      })
                      .map((ic) => {
                        const isAi =
                          ic.kode_hex.startsWith("ai_") ||
                          (ic.tag || []).includes("kartun_ai");
                        return (
                          <option key={ic.id} value={ic.id}>
                            {(ic.kata_utama || ic.nama_id).toUpperCase()} ({ic.kode_hex})
                            {isAi ? " [KARTUN AI]" : ""}
                            {ic.ambigu ? " [AMBIGU - khusus Sulit]" : ""}
                          </option>
                        );
                      })}
                  </select>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label
                        htmlFor={`cell-coret-${idx}`}
                        className="block text-xs font-medium text-slate-700 mb-1"
                      >
                        Huruf Dicoret (1–3)
                      </label>
                      <input
                        id={`cell-coret-${idx}`}
                        type="text"
                        maxLength={3}
                        value={slot.coret}
                        onChange={(e) =>
                          updateSlot(idx, { coret: e.target.value.toUpperCase() })
                        }
                        placeholder="Kosongkan jika polos (mis. B / KU)"
                        className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs uppercase font-semibold"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor={`cell-ganti-${idx}`}
                        className="block text-xs font-medium text-slate-700 mb-1"
                      >
                        Ganti Jadi (opsional)
                      </label>
                      <input
                        id={`cell-ganti-${idx}`}
                        type="text"
                        maxLength={3}
                        value={slot.ganti}
                        onChange={(e) => {
                          const val = e.target.value.toUpperCase();
                          updateSlot(idx, {
                            ganti: val,
                            gaya_balon: val.trim() ? "ganti" : slot.gaya_balon,
                          });
                        }}
                        placeholder="Misal: H (❌B=H)"
                        className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs uppercase font-semibold"
                      />
                    </div>
                  </div>
                  {slot.coret && !slot.ganti && (
                    <div>
                      <label
                        htmlFor={`cell-balon-${idx}`}
                        className="block text-xs font-medium text-slate-700 mb-1"
                      >
                        Gaya Balon Coretan
                      </label>
                      <select
                        id={`cell-balon-${idx}`}
                        value={slot.gaya_balon}
                        onChange={(e) =>
                          updateSlot(idx, {
                            gaya_balon:
                              e.target.value === "posisi" ? "posisi" : "coret",
                          })
                        }
                        className="w-full rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        <option value="posisi">Pola posisi garis bawah (_ _ ❌)</option>
                        <option value="coret">Coretan diagonal biasa</option>
                      </select>
                    </div>
                  )}
                </div>
              )}

              <div className="flex items-center justify-between text-xs pt-1 border-t border-slate-100">
                {slot.tipe === "ikon" && selectedIcon ? (
                  <span className="inline-flex items-center gap-1.5 text-slate-600">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={twemojiSvgUrl(selectedIcon.kode_hex) || ""}
                      alt={selectedIcon.kata_utama}
                      className="h-4 w-4"
                    />
                    <span>{selectedIcon.kata_utama.toUpperCase()}</span>
                  </span>
                ) : (
                  <span className="text-slate-500">
                    {slot.tipe === "huruf" ? "Sel Huruf" : "Belum dipilih"}
                  </span>
                )}
                <span
                  className={`font-semibold ${
                    stepResult ? "text-emerald-800" : "text-slate-500"
                  }`}
                >
                  Hasil: {stepResult || "—"}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-3">
          {slots.length < 4 && (
            <button
              type="button"
              onClick={handleAddSlot}
              className="inline-flex items-center gap-1.5 rounded-lg border border-brand-navy bg-white px-3 py-1.5 text-xs font-semibold text-brand-navy hover:bg-brand-navy-light"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Tambah Sel ke-4</span>
            </button>
          )}
          <label className="inline-flex items-center gap-2 text-xs text-slate-800 cursor-pointer">
            <input
              type="checkbox"
              checked={autoBuildTexts}
              onChange={(e) => setAutoBuildTexts(e.target.checked)}
              className="rounded border-slate-300 text-brand-navy"
            />
            <span>Susun ulang deskripsi visual netral &amp; penjelasan otomatis</span>
          </label>
        </div>

        <div className="text-xs font-semibold">
          Gabungan:{" "}
          <span
            className={
              previewMatches
                ? "text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded"
                : "text-amber-900 bg-amber-100 px-2 py-0.5 rounded"
            }
          >
            {combinedPreview || "Belum lengkap"}
          </span>
        </div>
      </div>

      <div className="flex items-center justify-end gap-2 pt-2 border-t border-brand-navy/15">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          Batal
        </button>
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand-navy px-4 py-2 text-xs font-semibold text-white hover:bg-brand-navy-dark disabled:opacity-60"
        >
          <Save className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{saving ? "Menyimpan & merender..." : "Simpan Susunan & Validasi"}</span>
        </button>
      </div>
    </form>
  );
}
