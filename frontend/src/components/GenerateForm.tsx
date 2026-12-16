"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Clock,
  FileCheck2,
  Layers,
  Loader2,
  Palette,
  RotateCcw,
  Sparkles,
  Swords,
  Trophy,
  Zap,
} from "lucide-react";
import { computeClientComposition } from "@/lib/composition";
import type { ContentModeType, LicenseMeta, PackageItem } from "@/lib/types";

export interface GenerateFormValues {
  paket_id: number;
  tema: string;
  nama_volume: string;
  jenis_konten: ContentModeType;
  kategori_slug: string;
  lisensi_meta: LicenseMeta;
  jumlah: number;
  jumlah_bab: number;
  catatan: string;
  bahasa: string;
  komposisi: Record<string, number>;
  gaya_warna_ikon: "natural" | "red_monochrome";
  gaya_soal: "mixed" | "challenging" | "classic";
}

interface GenerateFormProps {
  packages: PackageItem[];
  submitting: boolean;
  error: string | null;
  onSubmit: (values: GenerateFormValues) => Promise<void>;
}

const LANGUAGE_LABELS: Record<string, string> = {
  id: "Indonesia",
  en: "English",
  min: "Minangkabau",
  mix: "Campuran (EN+ID)",
};

const CONTENT_MODE_OPTIONS: Array<{
  id: ContentModeType;
  label: string;
  shortDesc: string;
  badge: string;
  defaultJumlah: number;
  defaultBab: number;
}> = [
  {
    id: "paket_volume",
    label: "Soal Solo (Volume)",
    shortDesc: "2 Bab × 10 soal (20 soal)",
    badge: "Standar",
    defaultJumlah: 20,
    defaultBab: 2,
  },
  {
    id: "main_langsung",
    label: "Main Langsung",
    shortDesc: "6 kategori resmi CMS Live",
    badge: "Kategori",
    defaultJumlah: 10,
    defaultBab: 1,
  },
  {
    id: "liga_mingguan",
    label: "Liga Mingguan",
    shortDesc: "Tepat 5 soal per edisi",
    badge: "5 Soal",
    defaultJumlah: 5,
    defaultBab: 1,
  },
  {
    id: "soal_arena",
    label: "Soal Arena",
    shortDesc: "Duel 1v1 & Arena Grup",
    badge: "cms_arena",
    defaultJumlah: 10,
    defaultBab: 1,
  },
];

const MAIN_LANGSUNG_CATEGORIES: Array<{
  slug: string;
  label: string;
  hint: string;
}> = [
  { slug: "cities", label: "Tebak Kota", hint: "cities" },
  { slug: "foods", label: "Tebak Makanan", hint: "foods" },
  { slug: "objects", label: "Tebak Benda", hint: "objects" },
  { slug: "expressions", label: "Tebak Ungkapan", hint: "expressions" },
  { slug: "blend", label: "Campuran", hint: "blend" },
  { slug: "culture", label: "Minang", hint: "culture" },
];

const DEFAULT_LICENSE_META: LicenseMeta = {
  jenis_lisensi: "original_inatechno",
  pemilik: "INATECHNO",
  sumber: "AI Editor Studio Main Yuk!",
  url_bukti_lisensi: "",
  atribusi: "Main Yuk by INATECHNO",
};

const AI_PROMPT_PRESETS: Array<{ label: string; text: string }> = [
  {
    label: "Ramah semua umur",
    text: "Gunakan kosakata akrab yang mudah dikenali semua umur.",
  },
  {
    label: "Peribahasa & kiasan",
    text: "Fokus pada peribahasa, idiom, dan ungkapan kiasan populer.",
  },
  {
    label: "Pemula (kata pendek)",
    text: "Utamakan kata-kata pendek dan populer tingkat pemula (A1-A2).",
  },
  {
    label: "Hindari istilah langka",
    text: "Hindari istilah teknis, singkatan, atau kata yang jarang dipakai.",
  },
  {
    label: "Level Sulit lebih menantang",
    text: "Buat frasa level Sulit lebih mengecoh namun tetap masuk akal.",
  },
  {
    label: "Nuansa lucu & ringan",
    text: "Gunakan frasa sehari-hari yang ringan, ceria, dan menghibur.",
  },
];

const GENERATE_STAGES = [
  "Meminta & menyaring kandidat jawaban AI",
  "Menyusun sel rebus 3–4 kotak & cek batas huruf",
  "Menulis petunjuk, deskripsi netral & validasi 7 aturan",
  "Merender gambar kartu PNG 980×780",
];

function formatElapsed(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function GenerateForm({
  packages,
  submitting,
  error,
  onSubmit,
}: GenerateFormProps) {
  const [filterBahasa, setFilterBahasa] = useState<string>("semua");
  const [jenisKonten, setJenisKonten] = useState<ContentModeType>("paket_volume");
  const [kategoriSlug, setKategoriSlug] = useState<string>("");
  const [lisensiMeta, setLisensiMeta] = useState<LicenseMeta>(DEFAULT_LICENSE_META);
  const [selectedPkgId, setSelectedPkgId] = useState<number>(
    packages[0]?.id ?? 0
  );
  const [namaVolume, setNamaVolume] = useState(
    packages[0]?.next_volume || "Vol. 1"
  );
  const [tema, setTema] = useState("");
  const [jumlahBab, setJumlahBab] = useState<number>(2);
  const [jumlah, setJumlah] = useState<number>(
    (packages[0]?.jumlah_soal ?? 10) * 2
  );
  const [catatan, setCatatan] = useState("");
  const [bahasa, setBahasa] = useState<string>(
    packages[0]?.bahasa_konten ?? "id"
  );
  const [gayaWarnaIkon, setGayaWarnaIkon] = useState<
    "natural" | "red_monochrome"
  >("natural");
  const [gayaSoal, setGayaSoal] = useState<"mixed" | "challenging" | "classic">(
    "mixed"
  );
  const [elapsedSec, setElapsedSec] = useState(0);
  const [komposisi, setKomposisi] = useState<Record<string, number>>(() =>
    packages[0]
      ? computeClientComposition(
          (packages[0].jumlah_soal ?? 10) * 2,
          packages[0].komposisi,
          packages[0].kesulitan_diizinkan
        )
      : { Mudah: 8, Sedang: 8, Sulit: 4 }
  );
  const [validationError, setValidationError] = useState<string | null>(null);

  // Timer real-time saat proses generate berjalan
  useEffect(() => {
    if (!submitting) {
      setElapsedSec(0);
      return;
    }
    setElapsedSec(0);
    const timer = window.setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [submitting]);

  const filteredPackages = useMemo(() => {
    if (filterBahasa === "semua") return packages;
    return packages.filter((p) => p.bahasa_konten === filterBahasa);
  }, [packages, filterBahasa]);

  const selectedPkg = useMemo(
    () =>
      filteredPackages.find((p) => p.id === selectedPkgId) ||
      filteredPackages[0] ||
      null,
    [filteredPackages, selectedPkgId]
  );

  // Sinkronisasi saat daftar paket atau filter bahasa berubah
  useEffect(() => {
    if (
      filteredPackages.length > 0 &&
      !filteredPackages.some((p) => p.id === selectedPkgId)
    ) {
      const first = filteredPackages[0];
      const nextTotal = (first.jumlah_soal || 10) * jumlahBab;
      setSelectedPkgId(first.id);
      setBahasa(first.bahasa_konten);
      setNamaVolume(first.next_volume || "Vol. 1");
      setJumlah(nextTotal);
      setKomposisi(
        computeClientComposition(
          nextTotal,
          first.komposisi,
          first.kesulitan_diizinkan
        )
      );
    }
  }, [filteredPackages, selectedPkgId, jumlahBab]);

  function handleContentModeChange(nextMode: ContentModeType) {
    setJenisKonten(nextMode);
    const cfg = CONTENT_MODE_OPTIONS.find((m) => m.id === nextMode);
    const nextBab = cfg?.defaultBab ?? 1;
    const perBab = selectedPkg?.jumlah_soal || 10;
    const nextTotal =
      nextMode === "paket_volume"
        ? Math.min(50, perBab * nextBab)
        : cfg?.defaultJumlah ?? 10;

    setJumlahBab(nextBab);
    setJumlah(nextTotal);
    if (nextMode === "main_langsung") {
      setKategoriSlug((prev) => prev || "foods");
    } else {
      setKategoriSlug("");
    }
    if (selectedPkg) {
      setKomposisi(
        computeClientComposition(
          nextTotal,
          selectedPkg.komposisi,
          selectedPkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleCategorySelect(slug: string) {
    setKategoriSlug(slug);
    if (slug === "culture") {
      setBahasa("min");
    } else if (bahasa === "min") {
      setBahasa("id");
    }
  }

  function handlePackageChange(nextId: number) {
    setSelectedPkgId(nextId);
    const pkg = packages.find((p) => p.id === nextId);
    if (pkg) {
      const nextTotal = (pkg.jumlah_soal || 10) * jumlahBab;
      setJumlah(nextTotal);
      setBahasa(pkg.bahasa_konten);
      setNamaVolume(pkg.next_volume || "Vol. 1");
      setKomposisi(
        computeClientComposition(
          nextTotal,
          pkg.komposisi,
          pkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleTogglePresetPrompt(promptText: string) {
    setCatatan((prev) => {
      const trimmed = prev.trim();
      if (trimmed.includes(promptText)) {
        return trimmed
          .replace(promptText, "")
          .replace(/\s{2,}/g, " ")
          .trim();
      }
      return trimmed ? `${trimmed} ${promptText}` : promptText;
    });
  }

  function handleBabChange(nextBab: number) {
    const safeBab = Math.max(1, Math.min(5, nextBab || 1));
    setJumlahBab(safeBab);
    const perBab = selectedPkg?.jumlah_soal || 10;
    const nextTotal = Math.min(50, perBab * safeBab);
    setJumlah(nextTotal);
    if (selectedPkg) {
      setKomposisi(
        computeClientComposition(
          nextTotal,
          selectedPkg.komposisi,
          selectedPkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleJumlahChange(nextJumlah: number) {
    const safe = Number.isNaN(nextJumlah)
      ? 1
      : Math.max(1, Math.min(50, nextJumlah));
    setJumlah(safe);
    if (selectedPkg) {
      setKomposisi(
        computeClientComposition(
          safe,
          selectedPkg.komposisi,
          selectedPkg.kesulitan_diizinkan
        )
      );
    }
  }

  function handleResetComposition() {
    if (!selectedPkg) return;
    setKomposisi(
      computeClientComposition(
        jumlah,
        selectedPkg.komposisi,
        selectedPkg.kesulitan_diizinkan
      )
    );
  }

  const totalKomposisi = Object.values(komposisi).reduce(
    (sum, n) => sum + Math.max(0, Number(n || 0)),
    0
  );
  const compositionMismatch = totalKomposisi !== jumlah;

  async function handleFormSubmit(e: React.FormEvent) {
    e.preventDefault();
    setValidationError(null);

    if (!selectedPkg) {
      setValidationError("Silakan pilih paket terlebih dahulu.");
      return;
    }
    if (compositionMismatch) {
      setValidationError(
        `Total komposisi kesulitan (${totalKomposisi}) harus sama dengan jumlah soal (${jumlah}).`
      );
      return;
    }

    await onSubmit({
      paket_id: selectedPkg.id,
      tema:
        tema.trim() ||
        (jenisKonten === "main_langsung" && kategoriSlug
          ? MAIN_LANGSUNG_CATEGORIES.find((c) => c.slug === kategoriSlug)?.label ||
            selectedPkg.nama
          : selectedPkg.nama),
      nama_volume: namaVolume.trim() || selectedPkg.next_volume || "Vol. 1",
      jenis_konten: jenisKonten,
      kategori_slug: jenisKonten === "main_langsung" ? kategoriSlug || "blend" : "",
      lisensi_meta: lisensiMeta,
      jumlah,
      jumlah_bab: jumlahBab,
      catatan: catatan.trim(),
      bahasa,
      komposisi,
      gaya_warna_ikon: gayaWarnaIkon,
      gaya_soal: gayaSoal,
    });
  }

  const combinedError = validationError || error;
  const estMinSec = Math.max(8, Math.round(jumlah * 0.8));
  const estMaxSec = Math.max(18, Math.round(jumlah * 1.8));
  const activeStageIdx =
    elapsedSec < 4 ? 0 : elapsedSec < 10 ? 1 : elapsedSec < 18 ? 2 : 3;
  const progressPct = submitting
    ? Math.min(94, Math.max(8, Math.round((elapsedSec / Math.max(estMaxSec, 15)) * 100)))
    : 0;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Form kiri */}
      <form
        onSubmit={handleFormSubmit}
        className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
        aria-busy={submitting}
      >
        <div>
          <h1 className="text-xl font-bold text-brand-navy">
            Atur Ketentuan Pembuatan Soal
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Standar 1 Volume terdiri dari <strong>2 Bab × 10 soal = 20 soal</strong>{" "}
            (masing-masing bab: 4 Mudah, 4 Sedang, 2 Sulit).
          </p>
        </div>

        {combinedError && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
          >
            <AlertCircle
              className="h-5 w-5 shrink-0 mt-0.5 text-rose-700"
              aria-hidden="true"
            />
            <span>{combinedError}</span>
          </div>
        )}

        {/* Pilihan 4 Jenis Target Konten Main Yuk! Live */}
        <fieldset className="space-y-2.5">
          <legend className="text-sm font-semibold text-brand-ink">
            Target Konten Main Yuk! Live
          </legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {CONTENT_MODE_OPTIONS.map((mode) => {
              const active = jenisKonten === mode.id;
              const IconComp =
                mode.id === "paket_volume"
                  ? Layers
                  : mode.id === "main_langsung"
                    ? Zap
                    : mode.id === "liga_mingguan"
                      ? Trophy
                      : Swords;
              return (
                <button
                  key={mode.id}
                  type="button"
                  disabled={submitting}
                  onClick={() => handleContentModeChange(mode.id)}
                  aria-pressed={active}
                  className={`text-left rounded-xl border px-3.5 py-2.5 transition-colors ${
                    active
                      ? "border-[#103D34] bg-[#F1F7EC] ring-1 ring-[#103D34]"
                      : "border-slate-200 bg-white hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-brand-ink">
                      <IconComp
                        className={`h-3.5 w-3.5 ${
                          active ? "text-[#103D34]" : "text-slate-500"
                        }`}
                        aria-hidden="true"
                      />
                      <span>{mode.label}</span>
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        active
                          ? "bg-[#103D34] text-studio-lime"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {mode.badge}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1">
                    {mode.shortDesc}
                  </p>
                </button>
              );
            })}
          </div>

          {jenisKonten === "main_langsung" && (
            <div className="rounded-xl border border-[#DCE6CF] bg-[#F7FAF3] p-3 space-y-2">
              <p className="text-xs font-bold text-[#103D34]">
                Pilih Kategori Resmi Main Langsung (6 Kategori CMS Live)
              </p>
              <div className="flex flex-wrap gap-1.5">
                {MAIN_LANGSUNG_CATEGORIES.map((cat) => {
                  const selected = kategoriSlug === cat.slug;
                  return (
                    <button
                      key={cat.slug}
                      type="button"
                      disabled={submitting}
                      onClick={() => handleCategorySelect(cat.slug)}
                      className={`rounded-lg px-2.5 py-1.5 text-xs font-semibold border transition-colors ${
                        selected
                          ? "bg-[#103D34] text-white border-[#103D34]"
                          : "bg-white text-brand-ink border-[#D8E1D2] hover:bg-studio-banner"
                      }`}
                    >
                      {cat.label}{" "}
                      <span
                        className={`text-[10px] font-mono ${
                          selected ? "text-studio-lime" : "text-slate-400"
                        }`}
                      >
                        ({cat.hint})
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </fieldset>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="filter-bahasa"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Bahasa
            </label>
            <select
              id="filter-bahasa"
              value={filterBahasa}
              onChange={(e) => setFilterBahasa(e.target.value)}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium text-brand-ink"
            >
              <option value="semua">Semua bahasa ({packages.length} paket)</option>
              <option value="id">Indonesia</option>
              <option value="en">English</option>
              <option value="min">Minangkabau</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="input-volume"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Nama / Nomor Volume
            </label>
            <input
              id="input-volume"
              type="text"
              value={namaVolume}
              onChange={(e) => setNamaVolume(e.target.value)}
              disabled={submitting}
              placeholder={selectedPkg?.next_volume || "Vol. 1"}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
            />
            {selectedPkg && (selectedPkg.latest_volume ?? 0) > 0 && (
              <p className="mt-1 text-[11px] text-studio-muted">
                Otomatis lanjut dari Vol. {selectedPkg.latest_volume} yang sudah
                ada → <strong>{selectedPkg.next_volume}</strong>
              </p>
            )}
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="select-paket"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Pilih Seri Paket
            </label>
            <select
              id="select-paket"
              value={selectedPkg?.id ?? ""}
              onChange={(e) => handlePackageChange(Number(e.target.value))}
              disabled={submitting || filteredPackages.length === 0}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-medium text-brand-ink"
            >
              {filteredPackages.map((pkg) => (
                <option key={pkg.id} value={pkg.id}>
                  {pkg.nama} (
                  {LANGUAGE_LABELS[pkg.bahasa_konten] || pkg.bahasa_konten})
                  {pkg.next_volume ? ` · lanjut ${pkg.next_volume}` : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <label
                htmlFor="input-tema"
                className="block text-sm font-semibold text-brand-ink"
              >
                Tema Soal
              </label>
              <span className="text-xs text-studio-muted">
                Opsional · kosong = pakai nama paket
              </span>
            </div>
            <input
              id="input-tema"
              type="text"
              value={tema}
              onChange={(e) => setTema(e.target.value)}
              disabled={submitting}
              placeholder={
                selectedPkg
                  ? `Opsional (bawaan: ${selectedPkg.nama})`
                  : "Contoh: Hewan Laut, Jajanan Pasar, Peribahasa Populer"
              }
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="select-bab"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Jumlah Bab per Volume
            </label>
            <select
              id="select-bab"
              value={jumlahBab}
              onChange={(e) => handleBabChange(Number(e.target.value))}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold"
            >
              <option value={2}>2 Bab (1 Volume = 20 soal)</option>
              <option value={1}>1 Bab (10 soal)</option>
              <option value={3}>3 Bab (30 soal)</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="input-jumlah"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Total Jumlah Soal
            </label>
            <input
              id="input-jumlah"
              type="number"
              min={1}
              max={50}
              value={jumlah}
              onChange={(e) => handleJumlahChange(Number(e.target.value))}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
              required
            />
          </div>

          <div>
            <label
              htmlFor="select-bahasa"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Bahasa &amp; Mode Gambar Soal
            </label>
            <select
              id="select-bahasa"
              value={bahasa}
              onChange={(e) => setBahasa(e.target.value)}
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"
            >
              <option value="id">Indonesia (Rebus Ikon Indonesia)</option>
              <option value="mix">
                Campuran (Ikon EN + ID → Jawaban Indonesia)
              </option>
              <option value="en">English (Rebus Ikon English Otomatis)</option>
              <option value="min">
                Minangkabau (Kata &amp; Ungkapan Sehari-hari)
              </option>
            </select>
          </div>

          <div>
            <label
              htmlFor="select-warna-ikon"
              className="flex items-center gap-1.5 text-sm font-semibold text-brand-ink mb-1.5"
            >
              <Palette className="h-3.5 w-3.5 text-studio-muted" aria-hidden="true" />
              <span>Pewarnaan Ikon</span>
            </label>
            <select
              id="select-warna-ikon"
              value={gayaWarnaIkon}
              onChange={(e) =>
                setGayaWarnaIkon(
                  e.target.value === "red_monochrome"
                    ? "red_monochrome"
                    : "natural"
                )
              }
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"
            >
              <option value="natural">
                Warna Asli Objek (Twemoji + garis tepi)
              </option>
              <option value="red_monochrome">
                Gaya Merah 4 Warna (monokrom klasik)
              </option>
            </select>
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="select-gaya-soal"
              className="block text-sm font-semibold text-brand-ink mb-1.5"
            >
              Gaya Soal Rebus
            </label>
            <select
              id="select-gaya-soal"
              value={gayaSoal}
              onChange={(e) =>
                setGayaSoal(
                  e.target.value === "challenging" || e.target.value === "classic"
                    ? e.target.value
                    : "mixed"
                )
              }
              disabled={submitting}
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"
            >
              <option value="mixed">
                Campuran Menantang (Klasik 2×2 + Balon &ldquo;_ _ ❌&rdquo; &amp; &ldquo;❌B = H&rdquo;)
              </option>
              <option value="challenging">
                Fokus Menantang (3 Ikon · Balon &ldquo;_ _ ❌&rdquo; &amp; &ldquo;❌B = H&rdquo;)
              </option>
              <option value="classic">
                Klasik 2×2 (Ikon + Sel Huruf Bergantian)
              </option>
            </select>
          </div>
        </div>

        {/* Komposisi kesulitan yang bisa diubah */}
        <fieldset className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <legend className="text-sm font-semibold text-brand-navy">
              Komposisi Kesulitan Total ({jumlahBab} bab, bisa diubah)
            </legend>
            <button
              type="button"
              onClick={handleResetComposition}
              disabled={submitting}
              className="inline-flex items-center gap-1 text-xs font-semibold text-brand-navy hover:underline"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Hitung ulang dari paket</span>
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {Object.entries(komposisi).map(([level, count]) => (
              <div key={level}>
                <label
                  htmlFor={`komp-${level}`}
                  className="block text-xs font-semibold text-slate-700 mb-1"
                >
                  {level}
                </label>
                <input
                  id={`komp-${level}`}
                  type="number"
                  min={0}
                  max={50}
                  value={count}
                  disabled={submitting}
                  onChange={(e) =>
                    setKomposisi((prev) => ({
                      ...prev,
                      [level]: Math.max(0, Number(e.target.value) || 0),
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold"
                />
              </div>
            ))}
          </div>

          <p
            aria-live="polite"
            className={`text-xs font-medium ${
              compositionMismatch ? "text-rose-700" : "text-emerald-800"
            }`}
          >
            Total komposisi: <strong>{totalKomposisi}</strong> dari{" "}
            <strong>{jumlah}</strong> soal
            {compositionMismatch
              ? " — sesuaikan agar sama dengan jumlah soal."
              : jumlahBab > 1
                ? ` — dibagi merata ke ${jumlahBab} bab (tiap bab 4 Mudah / 4 Sedang / 2 Sulit).`
                : " — sesuai."}
          </p>
        </fieldset>

        <div className="space-y-2">
          <label
            htmlFor="input-catatan"
            className="block text-sm font-semibold text-brand-ink"
          >
            Catatan untuk AI (opsional)
          </label>
          <div
            className="flex flex-wrap gap-1.5"
            aria-label="Pilihan cepat prompt AI"
          >
            {AI_PROMPT_PRESETS.map((preset) => {
              const active = catatan.includes(preset.text);
              return (
                <button
                  key={preset.label}
                  type="button"
                  disabled={submitting}
                  onClick={() => handleTogglePresetPrompt(preset.text)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold border transition-colors ${
                    active
                      ? "bg-brand-navy text-white border-brand-navy"
                      : "bg-studio-bg text-brand-ink border-[#D8E1D2] hover:bg-studio-banner"
                  }`}
                >
                  {active ? "✓ " : "+ "}
                  {preset.label}
                </button>
              );
            })}
          </div>
          <textarea
            id="input-catatan"
            rows={3}
            value={catatan}
            onChange={(e) => setCatatan(e.target.value)}
            disabled={submitting}
            placeholder="Klik opsi prompt di atas atau tulis arahan khusus Anda untuk AI..."
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        {/* Metadata Hak Gambar & Lisensi (CMS Live: Soal dari gambar & Impor soal) */}
        <details className="rounded-xl border border-[#DCE6CF] bg-[#F8FBF4] px-4 py-3">
          <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-xs font-bold text-[#103D34]">
            <span className="inline-flex items-center gap-1.5">
              <FileCheck2 className="h-4 w-4 text-[#24694F]" aria-hidden="true" />
              <span>
                Hak Gambar &amp; Lisensi CMS Live ({lisensiMeta.jenis_lisensi} ·{" "}
                {lisensiMeta.pemilik})
              </span>
            </span>
            <span className="text-[11px] font-medium text-studio-muted">
              Ubah metadata
            </span>
          </summary>
          <div className="mt-3 pt-3 border-t border-[#DCE6CF] grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label
                htmlFor="license-jenis"
                className="block font-semibold text-slate-700 mb-1"
              >
                Jenis Lisensi
              </label>
              <select
                id="license-jenis"
                value={lisensiMeta.jenis_lisensi}
                disabled={submitting}
                onChange={(e) =>
                  setLisensiMeta((prev) => ({
                    ...prev,
                    jenis_lisensi: e.target.value,
                  }))
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="original_inatechno">Karya orisinal INATECHNO</option>
                <option value="cc_by_4">CC BY 4.0 (Atribusi)</option>
                <option value="public_domain">Domain Publik (CC0)</option>
                <option value="licensed_external">Berlisensi Eksternal</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="license-pemilik"
                className="block font-semibold text-slate-700 mb-1"
              >
                Pemilik / Pembuat
              </label>
              <input
                id="license-pemilik"
                type="text"
                value={lisensiMeta.pemilik}
                disabled={submitting}
                onChange={(e) =>
                  setLisensiMeta((prev) => ({ ...prev, pemilik: e.target.value }))
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div>
              <label
                htmlFor="license-sumber"
                className="block font-semibold text-slate-700 mb-1"
              >
                Sumber Gambar / Provenance
              </label>
              <input
                id="license-sumber"
                type="text"
                value={lisensiMeta.sumber}
                disabled={submitting}
                onChange={(e) =>
                  setLisensiMeta((prev) => ({ ...prev, sumber: e.target.value }))
                }
                placeholder="Catatan sumber karya sendiri atau URL HTTPS"
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div>
              <label
                htmlFor="license-url"
                className="block font-semibold text-slate-700 mb-1"
              >
                URL Bukti Lisensi (opsional)
              </label>
              <input
                id="license-url"
                type="url"
                value={lisensiMeta.url_bukti_lisensi}
                disabled={submitting}
                onChange={(e) =>
                  setLisensiMeta((prev) => ({
                    ...prev,
                    url_bukti_lisensi: e.target.value,
                  }))
                }
                placeholder="https://..."
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div className="sm:col-span-2">
              <label
                htmlFor="license-atribusi"
                className="block font-semibold text-slate-700 mb-1"
              >
                Atribusi
              </label>
              <input
                id="license-atribusi"
                type="text"
                value={lisensiMeta.atribusi}
                disabled={submitting}
                onChange={(e) =>
                  setLisensiMeta((prev) => ({ ...prev, atribusi: e.target.value }))
                }
                placeholder="Main Yuk by INATECHNO / Twemoji CC BY 4.0"
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>
          </div>
        </details>

        {/* Panel loading dengan penghitung waktu & tahapan progres */}
        {submitting && (
          <div
            role="status"
            aria-live="polite"
            className="rounded-2xl border border-[#DCE6CF] bg-studio-banner p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-brand-ink">
                <Loader2
                  className="h-4 w-4 animate-spin text-studio-terracotta"
                  aria-hidden="true"
                />
                <span>Sedang membuat {jumlah} draf soal...</span>
              </div>
              <div className="inline-flex items-center gap-2 rounded-lg bg-white border border-[#DCE6CF] px-2.5 py-1 text-xs font-semibold text-brand-ink">
                <Clock className="h-3.5 w-3.5 text-studio-terracotta" aria-hidden="true" />
                <span>Waktu berjalan: {formatElapsed(elapsedSec)}</span>
                <span className="text-studio-muted font-normal">
                  · Est. ±{estMinSec}–{estMaxSec} dtk
                </span>
              </div>
            </div>

            <div className="h-2 w-full rounded-full bg-white overflow-hidden border border-[#DCE6CF]">
              <div
                className="h-full bg-studio-terracotta transition-all duration-500 rounded-full"
                style={{ width: `${progressPct}%` }}
              />
            </div>

            <ul className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
              {GENERATE_STAGES.map((stage, idx) => {
                const done = idx < activeStageIdx;
                const current = idx === activeStageIdx;
                return (
                  <li
                    key={stage}
                    className={`flex items-center gap-1.5 ${
                      done
                        ? "text-[#24694F] font-semibold"
                        : current
                          ? "text-brand-ink font-bold"
                          : "text-studio-muted"
                    }`}
                  >
                    {done ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    ) : current ? (
                      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-studio-terracotta" aria-hidden="true" />
                    ) : (
                      <span className="inline-block h-3.5 w-3.5 text-center">○</span>
                    )}
                    <span>{stage}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        <div className="pt-1 flex items-center justify-end">
          <button
            type="submit"
            disabled={submitting || !selectedPkg}
            className="min-h-[44px] inline-flex items-center justify-center gap-2 rounded-[10px] bg-studio-terracotta px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-studio-terracotta-dark disabled:opacity-60 transition-colors"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>
                  Memproses ({formatElapsed(elapsedSec)})...
                </span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 text-studio-lime" aria-hidden="true" />
                <span>Generate Soal ({jumlah} Soal)</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* Panel kanan: Ketentuan Paket */}
      <aside
        aria-label="Ketentuan paket terpilih"
        className="lg:col-span-5 rounded-2xl border border-brand-navy/20 bg-white p-6 shadow-sm space-y-4"
      >
        <div className="flex items-center gap-2.5 text-brand-navy border-b border-slate-100 pb-3">
          <BookOpen className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-base font-bold">Ketentuan Paket</h2>
        </div>

        {selectedPkg ? (
          <dl className="space-y-3 text-sm">
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Seri Paket</dt>
              <dd className="font-bold text-brand-ink text-right">
                {selectedPkg.nama}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Struktur Volume</dt>
              <dd className="font-semibold text-brand-ink">
                {jumlahBab} bab × {selectedPkg.jumlah_soal} soal
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Batas Maksimal Huruf</dt>
              <dd className="font-bold text-brand-navy">
                ≤ {selectedPkg.batas_huruf} huruf
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Rentang Jumlah Kata</dt>
              <dd className="font-semibold text-brand-ink">
                {selectedPkg.kata_min} sampai {selectedPkg.kata_maks} kata
              </dd>
            </div>
            <div className="flex items-center justify-between gap-2 py-1 border-b border-slate-100">
              <dt className="text-slate-600">Bahasa Konten</dt>
              <dd className="font-semibold text-brand-ink">
                {LANGUAGE_LABELS[selectedPkg.bahasa_konten] ||
                  selectedPkg.bahasa_konten}
              </dd>
            </div>
            <div className="py-1 border-b border-slate-100">
              <dt className="text-slate-600 mb-1.5">Komposisi Baku per Bab</dt>
              <dd className="flex flex-wrap gap-2">
                {Object.entries(selectedPkg.komposisi).map(([lvl, cnt]) => (
                  <span
                    key={lvl}
                    className="rounded-lg bg-brand-navy-light px-2.5 py-1 text-xs font-semibold text-brand-navy"
                  >
                    {lvl}: {cnt}
                  </span>
                ))}
              </dd>
            </div>
            <div className="py-1">
              <dt className="text-slate-600 mb-1.5">
                Tingkat Kesulitan Diizinkan
              </dt>
              <dd className="flex flex-wrap gap-1.5">
                {selectedPkg.kesulitan_diizinkan.map((lvl) => (
                  <span
                    key={lvl}
                    className="rounded-full bg-brand-green-light border border-emerald-200 px-2.5 py-0.5 text-xs font-semibold text-brand-green-dark"
                  >
                    {lvl}
                  </span>
                ))}
              </dd>
            </div>
          </dl>
        ) : (
          <p className="text-sm text-slate-500">Memuat data paket...</p>
        )}

        <div className="rounded-xl bg-brand-navy-light/70 p-3.5 text-xs text-brand-navy space-y-1">
          <p className="font-bold">Aturan Volume &amp; Sisa Otomatis</p>
          <p className="leading-relaxed">
            Setiap bab berisi 10 soal (4 Mudah, 4 Sedang, 2 Sulit). Untuk 1
            Volume (2 bab = 20 soal), kesulitan dipetakan otomatis per bab. Bila
            ada sisa di bawah 10, diisi berurutan: Mudah, lalu Sedang, lalu
            Sulit.
          </p>
        </div>
      </aside>
    </div>
  );
}
