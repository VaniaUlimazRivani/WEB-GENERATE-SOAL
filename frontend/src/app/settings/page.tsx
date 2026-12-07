"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Palette,
  Plus,
  RefreshCw,
  Save,
  Sliders,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { IconCatalogManager } from "@/components/IconCatalogManager";
import {
  ApiError,
  fetchExistingQuestions,
  fetchIcons,
  fetchSettings,
  importExistingQuestionsCsv,
  syncPuzzlesSqlBank,
  updateSettings,
} from "@/lib/api";
import type {
  DifficultyWeights,
  ExistingQuestionItem,
  IconItem,
  RuntimeSettings,
} from "@/lib/types";

type TabId = "ikon" | "bobot" | "pastel" | "impor";

const WEIGHT_FIELDS: { key: keyof DifficultyWeights; label: string; hint: string }[] = [
  {
    key: "per_extra_cell",
    label: "Bobot per sel tambahan (> 2 sel)",
    hint: "Dikalikan (jumlah_sel - 2). Bawaan: 3",
  },
  {
    key: "per_crossed_char",
    label: "Bobot per huruf yang dicoret",
    hint: "Jumlah huruf di dalam balon coretan. Bawaan: 1",
  },
  {
    key: "per_added_char",
    label: "Bobot per huruf yang ditambahkan",
    hint: "Jumlah huruf di seluruh sel huruf. Bawaan: 1",
  },
  {
    key: "per_ambiguous_icon",
    label: "Bobot tiap ikon bertanda ambigu",
    hint: "Tambahan untuk ikon bertanda ambigu=true. Bawaan: 2",
  },
  {
    key: "extra_words_gt3",
    label: "Bobot jawaban lebih dari 3 kata",
    hint: "Tambahan bila jumlah kata > 3. Bawaan: 2",
  },
];

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState<TabId>("ikon");
  const [icons, setIcons] = useState<IconItem[]>([]);
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [existingQuestions, setExistingQuestions] = useState<ExistingQuestionItem[]>([]);
  const [existingTotal, setExistingTotal] = useState(0);
  const [existingSumberCounts, setExistingSumberCounts] = useState<Record<string, number>>({});
  const [puzzlesSqlAvailable, setPuzzlesSqlAvailable] = useState(false);
  const [existingSearch, setExistingSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [newPastel, setNewPastel] = useState("#E8F8F5");
  const [csvText, setCsvText] = useState("");
  const [csvFile, setCsvFile] = useState<File | null>(null);

  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  const showFeedback = useCallback((type: "success" | "error", message: string) => {
    setFeedback({ type, message });
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const [iconsRes, settingsRes, existingRes] = await Promise.all([
        fetchIcons(),
        fetchSettings(),
        fetchExistingQuestions(undefined, 300),
      ]);
      setIcons(iconsRes.icons || []);
      setSettings(settingsRes.settings);
      setExistingQuestions(existingRes.existing_questions || []);
      setExistingTotal(existingRes.total ?? (existingRes.existing_questions || []).length);
      setExistingSumberCounts(existingRes.sumber_counts || {});
      setPuzzlesSqlAvailable(Boolean(existingRes.puzzles_sql_available));
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal memuat pengaturan."
      );
    } finally {
      setLoading(false);
    }
  }, [showFeedback]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleSaveWeights(e: React.FormEvent) {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    try {
      const res = await updateSettings({
        bobot_skor: settings.bobot_skor,
        skor_per_level: settings.skor_per_level || {
          Mudah: 5,
          Sedang: 7,
          Sulit: 10,
        },
        mode_netral: settings.mode_netral,
        kesulitan_diizinkan: settings.kesulitan_diizinkan,
      });
      setSettings(res.settings);
      showFeedback("success", "Skor per level, bobot kesulitan, dan mode netral berhasil disimpan.");
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menyimpan pengaturan."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveIconColorMode(mode: "natural" | "red_monochrome") {
    setSaving(true);
    try {
      const res = await updateSettings({ gaya_warna_ikon: mode });
      setSettings(res.settings);
      showFeedback(
        "success",
        `Gaya pewarnaan ikon bawaan diubah ke ${
          mode === "natural"
            ? "Warna Asli Objek (Twemoji + garis tepi tipis)"
            : "Gaya Merah 4 Warna"
        }.`
      );
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError
          ? err.message
          : "Gagal menyimpan gaya warna ikon."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSavePastels(nextColors: string[]) {
    setSaving(true);
    try {
      const res = await updateSettings({ warna_pastel: nextColors });
      setSettings(res.settings);
      showFeedback("success", "Daftar warna pastel kartu berhasil diperbarui.");
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menyimpan warna pastel."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleImportCsv(e: React.FormEvent) {
    e.preventDefault();
    if (!csvFile && !csvText.trim()) {
      showFeedback("error", "Pilih berkas CSV/SQL atau tempel teks terlebih dahulu.");
      return;
    }
    setSaving(true);
    try {
      const res = await importExistingQuestionsCsv(csvFile || csvText);
      showFeedback(
        "success",
        `Impor ${(res.format || "csv").toUpperCase()} selesai: ${res.diimpor} soal ditambahkan, ${res.dilewati} dilewati (duplikat/kosong). Total bank: ${res.total_bank ?? existingTotal}.`
      );
      setCsvText("");
      setCsvFile(null);
      await loadAll();
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal mengimpor berkas soal eksisting."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSyncPuzzlesSql() {
    setSaving(true);
    try {
      const res = await syncPuzzlesSqlBank();
      showFeedback(
        "success",
        `Sinkronisasi ${res.file} selesai: ${res.diimpor} soal baru masuk, ${res.dilewati} sudah ada. Total bank anti-duplikat: ${res.total_bank.toLocaleString("id-ID")} soal.`
      );
      await loadAll();
    } catch (err) {
      showFeedback(
        "error",
        err instanceof ApiError ? err.message : "Gagal menyinkronkan puzzles.sql."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSearchExisting(q: string) {
    setExistingSearch(q);
    try {
      const res = await fetchExistingQuestions(q, 300);
      setExistingQuestions(res.existing_questions || []);
      setExistingTotal(res.total ?? (res.existing_questions || []).length);
    } catch {
      // Abaikan error sementara saat mengetik
    }
  }

  const handleIconSaved = useCallback((saved: IconItem) => {
    setIcons((prev) => {
      const exists = prev.some((ic) => ic.id === saved.id);
      if (exists) {
        return prev.map((ic) => (ic.id === saved.id ? saved : ic));
      }
      return [...prev, saved];
    });
  }, []);

  const tabs: { id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "ikon", label: `Katalog Ikon (${icons.length})`, icon: Sparkles },
    { id: "bobot", label: "Bobot Skor & Mode Netral", icon: Sliders },
    { id: "pastel", label: "Warna Pastel Kartu", icon: Palette },
    { id: "impor", label: `Soal Eksisting (${existingTotal.toLocaleString("id-ID")})`, icon: Database },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-brand-navy">
            Pengaturan dan Katalog Ikon
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Kelola katalog ikon Twemoji (nama, sinonim, deskripsi netral), bobot
            skor kesulitan, warna pastel kartu soal, dan impor daftar soal yang
            sudah ada.
          </p>
        </div>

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

        {/* Tab navigasi aksesibel */}
        <div
          role="tablist"
          aria-label="Bagian pengaturan"
          className="flex flex-wrap gap-2 border-b border-slate-200 pb-3"
        >
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const selected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                type="button"
                id={`tab-${tab.id}`}
                aria-selected={selected}
                aria-controls={`panel-${tab.id}`}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-colors ${
                  selected
                    ? "bg-brand-navy text-white shadow-sm"
                    : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {loading ? (
          <div
            role="status"
            className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600"
          >
            Memuat pengaturan dan katalog ikon...
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            {/* Tab 1: Katalog Ikon */}
            {activeTab === "ikon" && (
              <div role="tabpanel" id="panel-ikon" aria-labelledby="tab-ikon">
                <IconCatalogManager
                  icons={icons}
                  onChanged={loadAll}
                  onIconSaved={handleIconSaved}
                  onFeedback={showFeedback}
                />
              </div>
            )}

            {/* Tab 2: Bobot Skor & Mode Netral */}
            {activeTab === "bobot" && settings && (
              <form
                role="tabpanel"
                id="panel-bobot"
                aria-labelledby="tab-bobot"
                onSubmit={handleSaveWeights}
                className="space-y-6 max-w-3xl"
              >
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 flex items-start justify-between gap-4">
                  <div>
                    <label
                      htmlFor="toggle-mode-netral"
                      className="text-sm font-bold text-brand-navy block"
                    >
                      Mode Deskripsi Visual Netral
                    </label>
                    <p className="text-xs text-slate-600 mt-0.5">
                      Bila aktif, deskripsi visual hanya menjelaskan bentuk, warna,
                      dan posisi tanpa menyebut nama benda ikon.
                    </p>
                  </div>
                  <input
                    id="toggle-mode-netral"
                    type="checkbox"
                    checked={settings.mode_netral}
                    onChange={(e) =>
                      setSettings({ ...settings, mode_netral: e.target.checked })
                    }
                    className="h-5 w-5 rounded border-slate-300 text-brand-navy mt-1"
                  />
                </div>

                {/* Skor Seragam per Level (10 soal per bab) */}
                <div className="rounded-xl border border-[#DCE6CF] bg-studio-banner/60 p-4 space-y-3">
                  <div>
                    <h3 className="text-sm font-bold text-brand-ink">
                      Skor Seragam per Level (10 Soal per Bab)
                    </h3>
                    <p className="text-xs text-studio-muted mt-0.5">
                      Setiap soal di level yang sama mendapat skor merata.
                      Komposisi baku 1 bab: 4 Mudah + 4 Sedang + 2 Sulit.
                    </p>
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    {(["Mudah", "Sedang", "Sulit"] as const).map((lvl) => {
                      const currentScores = settings.skor_per_level || {
                        Mudah: 5,
                        Sedang: 7,
                        Sulit: 10,
                      };
                      return (
                        <div key={lvl}>
                          <label
                            htmlFor={`skor-level-${lvl}`}
                            className="block text-xs font-semibold text-brand-ink mb-1"
                          >
                            Skor {lvl}
                          </label>
                          <input
                            id={`skor-level-${lvl}`}
                            type="number"
                            min={1}
                            max={100}
                            value={currentScores[lvl] ?? (lvl === "Mudah" ? 5 : lvl === "Sedang" ? 7 : 10)}
                            onChange={(e) =>
                              setSettings({
                                ...settings,
                                skor_per_level: {
                                  ...currentScores,
                                  [lvl]: Math.max(1, Number(e.target.value) || 1),
                                },
                              })
                            }
                            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-bold"
                          />
                        </div>
                      );
                    })}
                  </div>
                  {(() => {
                    const sc = settings.skor_per_level || {
                      Mudah: 5,
                      Sedang: 7,
                      Sulit: 10,
                    };
                    const m = sc.Mudah ?? 5;
                    const s = sc.Sedang ?? 7;
                    const h = sc.Sulit ?? 10;
                    const perBab = 4 * m + 4 * s + 2 * h;
                    return (
                      <p className="text-xs font-semibold text-[#24694F]">
                        Perhitungan 1 Bab (10 soal): (4 × {m}) + (4 × {s}) + (2 ×{" "}
                        {h}) = <strong>{perBab} poin/bab</strong> (1 Volume 2 bab
                        = <strong>{perBab * 2} poin</strong>)
                      </p>
                    );
                  })()}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {WEIGHT_FIELDS.map(({ key, label, hint }) => (
                    <div key={key} className="space-y-1">
                      <label
                        htmlFor={`weight-${key}`}
                        className="block text-sm font-semibold text-brand-ink"
                      >
                        {label}
                      </label>
                      <input
                        id={`weight-${key}`}
                        type="number"
                        min={0}
                        max={50}
                        value={settings.bobot_skor[key]}
                        onChange={(e) =>
                          setSettings({
                            ...settings,
                            bobot_skor: {
                              ...settings.bobot_skor,
                              [key]: Math.max(0, Number(e.target.value) || 0),
                            },
                          })
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold"
                      />
                      <p className="text-xs text-slate-500">{hint}</p>
                    </div>
                  ))}
                </div>

                <div>
                  <label
                    htmlFor="input-kesulitan-diizinkan"
                    className="block text-sm font-semibold text-brand-ink mb-1"
                  >
                    Tingkat Kesulitan yang Diizinkan (pisahkan koma)
                  </label>
                  <input
                    id="input-kesulitan-diizinkan"
                    type="text"
                    value={settings.kesulitan_diizinkan.join(", ")}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        kesulitan_diizinkan: e.target.value
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      })
                    }
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                  />
                  <p className="text-xs text-slate-500 mt-1">
                    Contoh: Mudah, Sedang, Sulit (bisa ditambah Sangat sulit).
                  </p>
                </div>

                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-xl bg-brand-navy px-5 py-2.5 text-sm font-bold text-white hover:bg-brand-navy-dark disabled:opacity-60"
                  >
                    <Save className="h-4 w-4 text-brand-green" aria-hidden="true" />
                    <span>{saving ? "Menyimpan..." : "Simpan Pengaturan"}</span>
                  </button>
                </div>
              </form>
            )}

            {/* Tab 3: Warna Pastel */}
            {activeTab === "pastel" && settings && (
              <div
                role="tabpanel"
                id="panel-pastel"
                aria-labelledby="tab-pastel"
                className="space-y-6 max-w-2xl"
              >
                <div className="rounded-xl border border-[#DCE6CF] bg-studio-banner/60 p-4 space-y-3">
                  <div>
                    <h3 className="text-sm font-bold text-brand-ink">
                      Gaya Pewarnaan Ikon saat Pembuatan Soal
                    </h3>
                    <p className="text-xs text-studio-muted mt-0.5">
                      Pilih apakah ikon pada kartu 980×780 mempertahankan warna
                      asli objek Twemoji atau diwarnai ulang ke palet merah 4
                      warna.
                    </p>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleSaveIconColorMode("natural")}
                      className={`rounded-xl border p-3.5 text-left transition-colors ${
                        (settings.gaya_warna_ikon || "natural") === "natural"
                          ? "border-brand-navy bg-white ring-2 ring-brand-navy/20"
                          : "border-[#D8E1D2] bg-white/70 hover:bg-white"
                      }`}
                    >
                      <p className="text-sm font-bold text-brand-ink">
                        Warna Asli Objek (Direkomendasikan)
                      </p>
                      <p className="text-xs text-studio-muted mt-1">
                        Warna asli Twemoji penuh (pisang kuning, daun hijau,
                        apel merah) dengan garis tepi tipis #6B2226.
                      </p>
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleSaveIconColorMode("red_monochrome")}
                      className={`rounded-xl border p-3.5 text-left transition-colors ${
                        settings.gaya_warna_ikon === "red_monochrome"
                          ? "border-brand-navy bg-white ring-2 ring-brand-navy/20"
                          : "border-[#D8E1D2] bg-white/70 hover:bg-white"
                      }`}
                    >
                      <p className="text-sm font-bold text-brand-ink">
                        Gaya Merah 4 Warna (Klasik)
                      </p>
                      <p className="text-xs text-studio-muted mt-1">
                        Palet monokrom putih, merah #D93A3C, merah tua #9C1F26,
                        dan garis tepi #6B2226 di latar krem.
                      </p>
                    </button>
                  </div>
                </div>

                <p className="text-sm text-slate-600">
                  Warna latar kartu soal rebus (bawaan latar krem{" "}
                  <code>#FDE5C9</code>).
                </p>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {settings.warna_pastel.map((hex) => (
                    <div
                      key={hex}
                      className="rounded-xl border border-slate-200 overflow-hidden bg-white shadow-sm"
                    >
                      <div
                        style={{ backgroundColor: hex }}
                        className="h-16 flex items-center justify-center font-bold text-brand-ink text-sm"
                      >
                        SI = GA +
                      </div>
                      <div className="flex items-center justify-between px-3 py-2">
                        <code className="text-xs font-bold text-slate-700">
                          {hex}
                        </code>
                        <button
                          type="button"
                          disabled={saving || settings.warna_pastel.length <= 1}
                          onClick={() =>
                            handleSavePastels(
                              settings.warna_pastel.filter((c) => c !== hex)
                            )
                          }
                          aria-label={`Hapus warna ${hex}`}
                          className="rounded p-1 text-rose-700 hover:bg-rose-50 disabled:opacity-40"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap items-end gap-3 pt-2 border-t border-slate-100">
                  <div>
                    <label
                      htmlFor="picker-pastel"
                      className="block text-xs font-semibold text-slate-700 mb-1"
                    >
                      Tambah Warna Pastel Baru
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        id="picker-pastel"
                        type="color"
                        value={newPastel}
                        onChange={(e) => setNewPastel(e.target.value.toUpperCase())}
                        className="h-10 w-12 rounded-lg border border-slate-300 cursor-pointer"
                      />
                      <input
                        type="text"
                        aria-label="Kode hex warna pastel baru"
                        value={newPastel}
                        onChange={(e) => setNewPastel(e.target.value.toUpperCase())}
                        className="w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
                      />
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => {
                      if (!/^#[0-9A-F]{6}$/.test(newPastel)) {
                        showFeedback("error", "Format warna harus hex 6 digit, misal #FFE8CC.");
                        return;
                      }
                      if (settings.warna_pastel.includes(newPastel)) {
                        showFeedback("error", `Warna ${newPastel} sudah ada dalam daftar.`);
                        return;
                      }
                      handleSavePastels([...settings.warna_pastel, newPastel]);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-brand-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-navy-dark disabled:opacity-60"
                  >
                    <Plus className="h-4 w-4 text-brand-green" aria-hidden="true" />
                    <span>Tambah Warna</span>
                  </button>
                </div>
              </div>
            )}

            {/* Tab 4: Impor Soal Eksisting CSV / puzzles.sql */}
            {activeTab === "impor" && (
              <div
                role="tabpanel"
                id="panel-impor"
                aria-labelledby="tab-impor"
                className="space-y-6"
              >
                <div className="rounded-xl border border-[#DCE6CF] bg-studio-banner/60 p-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-bold text-[#103D34]">
                      Bank Soal Anti-Duplikat Aktif: {existingTotal.toLocaleString("id-ID")} soal
                    </h2>
                    <p className="text-xs text-[#345541] mt-0.5">
                      Sumber tercatat:{" "}
                      {Object.entries(existingSumberCounts)
                        .map(([k, v]) => `${k} (${v.toLocaleString("id-ID")})`)
                        .join(" · ") || "belum ada"}
                      . Seluruh jawaban di daftar ini otomatis diblokir saat AI membuat soal baru maupun saat buat ulang soal.
                    </p>
                  </div>
                  {puzzlesSqlAvailable && (
                    <button
                      type="button"
                      disabled={saving}
                      onClick={handleSyncPuzzlesSql}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#103D34] px-4 py-2 text-xs font-bold text-white hover:bg-[#0B2C25] disabled:opacity-50"
                    >
                      <RefreshCw className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                      <span>Sinkronkan puzzles.sql</span>
                    </button>
                  )}
                </div>

                <form
                  onSubmit={handleImportCsv}
                  className="space-y-4 max-w-2xl rounded-xl border border-slate-200 bg-slate-50 p-5"
                >
                  <h2 className="text-base font-bold text-brand-navy">
                    Impor Bank Soal yang Sudah Ada (SQL / CSV)
                  </h2>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Mendukung langsung berkas dump <code>puzzles.sql</code> maupun
                    CSV (header <code>jawaban</code> / <code>jawaban_utama</code>).
                    Pengecekan duplikat mengabaikan huruf besar/kecil, spasi, dan tanda hubung.
                  </p>

                  <div>
                    <label
                      htmlFor="upload-csv"
                      className="block text-xs font-semibold text-slate-700 mb-1"
                    >
                      Unggah Berkas SQL (puzzles.sql) atau CSV
                    </label>
                    <input
                      id="upload-csv"
                      type="file"
                      accept=".sql,.csv,text/csv,application/sql,text/plain"
                      onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                      className="block w-full text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-navy file:px-3.5 file:py-2 file:text-xs file:font-semibold file:text-white hover:file:bg-brand-navy-dark"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="paste-csv"
                      className="block text-xs font-semibold text-slate-700 mb-1"
                    >
                      Atau Tempel Isi CSV Langsung
                    </label>
                    <textarea
                      id="paste-csv"
                      rows={4}
                      value={csvText}
                      onChange={(e) => setCsvText(e.target.value)}
                      placeholder={"jawaban,paket_id,sumber\nPAGAR MAKAN TANAMAN,1,admin\nNASI JADI BUBUR,1,admin"}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-xl bg-brand-green-dark px-5 py-2.5 text-sm font-bold text-white hover:bg-emerald-800 disabled:opacity-60"
                  >
                    <Upload className="h-4 w-4" aria-hidden="true" />
                    <span>{saving ? "Mengimpor..." : "Impor ke Basis Data"}</span>
                  </button>
                </form>

                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-brand-ink">
                      Daftar Soal Eksisting (menampilkan {existingQuestions.length} dari {existingTotal.toLocaleString("id-ID")})
                    </h3>
                    <input
                      type="search"
                      value={existingSearch}
                      onChange={(e) => handleSearchExisting(e.target.value)}
                      placeholder="Cari jawaban di bank soal puzzles.sql..."
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs w-64"
                    />
                  </div>
                  {existingQuestions.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      Belum ada soal eksisting yang cocok.
                    </p>
                  ) : (
                    <div className="max-h-80 overflow-y-auto rounded-xl border border-slate-200">
                      <table className="min-w-full text-left text-xs">
                        <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 sticky top-0">
                          <tr>
                            <th scope="col" className="px-3 py-2">Jawaban</th>
                            <th scope="col" className="px-3 py-2">Normalisasi</th>
                            <th scope="col" className="px-3 py-2">Sumber</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {existingQuestions.map((q) => (
                            <tr key={q.id}>
                              <td className="px-3 py-2 font-semibold text-brand-ink">
                                {q.jawaban}
                              </td>
                              <td className="px-3 py-2 font-mono text-slate-500">
                                {q.jawaban_norm}
                              </td>
                              <td className="px-3 py-2 text-slate-600">
                                {q.sumber}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
