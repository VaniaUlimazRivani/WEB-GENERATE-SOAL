"use client";

import React, { useState } from "react";
import {
  ArrowDown,
  ArrowRightLeft,
  ArrowUp,
  Check,
  Edit3,
  FolderInput,
  Info,
  RefreshCw,
  Save,
  Wrench,
  X,
  XCircle,
} from "lucide-react";
import type { DraftItem, IconItem, RebusItem } from "@/lib/types";
import { ManualRebusEditor } from "./ManualRebusEditor";
import { RebusCardPreview } from "./RebusCardPreview";
import { ValidatorBadge } from "./ValidatorBadge";

interface DraftCardProps {
  draft: DraftItem;
  allowedDifficulties: string[];
  icons: IconItem[];
  iconsById: Record<number, IconItem>;
  pastelColors?: string[];
  imageVersion?: number;
  busy?: boolean;
  canMoveUp?: boolean;
  canMoveDown?: boolean;
  availableBabs?: number[];
  onMove?: (
    draftId: number,
    payload: { direction?: "up" | "down"; target_bab?: number }
  ) => Promise<void>;
  onOpenMoveVolume?: (draft: DraftItem) => void;
  onSaveEdit: (
    draftId: number,
    payload: Partial<{
      jawaban_utama: string;
      deskripsi_visual: string;
      petunjuk: string;
      penjelasan: string;
      varian_jawaban: string[];
      kesulitan: string;
      rebus: RebusItem[];
      auto_build_texts: boolean;
    }>
  ) => Promise<void>;
  onApprove: (draftId: number) => Promise<void>;
  onReject: (draftId: number) => Promise<void>;
  onRegenerate: (draftId: number) => Promise<void>;
  onChangeBackground?: (draftId: number) => Promise<void>;
  onDownloadImage?: (draftId: number, jawabanUtama: string) => Promise<void>;
}

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  draf: {
    label: "Draf",
    cls: "bg-slate-100 text-slate-800 border-slate-300",
  },
  disetujui: {
    label: "Disetujui",
    cls: "bg-emerald-100 text-emerald-900 border-emerald-300",
  },
  ditolak: {
    label: "Ditolak",
    cls: "bg-rose-100 text-rose-900 border-rose-300",
  },
};

export function DraftCard({
  draft,
  allowedDifficulties,
  icons,
  iconsById,
  pastelColors,
  imageVersion = 0,
  busy = false,
  canMoveUp = false,
  canMoveDown = false,
  availableBabs = [],
  onMove,
  onOpenMoveVolume,
  onSaveEdit,
  onApprove,
  onReject,
  onRegenerate,
  onChangeBackground,
  onDownloadImage,
}: DraftCardProps) {
  const [editing, setEditing] = useState(false);
  const [editingRebus, setEditingRebus] = useState(false);
  const [showScoreInfo, setShowScoreInfo] = useState(false);

  const [jawaban, setJawaban] = useState(draft.jawaban_utama);
  const [deskripsi, setDeskripsi] = useState(draft.deskripsi_visual);
  const [petunjuk, setPetunjuk] = useState(draft.petunjuk);
  const [penjelasan, setPenjelasan] = useState(draft.penjelasan);
  const [varianText, setVarianText] = useState(
    (draft.varian_jawaban || []).join("\n")
  );
  const [savingLocal, setSavingLocal] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const isWorking = busy || savingLocal;
  const canApprove = Boolean(draft.validasi?.bisa_disetujui);
  const statusInfo = STATUS_BADGE[draft.status] || STATUS_BADGE.draf;
  const needsManualRebus = draft.gambar_status === "butuh_susunan_manual";

  function openInlineEdit() {
    setJawaban(draft.jawaban_utama);
    setDeskripsi(draft.deskripsi_visual);
    setPetunjuk(draft.petunjuk);
    setPenjelasan(draft.penjelasan);
    setVarianText((draft.varian_jawaban || []).join("\n"));
    setEditError(null);
    setEditing(true);
    setEditingRebus(false);
  }

  async function handleSaveInline(e: React.FormEvent) {
    e.preventDefault();
    setEditError(null);
    setSavingLocal(true);
    try {
      const variants = varianText
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
      await onSaveEdit(draft.id, {
        jawaban_utama: jawaban,
        deskripsi_visual: deskripsi,
        petunjuk,
        penjelasan,
        varian_jawaban: variants,
      });
      setEditing(false);
    } catch (err) {
      setEditError(
        err instanceof Error ? err.message : "Gagal menyimpan perubahan soal."
      );
    } finally {
      setSavingLocal(false);
    }
  }

  async function handleSaveManualRebus(
    rebus: RebusItem[],
    autoBuildTexts: boolean
  ) {
    setSavingLocal(true);
    try {
      await onSaveEdit(draft.id, { rebus, auto_build_texts: autoBuildTexts });
      setEditingRebus(false);
    } finally {
      setSavingLocal(false);
    }
  }

  async function handleDifficultyChange(newDiff: string) {
    setSavingLocal(true);
    try {
      await onSaveEdit(draft.id, { kesulitan: newDiff });
    } finally {
      setSavingLocal(false);
    }
  }

  return (
    <article
      aria-label={`Soal nomor ${draft.urutan}: ${draft.jawaban_utama}`}
      className={`rounded-2xl border bg-white shadow-sm transition-shadow hover:shadow-md ${
        draft.status === "disetujui"
          ? "border-emerald-300 ring-1 ring-emerald-200"
          : draft.status === "ditolak"
            ? "border-rose-200 opacity-85"
            : "border-slate-200"
      }`}
    >
      {/* Header kartu */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 border-b border-slate-100 bg-slate-50/70 rounded-t-2xl">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex h-7 min-w-[2rem] items-center justify-center rounded-lg bg-brand-navy text-white text-xs font-bold px-2">
            #{draft.urutan}
          </span>
          <h3 className="text-base sm:text-lg font-bold text-brand-ink tracking-tight">
            {draft.jawaban_utama}
          </h3>
          <span className="inline-flex items-center rounded-md bg-blue-50 border border-blue-200 px-2 py-0.5 text-xs font-semibold text-brand-navy">
            {draft.jumlah_kata} kata · {draft.jumlah_huruf} huruf
          </span>
          <span
            className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${statusInfo.cls}`}
          >
            {statusInfo.label}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Tombol pindah posisi & pindah bab */}
          {onMove && (
            <div className="inline-flex items-center gap-1 rounded-lg border border-studio-border bg-white px-1.5 py-0.5">
              <button
                type="button"
                disabled={isWorking || !canMoveUp}
                onClick={() => onMove(draft.id, { direction: "up" })}
                title="Pindah ke atas"
                aria-label={`Pindah soal nomor ${draft.urutan} ke atas`}
                className="p-1 rounded text-brand-ink hover:bg-studio-bg disabled:opacity-35"
              >
                <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
              <button
                type="button"
                disabled={isWorking || !canMoveDown}
                onClick={() => onMove(draft.id, { direction: "down" })}
                title="Pindah ke bawah"
                aria-label={`Pindah soal nomor ${draft.urutan} ke bawah`}
                className="p-1 rounded text-brand-ink hover:bg-studio-bg disabled:opacity-35"
              >
                <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
              {availableBabs.length > 1 && (
                <label className="inline-flex items-center gap-1 pl-1 border-l border-studio-border text-[11px] font-semibold text-studio-muted">
                  <ArrowRightLeft className="h-3 w-3" aria-hidden="true" />
                  <select
                    aria-label={`Pindah bab soal nomor ${draft.urutan}`}
                    value={draft.bab || 1}
                    disabled={isWorking}
                    onChange={(e) =>
                      onMove(draft.id, { target_bab: Number(e.target.value) })
                    }
                    className="bg-transparent text-xs font-semibold text-brand-ink py-0.5 pr-1 focus:outline-none"
                  >
                    {availableBabs.map((b) => (
                      <option key={b} value={b}>
                        Bab {b}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
          )}

          <label
            htmlFor={`kesulitan-${draft.id}`}
            className="text-xs font-medium text-slate-600"
          >
            Kesulitan:
          </label>
          <select
            id={`kesulitan-${draft.id}`}
            value={draft.kesulitan}
            disabled={isWorking}
            onChange={(e) => handleDifficultyChange(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-brand-ink"
          >
            {allowedDifficulties.map((lvl) => (
              <option key={lvl} value={lvl}>
                {lvl}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setShowScoreInfo((v) => !v)}
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs text-studio-muted hover:bg-studio-banner hover:text-brand-ink transition-colors"
            title="Klik untuk melihat ketentuan perhitungan skor kesulitan"
          >
            <span>(skor {draft.kesulitan_skor})</span>
            <Info className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Penjelasan ketentuan skor seragam per level (toggle) */}
      {showScoreInfo && (
        <div className="px-5 py-2.5 bg-studio-banner/80 border-b border-[#DCE6CF] text-xs text-[#345541] flex flex-wrap items-center justify-between gap-2">
          <div>
            <strong>Skor Seragam per Level:</strong>{" "}
            <strong>Mudah = 5</strong> · <strong>Sedang = 7</strong> ·{" "}
            <strong>Sulit = 10</strong>. Untuk 1 bab berisi 10 soal (4 Mudah + 4
            Sedang + 2 Sulit):{" "}
            <code>(4×5) + (4×7) + (2×10) = 68 poin/bab</code>. Nilai skor tiap
            level bisa diubah di menu <em>3. Pengaturan &amp; Ikon</em>.
          </div>
          <button
            type="button"
            onClick={() => setShowScoreInfo(false)}
            className="text-xs font-semibold underline shrink-0"
          >
            Tutup
          </button>
        </div>
      )}

      {/* Isi kartu */}
      <div className="p-5 space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Kolom kiri: Gambar & Validator */}
          <div className="lg:col-span-5 space-y-3">
            <RebusCardPreview
              draftId={draft.id}
              urutan={draft.urutan}
              jawabanUtama={draft.jawaban_utama}
              rebus={draft.rebus}
              gambarPath={draft.gambar_path}
              warnaLatar={draft.warna_latar}
              gambarStatus={draft.gambar_status}
              iconsById={iconsById}
              pastelColors={pastelColors}
              imageVersion={imageVersion}
              busy={isWorking}
              onChangeBackground={
                onChangeBackground
                  ? () => onChangeBackground(draft.id)
                  : undefined
              }
              onDownloadImage={
                onDownloadImage
                  ? () => onDownloadImage(draft.id, draft.jawaban_utama)
                  : undefined
              }
            />
            <ValidatorBadge validasi={draft.validasi} showDetails />
          </div>

          {/* Kolom kanan: Detail teks atau Form Edit Inline */}
          <div className="lg:col-span-7">
            {editing ? (
              <form
                onSubmit={handleSaveInline}
                className="space-y-3 rounded-xl border border-brand-navy/25 bg-slate-50 p-4"
                aria-label={`Edit draf soal nomor ${draft.urutan}`}
              >
                {editError && (
                  <div
                    role="alert"
                    className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-900"
                  >
                    {editError}
                  </div>
                )}
                <div>
                  <label
                    htmlFor={`edit-jawaban-${draft.id}`}
                    className="block text-xs font-semibold text-brand-navy mb-1"
                  >
                    Jawaban Utama (HURUF BESAR)
                  </label>
                  <input
                    id={`edit-jawaban-${draft.id}`}
                    type="text"
                    value={jawaban}
                    onChange={(e) => setJawaban(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold"
                    required
                  />
                </div>

                <div>
                  <label
                    htmlFor={`edit-petunjuk-${draft.id}`}
                    className="block text-xs font-semibold text-brand-navy mb-1"
                  >
                    Petunjuk (tidak boleh memuat kata dari jawaban)
                  </label>
                  <textarea
                    id={`edit-petunjuk-${draft.id}`}
                    rows={2}
                    value={petunjuk}
                    onChange={(e) => setPetunjuk(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor={`edit-deskripsi-${draft.id}`}
                    className="block text-xs font-semibold text-brand-navy mb-1"
                  >
                    Deskripsi Visual (aksesibilitas)
                  </label>
                  <textarea
                    id={`edit-deskripsi-${draft.id}`}
                    rows={3}
                    value={deskripsi}
                    onChange={(e) => setDeskripsi(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor={`edit-penjelasan-${draft.id}`}
                    className="block text-xs font-semibold text-brand-navy mb-1"
                  >
                    Penjelasan
                  </label>
                  <textarea
                    id={`edit-penjelasan-${draft.id}`}
                    rows={2}
                    value={penjelasan}
                    onChange={(e) => setPenjelasan(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor={`edit-varian-${draft.id}`}
                    className="block text-xs font-semibold text-brand-navy mb-1"
                  >
                    Varian Jawaban (opsional, satu per baris)
                  </label>
                  <textarea
                    id={`edit-varian-${draft.id}`}
                    rows={2}
                    value={varianText}
                    onChange={(e) => setVarianText(e.target.value)}
                    placeholder="Contoh: PAGAR-MAKAN TANAMAN"
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setEditing(false)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Batal</span>
                  </button>
                  <button
                    type="submit"
                    disabled={isWorking}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand-navy px-4 py-1.5 text-xs font-semibold text-white hover:bg-brand-navy-dark disabled:opacity-60"
                  >
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{isWorking ? "Memvalidasi..." : "Simpan & Validasi Ulang"}</span>
                  </button>
                </div>
              </form>
            ) : (
              <dl className="space-y-3 text-sm">
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Petunjuk
                  </dt>
                  <dd className="mt-0.5 text-brand-ink">
                    {draft.petunjuk || <span className="italic text-slate-400">Belum diisi</span>}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Deskripsi Visual
                  </dt>
                  <dd className="mt-0.5 text-slate-700 leading-relaxed">
                    {draft.deskripsi_visual || (
                      <span className="italic text-slate-400">Belum diisi</span>
                    )}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Penjelasan
                  </dt>
                  <dd className="mt-0.5 text-slate-700 leading-relaxed">
                    {draft.penjelasan || (
                      <span className="italic text-slate-400">Belum diisi</span>
                    )}
                  </dd>
                </div>

                {draft.varian_jawaban && draft.varian_jawaban.length > 0 && (
                  <div>
                    <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Varian Jawaban
                    </dt>
                    <dd className="mt-1 flex flex-wrap gap-1.5">
                      {draft.varian_jawaban.map((v, i) => (
                        <span
                          key={`${v}-${i}`}
                          className="rounded-md bg-slate-100 border border-slate-200 px-2 py-0.5 text-xs font-medium text-brand-ink"
                        >
                          {v}
                        </span>
                      ))}
                    </dd>
                  </div>
                )}
              </dl>
            )}
          </div>
        </div>

        {/* Penyusun rebus manual */}
        {editingRebus && (
          <ManualRebusEditor
            jawabanUtama={draft.jawaban_utama}
            initialRebus={draft.rebus}
            icons={icons}
            saving={isWorking}
            onSave={handleSaveManualRebus}
            onCancel={() => setEditingRebus(false)}
          />
        )}
      </div>

      {/* Footer tombol aksi per kartu */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 border-t border-slate-100 bg-slate-50/50 rounded-b-2xl">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isWorking}
            onClick={editing ? () => setEditing(false) : openInlineEdit}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-brand-ink hover:bg-slate-100 disabled:opacity-50"
          >
            <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{editing ? "Tutup Edit" : "Edit"}</span>
          </button>

          {draft.gambar_status !== "gambar_manual" && (
            <button
              type="button"
              disabled={isWorking}
              onClick={() => {
                setEditingRebus((v) => !v);
                setEditing(false);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold disabled:opacity-50 ${
                needsManualRebus
                  ? "border-amber-500 bg-amber-100 text-amber-950 hover:bg-amber-200"
                  : "border-slate-300 bg-white text-brand-ink hover:bg-slate-100"
              }`}
            >
              <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{needsManualRebus ? "Susun Rebus Manual" : "Ubah Rebus"}</span>
            </button>
          )}

          <button
            type="button"
            disabled={isWorking}
            onClick={() => onRegenerate(draft.id)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-brand-ink hover:bg-slate-100 disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${isWorking ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>Buat ulang</span>
          </button>

          {onOpenMoveVolume && (
            <button
              type="button"
              disabled={isWorking}
              onClick={() => onOpenMoveVolume(draft)}
              title="Pindahkan soal ini ke Volume atau Jenis Paket lain"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#C8DFA8] bg-[#F4F8EE] px-3 py-1.5 text-xs font-semibold text-[#103D34] hover:bg-[#E7F1DA] disabled:opacity-50"
            >
              <FolderInput className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Pindah Paket / Vol</span>
            </button>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={isWorking || draft.status === "ditolak"}
            onClick={() => onReject(draft.id)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-50 disabled:opacity-50"
          >
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Tolak</span>
          </button>

          <button
            type="button"
            disabled={isWorking || !canApprove || draft.status === "disetujui"}
            aria-disabled={!canApprove}
            title={
              !canApprove
                ? "Soal gagal validasi tidak bisa disetujui. Perbaiki dulu galat di atas."
                : "Setujui soal ini"
            }
            onClick={() => onApprove(draft.id)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-green-dark px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:bg-slate-300 disabled:text-slate-600 disabled:cursor-not-allowed"
          >
            <Check className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{draft.status === "disetujui" ? "Sudah Disetujui" : "Setujui"}</span>
          </button>
        </div>
      </div>
    </article>
  );
}
