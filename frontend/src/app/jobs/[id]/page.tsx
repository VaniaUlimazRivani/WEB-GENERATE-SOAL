"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Coins,
  Download,
  FolderArchive,
  Palette,
  Send,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { DraftCard } from "@/components/DraftCard";
import {
  ApiError,
  approveDraft,
  changeDraftBackground,
  downloadDraftImage,
  downloadJobExport,
  fetchIcons,
  fetchJobDetail,
  fetchSettings,
  moveDraft,
  regenerateDraft,
  rejectDraft,
  rerenderJobImages,
  sendJobToAdmin,
  updateDraft,
} from "@/lib/api";
import type {
  DraftItem,
  GenerationJob,
  IconItem,
  JobSummary,
  RebusItem,
  RuntimeSettings,
} from "@/lib/types";

export default function JobReviewPage() {
  const params = useParams<{ id: string }>();
  const jobId = params?.id;

  const [job, setJob] = useState<GenerationJob | null>(null);
  const [summary, setSummary] = useState<JobSummary | null>(null);
  const [icons, setIcons] = useState<IconItem[]>([]);
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyDraftId, setBusyDraftId] = useState<number | null>(null);
  const [imageVersions, setImageVersions] = useState<Record<number, number>>({});
  const [exporting, setExporting] = useState(false);
  const [sendingAdmin, setSendingAdmin] = useState(false);
  const [rerenderingColor, setRerenderingColor] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>("semua");
  const [diffFilter, setDiffFilter] = useState<string>("semua");
  const [babFilter, setBabFilter] = useState<string>("semua");
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  const loadData = useCallback(async () => {
    if (!jobId) return;
    try {
      const [jobRes, iconsRes, settingsRes] = await Promise.all([
        fetchJobDetail(jobId),
        fetchIcons(),
        fetchSettings(),
      ]);
      setJob(jobRes.job);
      setSummary(jobRes.ringkasan);
      setIcons(iconsRes.icons || []);
      setSettings(settingsRes.settings);
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal memuat data job.",
      });
    } finally {
      setLoading(false);
    }
  }, [jobId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const iconsById = useMemo(() => {
    const map: Record<number, IconItem> = {};
    for (const ic of icons) {
      map[ic.id] = ic;
    }
    return map;
  }, [icons]);

  const allowedDifficulties = useMemo(() => {
    const fromTarget = Object.keys(summary?.target_komposisi || {});
    if (fromTarget.length > 0) return fromTarget;
    return settings?.kesulitan_diizinkan || ["Mudah", "Sedang", "Sulit"];
  }, [summary, settings]);

  const drafts = useMemo(() => {
    const list = job?.drafts || [];
    return [...list].sort((a, b) => {
      const babA = a.bab || 1;
      const babB = b.bab || 1;
      if (babA !== babB) return babA - babB;
      if (a.urutan !== b.urutan) return a.urutan - b.urutan;
      return a.id - b.id;
    });
  }, [job]);

  const babNumbers = useMemo(() => {
    const set = new Set<number>(drafts.map((d) => d.bab || 1));
    return Array.from(set).sort((a, b) => a - b);
  }, [drafts]);

  const filteredDrafts = useMemo(() => {
    return drafts.filter((d) => {
      if (statusFilter !== "semua" && d.status !== statusFilter) return false;
      if (diffFilter !== "semua" && d.kesulitan !== diffFilter) return false;
      if (babFilter !== "semua" && String(d.bab || 1) !== babFilter) return false;
      return true;
    });
  }, [drafts, statusFilter, diffFilter, babFilter]);

  const groupedByBab = useMemo(() => {
    const map = new Map<number, DraftItem[]>();
    for (const d of filteredDrafts) {
      const b = d.bab || 1;
      const arr = map.get(b) || [];
      arr.push(d);
      map.set(b, arr);
    }
    return Array.from(map.entries()).sort((a, b) => a[0] - b[0]);
  }, [filteredDrafts]);

  function applyDraftUpdate(updatedDraft: DraftItem, nextSummary?: JobSummary) {
    setJob((prev) =>
      prev
        ? {
            ...prev,
            drafts: (prev.drafts || []).map((d) =>
              d.id === updatedDraft.id ? updatedDraft : d
            ),
          }
        : prev
    );
    if (nextSummary) {
      setSummary(nextSummary);
    }
    setImageVersions((prev) => ({
      ...prev,
      [updatedDraft.id]: (prev[updatedDraft.id] || 0) + 1,
    }));
  }

  async function handleChangeBackground(draftId: number) {
    setBusyDraftId(draftId);
    setFeedback(null);
    try {
      const res = await changeDraftBackground(draftId);
      applyDraftUpdate(res.draft);
      setFeedback({
        type: "success",
        message: `Warna latar soal #${res.draft.urutan} diubah menjadi ${res.warna_latar} dan PNG dirender ulang.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal mengganti warna latar kartu.",
      });
    } finally {
      setBusyDraftId(null);
    }
  }

  async function handleDownloadImage(draftId: number, jawabanUtama: string) {
    setFeedback(null);
    try {
      const filename = await downloadDraftImage(draftId, jawabanUtama);
      setFeedback({
        type: "success",
        message: `Gambar kartu ${filename} berhasil diunduh.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal mengunduh PNG soal.",
      });
    }
  }

  async function handleSaveEdit(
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
  ) {
    setBusyDraftId(draftId);
    setFeedback(null);
    try {
      const res = await updateDraft(draftId, payload);
      applyDraftUpdate(res.draft, res.ringkasan);
      setFeedback({
        type: "success",
        message: `Draf #${res.draft.urutan} disimpan dan divalidasi ulang (${res.draft.validasi.status}).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal menyimpan perubahan.",
      });
      throw err;
    } finally {
      setBusyDraftId(null);
    }
  }

  async function handleMoveDraft(
    draftId: number,
    payload: { direction?: "up" | "down"; target_bab?: number }
  ) {
    setBusyDraftId(draftId);
    setFeedback(null);
    try {
      const res = await moveDraft(draftId, payload);
      setJob(res.job);
      setSummary(res.ringkasan);
      setFeedback({
        type: "success",
        message: payload.target_bab
          ? `Soal '${res.draft.jawaban_utama}' dipindahkan ke Bab ${res.draft.bab} (#${res.draft.urutan}).`
          : `Urutan soal '${res.draft.jawaban_utama}' dipindahkan ke #${res.draft.urutan}.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal memindahkan soal.",
      });
    } finally {
      setBusyDraftId(null);
    }
  }

  async function handleRerenderColorMode(mode: "natural" | "red_monochrome") {
    if (!jobId) return;
    setRerenderingColor(true);
    setFeedback(null);
    try {
      const res = await rerenderJobImages(jobId, mode);
      setJob(res.job);
      setSummary(res.ringkasan);
      setImageVersions((prev) => {
        const next = { ...prev };
        for (const d of res.job.drafts || []) {
          next[d.id] = (next[d.id] || 0) + 1;
        }
        return next;
      });
      setFeedback({
        type: "success",
        message: `${res.rendered} gambar soal dirender ulang dengan mode ${
          mode === "natural" ? "Warna Asli Objek (Twemoji)" : "Gaya Merah 4 Warna"
        }.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal merender ulang gambar soal.",
      });
    } finally {
      setRerenderingColor(false);
    }
  }

  async function handleApprove(draftId: number) {
    setBusyDraftId(draftId);
    setFeedback(null);
    try {
      const res = await approveDraft(draftId);
      applyDraftUpdate(res.draft, res.ringkasan);
      setFeedback({
        type: "success",
        message: `Soal #${res.draft.urutan} (${res.draft.jawaban_utama}) disetujui.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal menyetujui draf.",
      });
    } finally {
      setBusyDraftId(null);
    }
  }

  async function handleReject(draftId: number) {
    setBusyDraftId(draftId);
    setFeedback(null);
    try {
      const res = await rejectDraft(draftId);
      applyDraftUpdate(res.draft, res.ringkasan);
      setFeedback({
        type: "success",
        message: `Soal #${res.draft.urutan} ditolak.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message: err instanceof ApiError ? err.message : "Gagal menolak draf.",
      });
    } finally {
      setBusyDraftId(null);
    }
  }

  async function handleRegenerate(draftId: number) {
    setBusyDraftId(draftId);
    setFeedback(null);
    try {
      const res = await regenerateDraft(draftId);
      applyDraftUpdate(res.draft, res.ringkasan);
      setFeedback({
        type: "success",
        message: `Soal #${res.draft.urutan} berhasil dibuat ulang menjadi "${res.draft.jawaban_utama}".`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal membuat ulang soal.",
      });
    } finally {
      setBusyDraftId(null);
    }
  }

  async function handleExport(format: "json" | "csv" | "zip_json" | "zip_csv") {
    if (!jobId) return;
    setExporting(true);
    setFeedback(null);
    try {
      const { filename } = await downloadJobExport(jobId, format);
      setFeedback({
        type: "success",
        message: `Berhasil mengunduh ${filename}.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal mengunduh ekspor.",
      });
    } finally {
      setExporting(false);
    }
  }

  async function handleSendToAdmin() {
    if (!jobId) return;
    setSendingAdmin(true);
    setFeedback(null);
    try {
      const res = await sendJobToAdmin(jobId);
      setFeedback({
        type: "success",
        message: `Berhasil mengirim ${res.hasil_admin?.terkirim ?? 0} soal ke web admin (${res.ditambahkan_ke_existing} dicatat ke daftar soal eksisting).`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal mengirim soal ke web admin.",
      });
    } finally {
      setSendingAdmin(false);
    }
  }

  const approvedCount = drafts.filter((d) => d.status === "disetujui").length;
  const totalCount = drafts.length;
  const approvedComp = summary?.komposisi_disetujui;
  const targetComp = summary?.target_komposisi || {};

  return (
    <AppShell activeJobId={jobId}>
      <div className="space-y-5 pb-32">
        {/* Header halaman */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-navy hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Kembali ke Atur Ketentuan</span>
            </Link>
            <h1 className="text-xl sm:text-2xl font-bold text-brand-navy">
              Periksa Draf {job ? `— ${job.tema}` : ""}
              {job?.nama_volume ? ` (${job.nama_volume})` : ""}
            </h1>
            {job && (
              <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
                <span>
                  Job #{job.id} · {job.paket_nama || `Paket #${job.paket_id}`} ·{" "}
                  {job.jumlah_bab || 1} Bab · Bahasa{" "}
                  {job.bahasa === "en"
                    ? "English"
                    : job.bahasa === "min"
                      ? "Minangkabau"
                      : "Indonesia"}
                </span>
                {job.llm_usage && (
                  <span
                    className="inline-flex items-center gap-1 rounded-full bg-slate-100 border border-slate-200 px-2.5 py-0.5 text-xs font-medium text-slate-700"
                    title="Ringkasan pemanggilan LLM pada job ini"
                  >
                    <Coins className="h-3.5 w-3.5 text-brand-navy" aria-hidden="true" />
                    <span>
                      LLM ({job.llm_usage.provider}): {job.llm_usage.calls} panggilan ·{" "}
                      {job.llm_usage.total_tokens.toLocaleString("id-ID")} token · est. $
                      {job.llm_usage.estimasi_biaya_usd.toFixed(4)}
                    </span>
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Filter */}
          <div className="flex flex-wrap items-center gap-2.5">
            {babNumbers.length > 1 && (
              <div className="flex items-center gap-1.5">
                <label
                  htmlFor="filter-bab"
                  className="text-xs font-semibold text-slate-600"
                >
                  Bab:
                </label>
                <select
                  id="filter-bab"
                  value={babFilter}
                  onChange={(e) => setBabFilter(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
                >
                  <option value="semua">Semua Bab ({babNumbers.length})</option>
                  {babNumbers.map((b) => (
                    <option key={b} value={String(b)}>
                      Bab {b}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex items-center gap-1.5">
              <label
                htmlFor="filter-status"
                className="text-xs font-semibold text-slate-600"
              >
                Status:
              </label>
              <select
                id="filter-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
              >
                <option value="semua">Semua ({totalCount})</option>
                <option value="draf">Draf</option>
                <option value="disetujui">Disetujui ({approvedCount})</option>
                <option value="ditolak">Ditolak</option>
              </select>
            </div>

            <div className="flex items-center gap-1.5">
              <label
                htmlFor="filter-kesulitan"
                className="text-xs font-semibold text-slate-600"
              >
                Kesulitan:
              </label>
              <select
                id="filter-kesulitan"
                value={diffFilter}
                onChange={(e) => setDiffFilter(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
              >
                <option value="semua">Semua tingkat</option>
                {allowedDifficulties.map((lvl) => (
                  <option key={lvl} value={lvl}>
                    {lvl}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-1.5 ml-auto">
              <Palette className="h-3.5 w-3.5 text-studio-muted" aria-hidden="true" />
              <button
                type="button"
                disabled={rerenderingColor || loading}
                onClick={() => handleRerenderColorMode("natural")}
                className="rounded-lg border border-[#D8E1D2] bg-white px-2.5 py-1.5 text-xs font-semibold text-brand-ink hover:bg-studio-banner disabled:opacity-50"
              >
                {rerenderingColor ? "Merender..." : "Render Warna Asli"}
              </button>
              <button
                type="button"
                disabled={rerenderingColor || loading}
                onClick={() => handleRerenderColorMode("red_monochrome")}
                className="rounded-lg border border-[#D8E1D2] bg-white px-2.5 py-1.5 text-xs font-semibold text-studio-muted hover:bg-studio-banner disabled:opacity-50"
              >
                Gaya Merah 4 Warna
              </button>
            </div>
          </div>
        </div>

        {/* Umpan balik aksi */}
        {feedback && (
          <div
            role={feedback.type === "error" ? "alert" : "status"}
            aria-live="polite"
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium ${
              feedback.type === "error"
                ? "border-rose-300 bg-rose-50 text-rose-900"
                : "border-emerald-300 bg-emerald-50 text-emerald-950"
            }`}
          >
            {feedback.type === "error" ? (
              <AlertCircle className="h-5 w-5 shrink-0 mt-0.5 text-rose-700" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5 text-emerald-700" aria-hidden="true" />
            )}
            <span>{feedback.message}</span>
          </div>
        )}

        {/* Daftar Kartu Draf */}
        {loading ? (
          <div
            role="status"
            className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-600"
          >
            Memuat draf soal dan hasil validator...
          </div>
        ) : filteredDrafts.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
            Tidak ada draf yang cocok dengan filter saat ini.
          </div>
        ) : (
          <div className="space-y-8">
            {groupedByBab.map(([babNum, babDrafts]) => {
              const babSummary = summary?.komposisi_per_bab?.[String(babNum)];
              return (
                <section key={babNum} className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-brand-navy text-white px-4 py-2.5 shadow-sm">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h2 className="text-sm sm:text-base font-bold">
                        Bab {babNum} ({babDrafts.length} soal)
                      </h2>
                      {babSummary && typeof babSummary.total_skor === "number" && (
                        <span className="rounded-md bg-studio-lime text-[#123F34] px-2 py-0.5 text-xs font-bold">
                          Total skor: {babSummary.total_skor} poin
                        </span>
                      )}
                    </div>
                    {babSummary && (
                      <div className="flex flex-wrap items-center gap-1.5 text-xs">
                        <span>
                          Disetujui:{" "}
                          <strong>
                            {babSummary.disetujui}/{babSummary.jumlah}
                          </strong>
                        </span>
                        {Object.entries(babSummary.target).map(([lvl, tgt]) => (
                          <span
                            key={lvl}
                            className="rounded bg-white/15 px-2 py-0.5 font-medium"
                          >
                            {lvl}: {babSummary.komposisi_disetujui.aktual?.[lvl] ?? 0}/{tgt}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="space-y-5">
                    {babDrafts.map((draft, idx) => (
                      <DraftCard
                        key={draft.id}
                        draft={draft}
                        allowedDifficulties={allowedDifficulties}
                        icons={icons}
                        iconsById={iconsById}
                        pastelColors={settings?.warna_pastel}
                        imageVersion={imageVersions[draft.id] || 0}
                        busy={busyDraftId === draft.id}
                        canMoveUp={idx > 0}
                        canMoveDown={idx < babDrafts.length - 1}
                        availableBabs={babNumbers}
                        onMove={handleMoveDraft}
                        onSaveEdit={handleSaveEdit}
                        onApprove={handleApprove}
                        onReject={handleReject}
                        onRegenerate={handleRegenerate}
                        onChangeBackground={handleChangeBackground}
                        onDownloadImage={handleDownloadImage}
                      />
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        )}
      </div>

      {/* Footer sticky ringkasan & aksi ekspor/kirim */}
      {!loading && job && (
        <footer
          aria-label="Ringkasan persetujuan dan ekspor"
          className="fixed bottom-0 inset-x-0 lg:left-[246px] z-20 border-t border-studio-border bg-white/95 backdrop-blur shadow-[0_-4px_20px_rgba(16,61,52,0.08)]"
        >
          <div className="max-w-[1500px] mx-auto px-5 lg:px-11 py-3.5 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-3">
                <p className="text-sm sm:text-base font-bold text-brand-navy">
                  {approvedCount} dari {totalCount} disetujui
                </p>
                <div className="flex flex-wrap items-center gap-1.5">
                  {Object.entries(targetComp).map(([lvl, target]) => {
                    const actual = approvedComp?.aktual?.[lvl] ?? 0;
                    const met = actual === target;
                    return (
                      <span
                        key={lvl}
                        className={`rounded-md px-2 py-0.5 text-xs font-semibold border ${
                          met
                            ? "bg-emerald-50 text-emerald-900 border-emerald-300"
                            : "bg-slate-100 text-slate-800 border-slate-300"
                        }`}
                      >
                        {lvl}: {actual}/{target}
                      </span>
                    );
                  })}
                </div>
              </div>
              {approvedComp && (
                <p
                  aria-live="polite"
                  className={`text-xs font-medium ${
                    approvedComp.terpenuhi
                      ? "text-emerald-800"
                      : "text-amber-900"
                  }`}
                >
                  {approvedComp.terpenuhi
                    ? "Komposisi kesulitan yang disetujui telah memenuhi target paket."
                    : approvedComp.pesan}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={exporting || approvedCount === 0}
                onClick={() => handleExport("zip_json")}
                className="inline-flex items-center gap-1.5 rounded-xl bg-brand-green-dark px-3.5 py-2 text-xs sm:text-sm font-bold text-white hover:bg-emerald-800 disabled:opacity-50"
              >
                <FolderArchive className="h-4 w-4" aria-hidden="true" />
                <span>ZIP (JSON + PNG)</span>
              </button>

              <button
                type="button"
                disabled={exporting || approvedCount === 0}
                onClick={() => handleExport("zip_csv")}
                className="inline-flex items-center gap-1.5 rounded-xl border border-brand-green-dark bg-brand-green-light px-3.5 py-2 text-xs sm:text-sm font-semibold text-brand-green-dark hover:bg-emerald-100 disabled:opacity-50"
              >
                <FolderArchive className="h-4 w-4" aria-hidden="true" />
                <span>ZIP (CSV + PNG)</span>
              </button>

              <button
                type="button"
                disabled={exporting || approvedCount === 0}
                onClick={() => handleExport("json")}
                className="inline-flex items-center gap-1.5 rounded-xl border border-brand-navy bg-white px-3 py-2 text-xs sm:text-sm font-semibold text-brand-navy hover:bg-brand-navy-light disabled:opacity-50"
              >
                <Download className="h-4 w-4" aria-hidden="true" />
                <span>JSON</span>
              </button>

              <button
                type="button"
                disabled={exporting || approvedCount === 0}
                onClick={() => handleExport("csv")}
                className="inline-flex items-center gap-1.5 rounded-xl border border-brand-navy bg-white px-3 py-2 text-xs sm:text-sm font-semibold text-brand-navy hover:bg-brand-navy-light disabled:opacity-50"
              >
                <Download className="h-4 w-4" aria-hidden="true" />
                <span>CSV</span>
              </button>

              <button
                type="button"
                disabled={sendingAdmin || approvedCount === 0}
                onClick={handleSendToAdmin}
                className="inline-flex items-center gap-1.5 rounded-[10px] bg-studio-terracotta px-4 py-2 text-xs sm:text-sm font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-50 transition-colors"
              >
                <Send className="h-4 w-4 text-studio-lime" aria-hidden="true" />
                <span>
                  {sendingAdmin ? "Mengirim..." : "Kirim ke web admin"}
                </span>
              </button>
            </div>
          </div>
        </footer>
      )}
    </AppShell>
  );
}
