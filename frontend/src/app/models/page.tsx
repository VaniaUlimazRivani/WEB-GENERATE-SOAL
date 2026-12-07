"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  Camera,
  CheckCircle2,
  Cpu,
  Download,
  GitCompare,
  Loader2,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  ApiError,
  compareModels,
  downloadCompareScreenshot,
  fetchModelsQuota,
  fetchPackages,
  resetModelsQuota,
  updateModelsConfig,
} from "@/lib/api";
import type {
  CompareModelsResponse,
  ModelQuotaItem,
  ModelQuotaSnapshot,
  PackageItem,
} from "@/lib/types";

type TabMode = "quota" | "compare";

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  aktif: {
    label: "Aktif (Utama)",
    cls: "bg-emerald-100 text-emerald-900 border-emerald-300",
  },
  cadangan: {
    label: "Siap Cadangan",
    cls: "bg-sky-50 text-sky-900 border-sky-200",
  },
  hampir_habis: {
    label: "Hampir Habis",
    cls: "bg-amber-100 text-amber-900 border-amber-300",
  },
  kuota_habis: {
    label: "Kuota Habis (Auto-Skip)",
    cls: "bg-rose-100 text-rose-900 border-rose-300",
  },
  nonaktif: {
    label: "Nonaktif",
    cls: "bg-slate-100 text-slate-600 border-slate-300",
  },
};

export default function ModelsAndComparePage() {
  const [activeTab, setActiveTab] = useState<TabMode>("quota");
  const [quota, setQuota] = useState<ModelQuotaSnapshot | null>(null);
  const [editableModels, setEditableModels] = useState<ModelQuotaItem[]>([]);
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingConfig, setSavingConfig] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [newModelId, setNewModelId] = useState("");
  const [newModelLabel, setNewModelLabel] = useState("");

  // State Compare & SS Antar Model
  const [selectedPaketId, setSelectedPaketId] = useState<number>(0);
  const [compareTema, setCompareTema] = useState("");
  const [compareJumlah, setCompareJumlah] = useState(3);
  const [compareGaya, setCompareGaya] = useState<"mixed" | "challenging" | "classic">("mixed");
  const [compareCatatan, setCompareCatatan] = useState("");
  const [selectedModels, setSelectedModels] = useState<string[]>([
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
  ]);
  const [comparing, setComparing] = useState(false);
  const [compareElapsed, setCompareElapsed] = useState(0);
  const [compareResult, setCompareResult] = useState<CompareModelsResponse | null>(null);
  const [downloadingSs, setDownloadingSs] = useState(false);

  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [qRes, pRes] = await Promise.all([
        fetchModelsQuota(),
        fetchPackages(),
      ]);
      setQuota(qRes);
      setEditableModels(qRes.models || []);
      const pkgs = pRes.packages || [];
      setPackages(pkgs);
      if (pkgs.length > 0) {
        setSelectedPaketId((prev) => (prev > 0 ? prev : pkgs[0].id));
      }
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal memuat informasi kuota token & multi-model.",
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!comparing) {
      setCompareElapsed(0);
      return;
    }
    const start = Date.now();
    const timer = setInterval(() => {
      setCompareElapsed(Math.floor((Date.now() - start) / 1000));
    }, 500);
    return () => clearInterval(timer);
  }, [comparing]);

  function moveModelPriority(idx: number, dir: "up" | "down") {
    const swapIdx = dir === "up" ? idx - 1 : idx + 1;
    if (swapIdx < 0 || swapIdx >= editableModels.length) return;
    const next = [...editableModels];
    [next[idx], next[swapIdx]] = [next[swapIdx], next[idx]];
    setEditableModels(
      next.map((m, i) => ({ ...m, priority: i + 1 }))
    );
  }

  function updateModelField(
    idx: number,
    patch: Partial<ModelQuotaItem>
  ) {
    setEditableModels((prev) =>
      prev.map((m, i) => (i === idx ? { ...m, ...patch } : m))
    );
  }

  function handleAddModel() {
    const mid = newModelId.trim();
    if (!mid) return;
    if (editableModels.some((m) => m.model === mid)) {
      setFeedback({
        type: "error",
        message: `Model '${mid}' sudah ada di dalam daftar.`,
      });
      return;
    }
    setEditableModels((prev) => [
      ...prev,
      {
        priority: prev.length + 1,
        model: mid,
        label: newModelLabel.trim() || mid,
        enabled: true,
        notes: "Model tambahan editor",
        status: "cadangan",
        input_tokens: 0,
        output_tokens: 0,
        total_tokens: 0,
        daily_token_limit: 1_000_000,
        tokens_remaining: 1_000_000,
        remaining_pct: 100,
        requests: 0,
        daily_request_limit: 500,
        requests_remaining: 500,
        exhausted_until: null,
        last_error: null,
        last_used_at: null,
      },
    ]);
    setNewModelId("");
    setNewModelLabel("");
  }

  async function handleSaveModelConfig() {
    setSavingConfig(true);
    setFeedback(null);
    try {
      const updated = await updateModelsConfig(
        editableModels.map((m) => ({
          model: m.model,
          label: m.label,
          enabled: m.enabled,
          daily_token_limit: m.daily_token_limit,
          daily_request_limit: m.daily_request_limit,
          notes: m.notes,
        }))
      );
      setQuota(updated);
      setEditableModels(updated.models || []);
      setFeedback({
        type: "success",
        message:
          "Urutan prioritas multi-model Gemini & batas kuota harian berhasil disimpan.",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal menyimpan konfigurasi model.",
      });
    } finally {
      setSavingConfig(false);
    }
  }

  async function handleResetQuota(modelId?: string) {
    setResetting(true);
    setFeedback(null);
    try {
      const res = await resetModelsQuota(modelId);
      setQuota(res.quota);
      setEditableModels(res.quota.models || []);
      setFeedback({
        type: "success",
        message: modelId
          ? `Kuota harian & status model '${modelId}' berhasil direset.`
          : "Seluruh pencatatan kuota token harian berhasil direset.",
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError ? err.message : "Gagal mereset kuota token.",
      });
    } finally {
      setResetting(false);
    }
  }

  function toggleCompareModel(modelId: string) {
    setSelectedModels((prev) => {
      if (prev.includes(modelId)) {
        return prev.filter((m) => m !== modelId);
      }
      if (prev.length >= 4) {
        return prev;
      }
      return [...prev, modelId];
    });
  }

  async function handleRunCompare(e: React.FormEvent) {
    e.preventDefault();
    if (selectedModels.length < 2) {
      setFeedback({
        type: "error",
        message: "Pilih minimal 2 model Gemini untuk dibandingkan.",
      });
      return;
    }
    setComparing(true);
    setFeedback(null);
    try {
      const res = await compareModels({
        paket_id: selectedPaketId,
        models: selectedModels,
        tema: compareTema.trim() || undefined,
        jumlah: compareJumlah,
        catatan: compareCatatan.trim(),
        gaya_soal: compareGaya,
      });
      setCompareResult(res);
      if (res.quota_snapshot) {
        setQuota(res.quota_snapshot);
        setEditableModels(res.quota_snapshot.models || []);
      }
      setFeedback({
        type: "success",
        message: `Perbandingan ${res.results.length} model selesai! Screenshot perbandingan PNG siap dilihat dan diunduh.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal menjalankan perbandingan antar model.",
      });
    } finally {
      setComparing(false);
    }
  }

  async function handleDownloadSs() {
    if (!compareResult) return;
    setDownloadingSs(true);
    try {
      const filename = await downloadCompareScreenshot(compareResult.compare_id);
      setFeedback({
        type: "success",
        message: `Screenshot perbandingan ${filename} berhasil diunduh.`,
      });
    } catch (err) {
      setFeedback({
        type: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "Gagal mengunduh screenshot perbandingan.",
      });
    } finally {
      setDownloadingSs(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="block text-[0.69rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-1.5">
              MULTI-MODEL AI &amp; KUOTA TOKEN
            </span>
            <h1 className="text-xl sm:text-2xl font-extrabold text-brand-navy">
              Penggunaan Token, Failover Gemini &amp; Compare Antar Model
            </h1>
            <p className="text-sm text-slate-600 mt-1">
              Pantau sisa kuota token harian tiap model Gemini, atur urutan otomatis
              bila model utama habis, dan bandingkan hasil + screenshot (SS) antar
              model dengan proteksi bank soal <code>puzzles.sql</code>.
            </p>
          </div>
          <button
            type="button"
            onClick={loadAll}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-bold text-brand-ink hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Segarkan Status</span>
          </button>
        </div>

        {feedback && (
          <div
            role={feedback.type === "error" ? "alert" : "status"}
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

        {/* Kartu Ringkasan KPI Kuota Token & Bank Soal */}
        {quota && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-[#DCE6CF] bg-white p-4 space-y-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-studio-muted">
                Model Aktif Saat Ini
              </span>
              <p className="text-base font-extrabold text-[#103D34] flex items-center gap-1.5">
                <Cpu className="h-4 w-4 text-studio-terracotta" aria-hidden="true" />
                <span>{quota.active_model}</span>
              </p>
              <p className="text-xs text-slate-500">
                Provider: <strong>{quota.provider.toUpperCase()}</strong> · Tanggal {quota.date}
              </p>
            </div>

            <div className="rounded-2xl border border-[#DCE6CF] bg-white p-4 space-y-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-studio-muted">
                Sisa Kuota Token Total
              </span>
              <p className="text-xl font-extrabold text-[#24694F]">
                {quota.total_tokens_remaining.toLocaleString("id-ID")}
                <span className="text-xs font-bold ml-1.5 text-emerald-700">
                  ({quota.total_remaining_pct.toFixed(1)}%)
                </span>
              </p>
              <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden mt-1">
                <div
                  className={`h-full rounded-full ${
                    quota.total_remaining_pct > 30
                      ? "bg-[#24694F]"
                      : quota.total_remaining_pct > 10
                        ? "bg-amber-500"
                        : "bg-rose-600"
                  }`}
                  style={{ width: `${Math.max(2, Math.min(100, quota.total_remaining_pct))}%` }}
                />
              </div>
            </div>

            <div className="rounded-2xl border border-[#DCE6CF] bg-white p-4 space-y-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-studio-muted">
                Token Terpakai Hari Ini
              </span>
              <p className="text-xl font-extrabold text-brand-ink">
                {quota.total_tokens_used.toLocaleString("id-ID")}
              </p>
              <p className="text-xs text-slate-500">
                dari batas {quota.total_tokens_limit.toLocaleString("id-ID")} token ({quota.total_requests_today} panggilan)
              </p>
            </div>

            <div className="rounded-2xl border border-[#DCE6CF] bg-studio-banner/60 p-4 space-y-1">
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#24694F]">
                Bank Soal Anti-Duplikat
              </span>
              <p className="text-xl font-extrabold text-[#103D34] flex items-center gap-1.5">
                <ShieldCheck className="h-5 w-5 text-[#24694F]" aria-hidden="true" />
                <span>{(quota.bank_soal_total ?? 0).toLocaleString("id-ID")} soal</span>
              </p>
              <p className="text-xs text-[#345541]">
                Termasuk {(quota.bank_puzzles_sql_total ?? 0).toLocaleString("id-ID")} dari{" "}
                <code>puzzles.sql</code>
              </p>
            </div>
          </div>
        )}

        {/* Tab Switch */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
          <button
            type="button"
            onClick={() => setActiveTab("quota")}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-colors ${
              activeTab === "quota"
                ? "bg-brand-navy text-white shadow-sm"
                : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            <Cpu className="h-4 w-4" aria-hidden="true" />
            <span>Kuota Token &amp; Rantai Multi-Model</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("compare")}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-colors ${
              activeTab === "compare"
                ? "bg-brand-navy text-white shadow-sm"
                : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            <GitCompare className="h-4 w-4" aria-hidden="true" />
            <span>Compare &amp; SS Hasil Antar Model</span>
          </button>
        </div>

        {loading ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-600">
            Memuat data multi-model &amp; kuota token...
          </div>
        ) : activeTab === "quota" ? (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-brand-ink">
                    Urutan Prioritas Multi-Model Gemini (Auto-Failover)
                  </h2>
                  <p className="text-xs text-slate-600 mt-0.5">
                    Bila model urutan #1 kehabisan kuota harian atau mengembalikan HTTP 429, sistem otomatis melanjutkan ke model urutan berikutnya (#2 → #3 → dst.).
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={resetting}
                    onClick={() => handleResetQuota()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Reset Semua Kuota Hari Ini</span>
                  </button>
                  <button
                    type="button"
                    disabled={savingConfig}
                    onClick={handleSaveModelConfig}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-studio-terracotta px-4 py-1.5 text-xs font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-50"
                  >
                    <Save className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                    <span>{savingConfig ? "Menyimpan..." : "Simpan Urutan & Kuota"}</span>
                  </button>
                </div>
              </div>

              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="min-w-full text-left text-xs sm:text-sm">
                  <thead className="bg-slate-50 border-b border-slate-200 text-[11px] uppercase text-slate-600">
                    <tr>
                      <th className="px-3 py-2.5">Prioritas</th>
                      <th className="px-3 py-2.5">Model Gemini</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-3 py-2.5">Penggunaan &amp; Sisa Token</th>
                      <th className="px-3 py-2.5">Batas Harian</th>
                      <th className="px-3 py-2.5 text-right">Kontrol</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {editableModels.map((m, idx) => {
                      const st = STATUS_BADGE[m.status] || STATUS_BADGE.cadangan;
                      return (
                        <tr key={m.model} className="hover:bg-slate-50/70">
                          <td className="px-3 py-2.5 whitespace-nowrap">
                            <div className="inline-flex items-center gap-1">
                              <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-[#103D34] text-white text-xs font-bold">
                                #{idx + 1}
                              </span>
                              <button
                                type="button"
                                disabled={idx === 0}
                                onClick={() => moveModelPriority(idx, "up")}
                                aria-label={`Naikkan prioritas ${m.model}`}
                                className="p-1 rounded border border-slate-200 hover:bg-slate-100 disabled:opacity-30"
                              >
                                <ArrowUp className="h-3 w-3" />
                              </button>
                              <button
                                type="button"
                                disabled={idx === editableModels.length - 1}
                                onClick={() => moveModelPriority(idx, "down")}
                                aria-label={`Turunkan prioritas ${m.model}`}
                                className="p-1 rounded border border-slate-200 hover:bg-slate-100 disabled:opacity-30"
                              >
                                <ArrowDown className="h-3 w-3" />
                              </button>
                            </div>
                          </td>
                          <td className="px-3 py-2.5">
                            <div className="font-bold text-brand-ink">{m.label}</div>
                            <code className="text-[11px] text-slate-500">{m.model}</code>
                            {m.notes && (
                              <div className="text-[11px] text-slate-500 mt-0.5">{m.notes}</div>
                            )}
                            {m.last_error && (
                              <div className="text-[11px] text-rose-700 mt-0.5 max-w-xs truncate" title={m.last_error}>
                                Galat terakhir: {m.last_error}
                              </div>
                            )}
                          </td>
                          <td className="px-3 py-2.5 whitespace-nowrap">
                            <span
                              className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${st.cls}`}
                            >
                              {st.label}
                            </span>
                          </td>
                          <td className="px-3 py-2.5 min-w-[210px]">
                            <div className="flex justify-between text-[11px] font-semibold mb-1">
                              <span className="text-slate-600">
                                Pakai: {m.total_tokens.toLocaleString("id-ID")}
                              </span>
                              <span className="text-[#103D34]">
                                Sisa: {m.tokens_remaining.toLocaleString("id-ID")} ({m.remaining_pct.toFixed(1)}%)
                              </span>
                            </div>
                            <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                              <div
                                className={`h-full rounded-full ${
                                  m.remaining_pct > 30
                                    ? "bg-[#24694F]"
                                    : m.remaining_pct > 10
                                      ? "bg-amber-500"
                                      : "bg-rose-600"
                                }`}
                                style={{ width: `${Math.max(0, Math.min(100, m.remaining_pct))}%` }}
                              />
                            </div>
                            <div className="text-[11px] text-slate-500 mt-1">
                              Panggilan: {m.requests}/{m.daily_request_limit} · In {m.input_tokens.toLocaleString("id-ID")} / Out {m.output_tokens.toLocaleString("id-ID")}
                            </div>
                          </td>
                          <td className="px-3 py-2.5 whitespace-nowrap">
                            <input
                              type="number"
                              min={10000}
                              step={50000}
                              value={m.daily_token_limit}
                              onChange={(e) =>
                                updateModelField(idx, {
                                  daily_token_limit: Math.max(
                                    10000,
                                    Number(e.target.value) || 10000
                                  ),
                                })
                              }
                              aria-label={`Batas token harian ${m.model}`}
                              className="w-28 rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold"
                            />
                          </td>
                          <td className="px-3 py-2.5 whitespace-nowrap text-right">
                            <div className="inline-flex items-center gap-2">
                              <label className="inline-flex items-center gap-1 text-xs font-semibold cursor-pointer">
                                <input
                                  type="checkbox"
                                  checked={m.enabled}
                                  onChange={(e) =>
                                    updateModelField(idx, { enabled: e.target.checked })
                                  }
                                />
                                <span>Aktif</span>
                              </label>
                              <button
                                type="button"
                                disabled={resetting}
                                onClick={() => handleResetQuota(m.model)}
                                title="Reset kuota & status model ini"
                                className="rounded-md border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-100"
                              >
                                Reset
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* Tambah model Gemini baru ke rantai failover */}
              <div className="flex flex-wrap items-end gap-2 pt-2 border-t border-slate-100">
                <div>
                  <label htmlFor="new-model-id" className="block text-xs font-semibold text-slate-700 mb-1">
                    Tambah Model Gemini Lain
                  </label>
                  <input
                    id="new-model-id"
                    type="text"
                    value={newModelId}
                    onChange={(e) => setNewModelId(e.target.value)}
                    placeholder="Contoh: gemini-3.8-flash"
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs w-52"
                  />
                </div>
                <div>
                  <label htmlFor="new-model-label" className="block text-xs font-semibold text-slate-700 mb-1">
                    Label Tampilan (opsional)
                  </label>
                  <input
                    id="new-model-label"
                    type="text"
                    value={newModelLabel}
                    onChange={(e) => setNewModelLabel(e.target.value)}
                    placeholder="Gemini 3.8 Flash"
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs w-44"
                  />
                </div>
                <button
                  type="button"
                  onClick={handleAddModel}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#C8DFA8] bg-[#F4F8EE] px-3 py-1.5 text-xs font-bold text-[#103D34] hover:bg-[#E7F1DA]"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Tambahkan ke Daftar</span>
                </button>
              </div>
            </div>

            {/* Riwayat Auto-Failover */}
            {quota && quota.failover_events.length > 0 && (
              <div className="rounded-2xl border border-amber-200 bg-amber-50/60 p-5 space-y-2.5">
                <h3 className="text-sm font-bold text-amber-950">
                  Riwayat Perpindahan Model Otomatis (Failover Hari Ini)
                </h3>
                <ul className="space-y-1.5 text-xs text-amber-950">
                  {quota.failover_events.map((ev, i) => (
                    <li
                      key={`${ev.timestamp}-${i}`}
                      className="rounded-lg bg-white/80 border border-amber-200 px-3 py-2 flex flex-wrap items-center justify-between gap-2"
                    >
                      <span>
                        <strong>{ev.from_model}</strong> →{" "}
                        <strong>{ev.to_model || "cadangan berikutnya"}</strong> ({ev.reason})
                      </span>
                      <span className="text-[11px] text-slate-500">{ev.timestamp}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ) : (
          /* TAB 2: COMPARE & SS HASIL ANTAR MODEL */
          <div className="space-y-6">
            <form
              onSubmit={handleRunCompare}
              className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4"
            >
              <div>
                <h2 className="text-base font-bold text-brand-ink flex items-center gap-2">
                  <GitCompare className="h-4 w-4 text-studio-terracotta" aria-hidden="true" />
                  <span>Bandingkan &amp; Screenshot (SS) Hasil Antar Model Gemini</span>
                </h2>
                <p className="text-xs text-slate-600 mt-1">
                  Pilih 2–4 model Gemini. Sistem akan menjalankan ketentuan yang sama persis + validasi anti-duplikat terhadap seluruh bank soal <code>puzzles.sql</code>, lalu menghasilkan tabel perbandingan dan <strong>Screenshot (SS) PNG side-by-side</strong> yang bisa langsung diunduh.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <div className="md:col-span-2">
                  <label htmlFor="cmp-paket" className="block text-xs font-semibold text-slate-700 mb-1">
                    Paket Soal
                  </label>
                  <select
                    id="cmp-paket"
                    value={selectedPaketId}
                    onChange={(e) => setSelectedPaketId(Number(e.target.value))}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
                  >
                    {packages.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.nama} ({p.bahasa_konten.toUpperCase()})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="cmp-jumlah" className="block text-xs font-semibold text-slate-700 mb-1">
                    Jumlah Soal / Model
                  </label>
                  <select
                    id="cmp-jumlah"
                    value={compareJumlah}
                    onChange={(e) => setCompareJumlah(Number(e.target.value))}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
                  >
                    {[1, 2, 3, 4, 5].map((n) => (
                      <option key={n} value={n}>
                        {n} soal per model
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="cmp-gaya" className="block text-xs font-semibold text-slate-700 mb-1">
                    Gaya Soal
                  </label>
                  <select
                    id="cmp-gaya"
                    value={compareGaya}
                    onChange={(e) =>
                      setCompareGaya(
                        e.target.value as "mixed" | "challenging" | "classic"
                      )
                    }
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
                  >
                    <option value="mixed">Campuran (Klasik + Menantang)</option>
                    <option value="challenging">Menantang (Tebak Gambar)</option>
                    <option value="classic">Klasik (2×2 Standar)</option>
                  </select>
                </div>

                <div className="md:col-span-2">
                  <label htmlFor="cmp-tema" className="block text-xs font-semibold text-slate-700 mb-1">
                    Tema Soal (opsional — kosongkan untuk ikut nama paket)
                  </label>
                  <input
                    id="cmp-tema"
                    type="text"
                    value={compareTema}
                    onChange={(e) => setCompareTema(e.target.value)}
                    placeholder="Contoh: Kuliner Nusantara, Hewan Lucu, Wisata Alam..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="md:col-span-2">
                  <label htmlFor="cmp-catatan" className="block text-xs font-semibold text-slate-700 mb-1">
                    Catatan Prompt Tambahan (opsional)
                  </label>
                  <input
                    id="cmp-catatan"
                    type="text"
                    value={compareCatatan}
                    onChange={(e) => setCompareCatatan(e.target.value)}
                    placeholder="Contoh: Utamakan frasa populer sehari-hari yang seru..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <span className="block text-xs font-semibold text-slate-700">
                  Pilih Model Gemini yang Ingin Dibandingkan ({selectedModels.length}/4 dipilih, minimal 2):
                </span>
                <div className="flex flex-wrap gap-2">
                  {editableModels.map((m) => {
                    const checked = selectedModels.includes(m.model);
                    return (
                      <button
                        key={m.model}
                        type="button"
                        onClick={() => toggleCompareModel(m.model)}
                        className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition-colors ${
                          checked
                            ? "bg-[#103D34] text-white border-[#103D34]"
                            : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                        }`}
                      >
                        <Sparkles
                          className={`h-3.5 w-3.5 ${
                            checked ? "text-studio-lime" : "text-slate-400"
                          }`}
                          aria-hidden="true"
                        />
                        <span>{m.model}</span>
                        <span className="opacity-75 font-normal">
                          (sisa {m.remaining_pct.toFixed(0)}%)
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                <p className="text-xs text-slate-600">
                  Semua model diuji dengan bank anti-duplikat{" "}
                  <strong>{(quota?.bank_soal_total ?? 0).toLocaleString("id-ID")} soal</strong> (termasuk <code>puzzles.sql</code>).
                </p>
                <button
                  type="submit"
                  disabled={comparing || selectedModels.length < 2}
                  className="inline-flex items-center gap-2 rounded-xl bg-studio-terracotta px-5 py-2.5 text-sm font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-50"
                >
                  {comparing ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      <span>Membandingkan {selectedModels.length} model ({compareElapsed} dtk)...</span>
                    </>
                  ) : (
                    <>
                      <Camera className="h-4 w-4 text-studio-lime" aria-hidden="true" />
                      <span>Bandingkan &amp; Buat SS Perbandingan</span>
                    </>
                  )}
                </button>
              </div>
            </form>

            {/* Hasil Compare & Pratinjau Screenshot (SS) PNG */}
            {compareResult && (
              <div className="space-y-6">
                {/* Ringkasan & Tombol Unduh SS PNG */}
                <div className="rounded-2xl border border-[#DCE6CF] bg-white p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="text-base font-bold text-[#103D34]">
                        Hasil Perbandingan ({compareResult.paket_nama} · {compareResult.tema})
                      </h3>
                      <p className="text-xs text-slate-600">
                        Dicek otomatis terhadap{" "}
                        <strong>{compareResult.bank_soal_total.toLocaleString("id-ID")} soal eksisting</strong> (<code>puzzles.sql</code>).
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={downloadingSs}
                      onClick={handleDownloadSs}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#103D34] px-4 py-2 text-xs sm:text-sm font-bold text-white hover:bg-[#0B2C25] disabled:opacity-50"
                    >
                      <Download className="h-4 w-4 text-studio-lime" aria-hidden="true" />
                      <span>
                        {downloadingSs ? "Mengunduh..." : "Unduh Screenshot (SS) PNG"}
                      </span>
                    </button>
                  </div>

                  {/* Tabel Metrik Antar Model */}
                  <div className="overflow-x-auto rounded-xl border border-slate-200">
                    <table className="min-w-full text-left text-xs sm:text-sm">
                      <thead className="bg-slate-50 border-b border-slate-200 text-[11px] uppercase text-slate-600">
                        <tr>
                          <th className="px-3 py-2.5">Model Gemini</th>
                          <th className="px-3 py-2.5">Status</th>
                          <th className="px-3 py-2.5">Waktu</th>
                          <th className="px-3 py-2.5">Token Dipakai</th>
                          <th className="px-3 py-2.5">Sisa Kuota Token</th>
                          <th className="px-3 py-2.5">Lolos Validasi</th>
                          <th className="px-3 py-2.5">Duplikat puzzles.sql</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {compareResult.results.map((r) => (
                          <tr key={r.model}>
                            <td className="px-3 py-2.5 font-bold text-brand-ink">
                              {r.model}
                            </td>
                            <td className="px-3 py-2.5">
                              <span
                                className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-bold ${
                                  r.status === "berhasil"
                                    ? "bg-emerald-100 text-emerald-900 border-emerald-300"
                                    : "bg-rose-100 text-rose-900 border-rose-300"
                                }`}
                              >
                                {r.status === "berhasil" ? "Berhasil" : "Gagal"}
                              </span>
                            </td>
                            <td className="px-3 py-2.5 font-semibold">
                              {r.duration_sec.toFixed(2)} dtk
                            </td>
                            <td className="px-3 py-2.5">
                              <strong>{r.usage.total_tokens.toLocaleString("id-ID")}</strong>
                              <span className="text-[11px] text-slate-500 block">
                                In {r.usage.input_tokens.toLocaleString("id-ID")} / Out {r.usage.output_tokens.toLocaleString("id-ID")}
                              </span>
                            </td>
                            <td className="px-3 py-2.5 font-semibold text-[#103D34]">
                              {r.quota_after
                                ? `${r.quota_after.tokens_remaining.toLocaleString("id-ID")} (${r.quota_after.remaining_pct.toFixed(1)}%)`
                                : "-"}
                            </td>
                            <td className="px-3 py-2.5 font-bold">
                              {r.valid_count}/{r.generated_count}
                            </td>
                            <td className="px-3 py-2.5">
                              <span
                                className={`font-bold ${
                                  r.duplicate_bank_count === 0
                                    ? "text-emerald-700"
                                    : "text-rose-700"
                                }`}
                              >
                                {r.duplicate_bank_count === 0
                                  ? "0 (Aman)"
                                  : `${r.duplicate_bank_count} duplikat`}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {/* Pratinjau Screenshot (SS) Perbandingan PNG */}
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-studio-muted">
                      Pratinjau Screenshot (SS) Perbandingan Side-by-Side
                    </h4>
                    <div className="rounded-xl border border-slate-200 bg-[#F4F6F1] p-2 overflow-x-auto">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={compareResult.screenshot_url}
                        alt="Screenshot perbandingan hasil antar model Gemini"
                        className="max-w-full h-auto rounded-lg shadow-sm mx-auto"
                      />
                    </div>
                  </div>
                </div>

                {/* Detail Kartu Soal Per Model */}
                <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-5">
                  {compareResult.results.map((r) => (
                    <div
                      key={r.model}
                      className="rounded-2xl border border-slate-200 bg-white overflow-hidden flex flex-col"
                    >
                      <div className="bg-[#103D34] text-white px-4 py-3 flex items-center justify-between gap-2">
                        <span className="font-bold text-sm">{r.model}</span>
                        <span className="text-xs text-studio-lime font-semibold">
                          {r.usage.total_tokens.toLocaleString("id-ID")} tok · {r.duration_sec.toFixed(1)}s
                        </span>
                      </div>
                      <div className="p-4 space-y-4 flex-1">
                        {r.status !== "berhasil" ? (
                          <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
                            {r.error || "Model gagal merespons."}
                          </div>
                        ) : (
                          r.items.map((item) => (
                            <div
                              key={`${r.model}-${item.urutan}`}
                              className="rounded-xl border border-slate-200 p-3 space-y-2"
                            >
                              {item.card_url && (
                                /* eslint-disable-next-line @next/next/no-img-element */
                                <img
                                  src={item.card_url}
                                  alt={`Kartu ${item.jawaban_utama}`}
                                  className="w-full aspect-[980/780] object-contain rounded-lg border border-amber-200 bg-[#FDE5C9]"
                                />
                              )}
                              <div className="flex items-center justify-between gap-2">
                                <strong className="text-sm text-brand-navy">
                                  #{item.urutan} {item.jawaban_utama}
                                </strong>
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold border ${
                                    item.validasi?.bisa_disetujui
                                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                                      : "bg-amber-50 text-amber-800 border-amber-200"
                                  }`}
                                >
                                  {item.validasi?.bisa_disetujui ? "Valid" : "Perlu Cek"}
                                </span>
                              </div>
                              <p className="text-xs text-slate-700">
                                <strong>Clue:</strong> {item.petunjuk}
                              </p>
                              <p className="text-[11px] text-slate-500">
                                {item.penjelasan}
                              </p>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
