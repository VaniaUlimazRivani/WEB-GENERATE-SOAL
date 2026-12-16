"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCheck,
  CheckCircle2,
  Coins,
  Copy,
  Download,
  FileJson,
  FolderArchive,
  FolderInput,
  Palette,
  Send,
  X,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { DraftCard } from "@/components/DraftCard";
import {
  ApiError,
  approveAllJobDrafts,
  approveDraft,
  changeDraftBackground,
  downloadDraftImage,
  downloadJobExport,
  fetchCmsImportJson,
  fetchIcons,
  fetchJobDetail,
  fetchJobs,
  fetchPackages,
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
  PackageItem,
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
  const [allJobs, setAllJobs] = useState<GenerationJob[]>([]);
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyDraftId, setBusyDraftId] = useState<number | null>(null);
  const [imageVersions, setImageVersions] = useState<Record<number, number>>({});
  const [exporting, setExporting] = useState(false);
  const [copyingCmsJson, setCopyingCmsJson] = useState(false);
  const [sendingAdmin, setSendingAdmin] = useState(false);
  const [approvingAll, setApprovingAll] = useState(false);
  const [rerenderingColor, setRerenderingColor] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>("semua");
  const [diffFilter, setDiffFilter] = useState<string>("semua");
  const [babFilter, setBabFilter] = useState<string>("semua");
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    message: string;
    targetJobLink?: { id: number; label: string };
  } | null>(null);

  // State modal pindah soal antar Volume / Paket
  const [movingDraft, setMovingDraft] = useState<DraftItem | null>(null);
  const [moveTargetMode, setMoveTargetMode] = useState<"existing_job" | "new_volume">(
    "existing_job"
  );
  const [moveTargetJobId, setMoveTargetJobId] = useState<number | "">("");
  const [moveTargetPaketId, setMoveTargetPaketId] = useState<number | "">("");
  const [moveTargetVolName, setMoveTargetVolName] = useState<string>("");
  const [moveTargetBab, setMoveTargetBab] = useState<number>(1);
  const [movingAcross, setMovingAcross] = useState(false);
  const [moveModalError, setMoveModalError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!jobId) return;
    try {
      const [jobRes, iconsRes, settingsRes, jobsRes, packagesRes] =
        await Promise.all([
          fetchJobDetail(jobId),
          fetchIcons(),
          fetchSettings(),
          fetchJobs().catch(() => ({ jobs: [] as GenerationJob[] })),
          fetchPackages().catch(() => ({ packages: [] as PackageItem[] })),
        ]);
      setJob(jobRes.job);
      setSummary(jobRes.ringkasan);
      setIcons(iconsRes.icons || []);
      setSettings(settingsRes.settings);
      setAllJobs(jobsRes.jobs || []);
      setPackages(packagesRes.packages || []);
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

  async function handleExport(
    format: "json" | "csv" | "cms_json" | "zip_json" | "zip_csv"
  ) {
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

  async function handleCopyCmsJson() {
    if (!jobId) return;
    setCopyingCmsJson(true);
    setFeedback(null);
    try {
      const payload = await fetchCmsImportJson(jobId);
      const formatted = JSON.stringify(payload, null, 2);
      if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(formatted);
      } else if (typeof document !== "undefined") {
        const ta = document.createElement("textarea");
        ta.value = formatted;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      setFeedback({
        type: "success",
        message: `JSON CMS Live (${payload.total_puzzles} soal · import_key: ${payload.import_key}) berhasil disalin! Siap ditempel di menu "Impor soal" CMS Main Yuk.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal menyalin JSON CMS Live.",
      });
    } finally {
      setCopyingCmsJson(false);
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

  async function handleApproveAll() {
    if (!jobId) return;
    setApprovingAll(true);
    setFeedback(null);
    try {
      const res = await approveAllJobDrafts(jobId);
      setJob(res.job);
      setSummary(res.ringkasan);
      const parts: string[] = [];
      if (res.disetujui_baru > 0) {
        parts.push(`${res.disetujui_baru} soal valid berhasil disetujui sekaligus`);
      } else {
        parts.push("Semua soal yang lolos validasi sudah disetujui");
      }
      if (res.dilewati_gagal_validasi > 0) {
        parts.push(
          `${res.dilewati_gagal_validasi} soal dilewati karena belum lolos validasi`
        );
      }
      if (res.dilewati_ditolak > 0) {
        parts.push(`${res.dilewati_ditolak} soal ditolak tetap dipertahankan`);
      }
      setFeedback({
        type: "success",
        message: `${parts.join(" · ")}.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal menyetujui semua soal.",
      });
    } finally {
      setApprovingAll(false);
    }
  }

  const otherJobs = useMemo(
    () => allJobs.filter((j) => Number(j.id) !== Number(job?.id)),
    [allJobs, job]
  );

  function openMoveVolumeModal(draft: DraftItem) {
    setMovingDraft(draft);
    setMoveModalError(null);
    setMoveTargetBab(1);
    if (otherJobs.length > 0) {
      setMoveTargetMode("existing_job");
      setMoveTargetJobId(otherJobs[0].id);
    } else {
      setMoveTargetMode("new_volume");
      setMoveTargetJobId("");
    }
    const altPkg =
      packages.find((p) => p.id !== job?.paket_id) || packages[0] || null;
    if (altPkg) {
      setMoveTargetPaketId(altPkg.id);
      setMoveTargetVolName(altPkg.next_volume || "Vol. 1");
    } else {
      setMoveTargetPaketId("");
      setMoveTargetVolName("");
    }
  }

  async function handleConfirmMoveAcross(e: React.FormEvent) {
    e.preventDefault();
    if (!movingDraft) return;
    setMoveModalError(null);
    setMovingAcross(true);
    try {
      const payload =
        moveTargetMode === "existing_job"
          ? {
              target_job_id: Number(moveTargetJobId),
              target_bab: moveTargetBab,
            }
          : {
              target_paket_id: Number(moveTargetPaketId),
              target_nama_volume: moveTargetVolName.trim() || undefined,
              target_bab: moveTargetBab,
            };

      if (
        moveTargetMode === "existing_job" &&
        (!moveTargetJobId || Number.isNaN(Number(moveTargetJobId)))
      ) {
        setMoveModalError("Pilih Volume tujuan terlebih dahulu.");
        return;
      }
      if (
        moveTargetMode === "new_volume" &&
        (!moveTargetPaketId || Number.isNaN(Number(moveTargetPaketId)))
      ) {
        setMoveModalError("Pilih Paket tujuan terlebih dahulu.");
        return;
      }

      const res = await moveDraft(movingDraft.id, payload);
      setJob(res.job);
      setSummary(res.ringkasan);
      setMovingDraft(null);

      // Segarkan daftar volume/paket di latar agar jumlah soal & next_volume mutakhir
      Promise.all([
        fetchJobs().catch(() => null),
        fetchPackages().catch(() => null),
      ]).then(([jobsRes, pkgsRes]) => {
        if (jobsRes?.jobs) setAllJobs(jobsRes.jobs);
        if (pkgsRes?.packages) setPackages(pkgsRes.packages);
      });

      const targetLabel = res.target_job
        ? `${res.target_job.paket_nama || "Paket"} · ${
            res.target_job.nama_volume || `Job #${res.target_job.id}`
          } (Bab ${res.draft.bab})`
        : "volume tujuan";

      setFeedback({
        type: "success",
        message: `Soal "${res.draft.jawaban_utama}" berhasil dipindahkan ke ${targetLabel}.`,
        targetJobLink: res.target_job
          ? {
              id: res.target_job.id,
              label: `Buka ${res.target_job.paket_nama} (${res.target_job.nama_volume || `Job #${res.target_job.id}`})`,
            }
          : undefined,
      });
    } catch (err) {
      setMoveModalError(
        err instanceof ApiError
          ? err.message
          : "Gagal memindahkan soal ke volume tujuan."
      );
    } finally {
      setMovingAcross(false);
    }
  }

  const approvedCount = drafts.filter((d) => d.status === "disetujui").length;
  const approvableRemainingCount = drafts.filter(
    (d) =>
      d.status === "draf" && Boolean(d.validasi?.bisa_disetujui)
  ).length;
  const totalCount = drafts.length;
  const approvedComp = summary?.komposisi_disetujui;
  const targetComp = summary?.target_komposisi || {};

  return (
    <AppShell activeJobId={jobId} activeContentType={job?.jenis_konten}>
      <div className="space-y-5 pb-32">
        {/* Header halaman */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-3">
              <Link
                href={
                  job?.jenis_konten
                    ? `/jobs?jenis=${encodeURIComponent(job.jenis_konten)}`
                    : "/jobs"
                }
                className="inline-flex items-center gap-1.5 text-xs font-bold text-[#103D34] hover:underline"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  Kembali ke Koleksi{" "}
                  {job?.jenis_konten === "main_langsung"
                    ? "Main Langsung"
                    : job?.jenis_konten === "liga_mingguan"
                      ? "Liga Mingguan"
                      : job?.jenis_konten === "soal_arena"
                        ? "Soal Arena"
                        : "Soal Solo"}
                </span>
              </Link>
              <span className="text-xs text-slate-300">·</span>
              <Link
                href="/"
                className="text-xs font-semibold text-slate-600 hover:text-brand-navy hover:underline"
              >
                Generate Soal Baru
              </Link>
            </div>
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
                {job.jenis_konten && (
                  <span className="inline-flex items-center rounded-full bg-[#EAF4DC] border border-[#C8DFA8] px-2.5 py-0.5 text-xs font-bold text-[#103D34]">
                    {job.jenis_konten === "main_langsung"
                      ? `Main Langsung${job.kategori_slug ? ` · ${job.kategori_slug}` : ""}`
                      : job.jenis_konten === "liga_mingguan"
                        ? "Liga Mingguan (5 Soal)"
                        : job.jenis_konten === "soal_arena"
                          ? "Soal Arena (cms_arena)"
                          : "Soal Solo (Volume)"}
                  </span>
                )}
                {job.lisensi_meta?.jenis_lisensi && (
                  <span className="inline-flex items-center rounded-full bg-slate-100 border border-slate-200 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                    Lisensi: {job.lisensi_meta.jenis_lisensi}
                  </span>
                )}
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
            <div className="flex flex-wrap items-center gap-3">
              <span>{feedback.message}</span>
              {feedback.targetJobLink && (
                <Link
                  href={`/jobs/${feedback.targetJobLink.id}`}
                  className="inline-flex items-center gap-1 rounded-lg border border-emerald-400 bg-white px-2.5 py-1 text-xs font-bold text-emerald-900 hover:bg-emerald-100"
                >
                  <span>{feedback.targetJobLink.label} →</span>
                </Link>
              )}
            </div>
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
                        onOpenMoveVolume={openMoveVolumeModal}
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
                disabled={approvingAll || approvableRemainingCount === 0}
                onClick={handleApproveAll}
                title={
                  approvableRemainingCount === 0
                    ? "Semua soal yang lolos validasi sudah disetujui"
                    : `Setujui sekaligus ${approvableRemainingCount} soal yang lolos validasi`
                }
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#103D34] px-4 py-2 text-xs sm:text-sm font-bold text-white hover:bg-[#0B2C25] disabled:opacity-50"
              >
                <CheckCheck className="h-4 w-4 text-studio-lime" aria-hidden="true" />
                <span>
                  {approvingAll
                    ? "Menyetujui..."
                    : approvableRemainingCount > 0
                      ? `Setujui Semua Soal (${approvableRemainingCount})`
                      : "Semua Soal Valid Disetujui"}
                </span>
              </button>

              <button
                type="button"
                disabled={copyingCmsJson || approvedCount === 0}
                onClick={handleCopyCmsJson}
                title="Salin JSON 100% siap tempel ke menu 'Impor soal' CMS Main Yuk Live"
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#24694F] bg-[#EAF4DC] px-3 py-2 text-xs sm:text-sm font-bold text-[#103D34] hover:bg-[#DCECCB] disabled:opacity-50"
              >
                <Copy className="h-4 w-4" aria-hidden="true" />
                <span>{copyingCmsJson ? "Menyalin..." : "Salin JSON CMS"}</span>
              </button>

              <button
                type="button"
                disabled={exporting || approvedCount === 0}
                onClick={() => handleExport("cms_json")}
                title="Unduh file cms_import.json siap unggah ke menu 'Impor soal' CMS Main Yuk Live"
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#103D34] bg-white px-3 py-2 text-xs sm:text-sm font-semibold text-[#103D34] hover:bg-[#F1F7EC] disabled:opacity-50"
              >
                <FileJson className="h-4 w-4" aria-hidden="true" />
                <span>CMS JSON</span>
              </button>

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

      {/* Modal Pindah Soal antar Volume / Jenis Paket */}
      {movingDraft && (
        <div
          role="dialog"
          aria-modal={true}
          aria-label={`Pindahkan soal ${movingDraft.jawaban_utama} ke Volume atau Paket lain`}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/55 p-4 backdrop-blur-[1px]"
          onClick={(e) => {
            if (e.target === e.currentTarget && !movingAcross) {
              setMovingDraft(null);
            }
          }}
        >
          <form
            onSubmit={handleConfirmMoveAcross}
            className="w-full max-w-lg rounded-2xl border border-[#DCE6CF] bg-white p-5 shadow-2xl space-y-4"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-base font-bold text-brand-navy flex items-center gap-2">
                  <FolderInput className="h-4 w-4 text-[#103D34]" aria-hidden="true" />
                  <span>Pindah Soal ke Volume / Paket Lain</span>
                </h3>
                <p className="text-xs text-slate-600 mt-1">
                  Soal{" "}
                  <strong className="text-brand-ink">
                    #{movingDraft.urutan} · {movingDraft.jawaban_utama}
                  </strong>{" "}
                  saat ini berada di{" "}
                  <strong>
                    {job?.paket_nama || `Paket #${job?.paket_id}`} ·{" "}
                    {job?.nama_volume || `Job #${job?.id}`} (Bab {movingDraft.bab || 1})
                  </strong>
                  .
                </p>
              </div>
              <button
                type="button"
                disabled={movingAcross}
                onClick={() => setMovingDraft(null)}
                aria-label="Tutup dialog pindah soal"
                className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            {moveModalError && (
              <div
                role="alert"
                className="rounded-xl border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-900"
              >
                {moveModalError}
              </div>
            )}

            <div className="flex gap-2">
              <button
                type="button"
                disabled={otherJobs.length === 0}
                onClick={() => setMoveTargetMode("existing_job")}
                className={`flex-1 rounded-xl border px-3 py-2 text-xs font-bold transition-colors ${
                  moveTargetMode === "existing_job"
                    ? "bg-[#103D34] text-white border-[#103D34]"
                    : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50 disabled:opacity-45"
                }`}
              >
                Volume yang Sudah Ada ({otherJobs.length})
              </button>
              <button
                type="button"
                onClick={() => setMoveTargetMode("new_volume")}
                className={`flex-1 rounded-xl border px-3 py-2 text-xs font-bold transition-colors ${
                  moveTargetMode === "new_volume"
                    ? "bg-[#103D34] text-white border-[#103D34]"
                    : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                }`}
              >
                Buat Volume Baru di Paket Lain
              </button>
            </div>

            {moveTargetMode === "existing_job" ? (
              <div className="space-y-3">
                <div>
                  <label
                    htmlFor="move-target-job"
                    className="block text-xs font-semibold text-brand-ink mb-1"
                  >
                    Pilih Paket &amp; Volume Tujuan
                  </label>
                  <select
                    id="move-target-job"
                    value={moveTargetJobId}
                    onChange={(e) =>
                      setMoveTargetJobId(e.target.value ? Number(e.target.value) : "")
                    }
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-brand-ink"
                    required
                  >
                    <option value="">-- Pilih Volume tujuan --</option>
                    {otherJobs.map((j) => (
                      <option key={j.id} value={j.id}>
                        {j.paket_nama || `Paket #${j.paket_id}`} —{" "}
                        {j.nama_volume || `Job #${j.id}`} ({j.jumlah} soal · {j.tema})
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <div>
                  <label
                    htmlFor="move-target-paket"
                    className="block text-xs font-semibold text-brand-ink mb-1"
                  >
                    Pilih Jenis Paket Tujuan
                  </label>
                  <select
                    id="move-target-paket"
                    value={moveTargetPaketId}
                    onChange={(e) => {
                      const nextId = e.target.value ? Number(e.target.value) : "";
                      setMoveTargetPaketId(nextId);
                      const found = packages.find((p) => p.id === nextId);
                      if (found) {
                        setMoveTargetVolName(found.next_volume || "Vol. 1");
                      }
                    }}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-brand-ink"
                    required
                  >
                    <option value="">-- Pilih Jenis Paket --</option>
                    {packages.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.nama} (lanjut {p.next_volume || "Vol. 1"})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="move-target-vol-name"
                    className="block text-xs font-semibold text-brand-ink mb-1"
                  >
                    Nama Volume Baru
                  </label>
                  <input
                    id="move-target-vol-name"
                    type="text"
                    value={moveTargetVolName}
                    onChange={(e) => setMoveTargetVolName(e.target.value)}
                    placeholder="Contoh: Vol. 5"
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                    required
                  />
                </div>
              </div>
            )}

            <div>
              <label
                htmlFor="move-target-bab"
                className="block text-xs font-semibold text-brand-ink mb-1"
              >
                Masukkan ke Bab
              </label>
              <select
                id="move-target-bab"
                value={moveTargetBab}
                onChange={(e) => setMoveTargetBab(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
              >
                {[1, 2, 3, 4, 5].map((b) => (
                  <option key={b} value={b}>
                    Bab {b}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                disabled={movingAcross}
                onClick={() => setMovingDraft(null)}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Batal
              </button>
              <button
                type="submit"
                disabled={movingAcross}
                className="inline-flex items-center gap-1.5 rounded-lg bg-studio-terracotta px-4 py-2 text-xs font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-60"
              >
                <FolderInput className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                <span>{movingAcross ? "Memindahkan..." : "Pindahkan Soal"}</span>
              </button>
            </div>
          </form>
        </div>
      )}
    </AppShell>
  );
}
