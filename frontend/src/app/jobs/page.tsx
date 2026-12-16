"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRight,
  Calendar,
  CheckCircle2,
  FileCheck2,
  FolderKanban,
  Layers,
  PlusCircle,
  Search,
  Swords,
  Trophy,
  Zap,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ApiError, fetchJobs } from "@/lib/api";
import type { GenerationJob } from "@/lib/types";

const CONTENT_TABS = [
  {
    id: "semua",
    label: "Semua Hasil",
    desc: "Seluruh batch soal yang pernah digenerate.",
    icon: FolderKanban,
  },
  {
    id: "paket_volume",
    label: "Soal Solo (Volume)",
    desc: "Paket volume 2 Bab × 10 soal, dikelompokkan rapi per Seri Paket.",
    icon: Layers,
  },
  {
    id: "main_langsung",
    label: "Main Langsung",
    desc: "Soal cepat per 6 kategori resmi CMS Live (Kota, Makanan, Benda, Ungkapan, Campuran, Minang).",
    icon: Zap,
  },
  {
    id: "liga_mingguan",
    label: "Liga Mingguan",
    desc: "Edisi papan peringkat mingguan (5 soal per edisi).",
    icon: Trophy,
  },
  {
    id: "soal_arena",
    label: "Soal Arena",
    desc: "Pool soal cepat untuk Duel 1v1 & Arena Grup (cms_arena/...).",
    icon: Swords,
  },
] as const;

const MAIN_LANGSUNG_CATEGORIES = [
  { slug: "cities", label: "Tebak Kota" },
  { slug: "foods", label: "Tebak Makanan" },
  { slug: "objects", label: "Tebak Benda" },
  { slug: "expressions", label: "Tebak Ungkapan" },
  { slug: "blend", label: "Campuran" },
  { slug: "culture", label: "Minang" },
];

const CATEGORY_LABEL_MAP: Record<string, string> = Object.fromEntries(
  MAIN_LANGSUNG_CATEGORIES.map((c) => [c.slug, c.label])
);

const LANGUAGE_LABELS: Record<string, string> = {
  id: "Indonesia",
  en: "English",
  min: "Minangkabau",
  mix: "Campuran",
};

function getJenisBadge(jenis?: string, kategoriSlug?: string) {
  const key = (jenis || "paket_volume").toLowerCase();
  if (key === "main_langsung") {
    const catLabel = kategoriSlug
      ? CATEGORY_LABEL_MAP[kategoriSlug] || kategoriSlug
      : "";
    return {
      text: catLabel ? `Main Langsung · ${catLabel}` : "Main Langsung",
      className: "bg-amber-50 text-amber-900 border-amber-200",
    };
  }
  if (key === "liga_mingguan") {
    return {
      text: "Liga Mingguan",
      className: "bg-purple-50 text-purple-900 border-purple-200",
    };
  }
  if (key === "soal_arena") {
    return {
      text: "Soal Arena",
      className: "bg-rose-50 text-rose-900 border-rose-200",
    };
  }
  return {
    text: "Soal Solo",
    className: "bg-[#EAF4DC] text-[#103D34] border-[#C8DFA8]",
  };
}

function formatDateShort(iso?: string | null): string {
  if (!iso) return "";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  return dt.toLocaleDateString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function JobCard({ job }: { job: GenerationJob }) {
  const badge = getJenisBadge(job.jenis_konten, job.kategori_slug);
  const total = job.jumlah_draf ?? job.jumlah ?? 0;
  const approved = job.jumlah_disetujui ?? 0;
  const allApproved = total > 0 && approved >= total;
  const pct = total > 0 ? Math.min(100, Math.round((approved / total) * 100)) : 0;

  return (
    <Link
      href={`/jobs/${job.id}`}
      className="group rounded-2xl border border-[#DCE6CF] bg-white p-5 shadow-sm hover:border-[#103D34] hover:shadow-md transition-all flex flex-col justify-between gap-3.5"
    >
      <div className="space-y-2 min-w-0">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${badge.className}`}
          >
            {badge.text}
          </span>
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-700">
            Job #{job.id}
          </span>
          {job.nama_volume && (
            <span className="rounded-md bg-[#103D34] text-studio-lime px-2 py-0.5 text-[11px] font-bold">
              {job.nama_volume}
            </span>
          )}
          <span className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-600">
            {LANGUAGE_LABELS[job.bahasa] || job.bahasa.toUpperCase()}
          </span>
        </div>

        <div>
          <h3 className="text-base font-bold text-brand-ink group-hover:text-[#103D34] truncate">
            {job.tema}
          </h3>
          <p className="text-xs text-slate-600 mt-0.5 truncate">
            {job.paket_nama || `Paket #${job.paket_id}`} · {job.jumlah_bab || 1}{" "}
            Bab · {total} soal
          </p>
        </div>
      </div>

      <div className="space-y-2 pt-2 border-t border-slate-100">
        <div className="flex items-center justify-between gap-2 text-xs">
          <span
            className={`inline-flex items-center gap-1 font-semibold ${
              allApproved ? "text-[#24694F]" : "text-slate-700"
            }`}
          >
            <CheckCircle2
              className={`h-3.5 w-3.5 ${
                allApproved ? "text-[#24694F]" : "text-slate-400"
              }`}
              aria-hidden="true"
            />
            <span>
              Disetujui: <strong>{approved}</strong> / {total}
            </span>
          </span>
          <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
            <Calendar className="h-3 w-3" aria-hidden="true" />
            <span>{formatDateShort(job.dibuat_pada)}</span>
          </span>
        </div>

        <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${
              allApproved ? "bg-[#24694F]" : "bg-studio-terracotta"
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>

        <div className="flex items-center justify-end pt-0.5">
          <span className="inline-flex items-center gap-1 text-xs font-bold text-[#103D34] group-hover:translate-x-0.5 transition-transform">
            <span>Periksa Draf</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        </div>
      </div>
    </Link>
  );
}

function JobsCollectionContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const activeJenis = (searchParams.get("jenis") || "semua").trim().toLowerCase();
  const activeKategori = (searchParams.get("kategori") || "semua")
    .trim()
    .toLowerCase();

  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [countsByJenis, setCountsByJenis] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [bahasaFilter, setBahasaFilter] = useState("semua");
  const [paketFilter, setPaketFilter] = useState("semua");
  const [groupByPackage, setGroupByPackage] = useState(true);

  useEffect(() => {
    let active = true;
    fetchJobs()
      .then((res) => {
        if (!active) return;
        setJobs(res.jobs || []);
        if (res.counts_by_jenis) {
          setCountsByJenis(res.counts_by_jenis);
        }
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError ? err.message : "Gagal memuat daftar hasil generate."
        );
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  function navigateTab(nextJenis: string, nextKategori = "semua") {
    const params = new URLSearchParams();
    if (nextJenis && nextJenis !== "semua") {
      params.set("jenis", nextJenis);
    }
    if (nextJenis === "main_langsung" && nextKategori && nextKategori !== "semua") {
      params.set("kategori", nextKategori);
    }
    const qs = params.toString();
    router.push(qs ? `/jobs?${qs}` : "/jobs");
  }

  const computedCounts = useMemo(() => {
    const map: Record<string, number> = {
      semua: jobs.length,
      paket_volume: 0,
      main_langsung: 0,
      liga_mingguan: 0,
      soal_arena: 0,
      ...countsByJenis,
    };
    if (Object.keys(countsByJenis).length === 0) {
      for (const j of jobs) {
        const k = (j.jenis_konten || "paket_volume").toLowerCase();
        map[k] = (map[k] || 0) + 1;
      }
    }
    map.semua = jobs.length;
    return map;
  }, [jobs, countsByJenis]);

  const categoryCounts = useMemo(() => {
    const map: Record<string, number> = {};
    for (const j of jobs) {
      if ((j.jenis_konten || "paket_volume").toLowerCase() === "main_langsung") {
        const slug = (j.kategori_slug || "blend").toLowerCase();
        map[slug] = (map[slug] || 0) + 1;
      }
    }
    return map;
  }, [jobs]);

  const availablePackages = useMemo(() => {
    const map = new Map<number, string>();
    for (const j of jobs) {
      if (j.paket_id && j.paket_nama) {
        map.set(j.paket_id, j.paket_nama);
      }
    }
    return Array.from(map.entries()).sort((a, b) => a[1].localeCompare(b[1]));
  }, [jobs]);

  const filteredJobs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return jobs.filter((j) => {
      const jk = (j.jenis_konten || "paket_volume").toLowerCase();
      if (activeJenis !== "semua" && jk !== activeJenis) return false;
      if (
        activeJenis === "main_langsung" &&
        activeKategori !== "semua" &&
        (j.kategori_slug || "").toLowerCase() !== activeKategori
      ) {
        return false;
      }
      if (bahasaFilter !== "semua" && (j.bahasa || "id").toLowerCase() !== bahasaFilter) {
        return false;
      }
      if (paketFilter !== "semua" && String(j.paket_id) !== paketFilter) {
        return false;
      }
      if (q) {
        const hay = [
          `#${j.id}`,
          j.tema,
          j.nama_volume || "",
          j.paket_nama || "",
          j.kategori_slug || "",
          CATEGORY_LABEL_MAP[(j.kategori_slug || "").toLowerCase()] || "",
        ]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [jobs, activeJenis, activeKategori, bahasaFilter, paketFilter, searchQuery]);

  // Pengelompokan rapi per Seri Paket (khusus tab Soal Solo) atau per Kategori (Main Langsung)
  const groupedSections = useMemo(() => {
    if (activeJenis === "paket_volume" && groupByPackage) {
      const map = new Map<string, GenerationJob[]>();
      for (const j of filteredJobs) {
        const label = j.paket_nama || `Paket #${j.paket_id}`;
        const list = map.get(label) || [];
        list.push(j);
        map.set(label, list);
      }
      return Array.from(map.entries()).map(([title, items]) => ({
        key: title,
        title,
        subtitle: `${items.length} volume tersimpan`,
        items,
      }));
    }

    if (activeJenis === "main_langsung" && activeKategori === "semua" && groupByPackage) {
      const map = new Map<string, GenerationJob[]>();
      for (const j of filteredJobs) {
        const slug = (j.kategori_slug || "blend").toLowerCase();
        const label = CATEGORY_LABEL_MAP[slug]
          ? `${CATEGORY_LABEL_MAP[slug]} (${slug})`
          : slug;
        const list = map.get(label) || [];
        list.push(j);
        map.set(label, list);
      }
      return Array.from(map.entries()).map(([title, items]) => ({
        key: title,
        title,
        subtitle: `${items.length} batch soal`,
        items,
      }));
    }

    return null;
  }, [activeJenis, activeKategori, filteredJobs, groupByPackage]);

  const activeTabMeta =
    CONTENT_TABS.find((t) => t.id === activeJenis) || CONTENT_TABS[0];

  return (
    <AppShell activeJobId={jobs[0]?.id ?? null}>
      <div className="space-y-6">
        {/* Header halaman */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="block text-[0.68rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-1">
              KOLEKSI HASIL GENERATE
            </span>
            <h1 className="text-2xl font-extrabold text-brand-navy tracking-tight">
              {activeTabMeta.label}
            </h1>
            <p className="text-sm text-slate-600 mt-1">{activeTabMeta.desc}</p>
          </div>
          <Link
            href="/"
            className="inline-flex items-center gap-2 rounded-[10px] bg-studio-terracotta px-4 py-2.5 text-sm font-bold text-white hover:bg-studio-terracotta-dark shadow-sm"
          >
            <PlusCircle className="h-4 w-4 text-studio-lime" aria-hidden="true" />
            <span>Generate Soal Baru</span>
          </Link>
        </div>

        {/* Tab 4 Jenis Konten + Semua */}
        <div
          role="tablist"
          aria-label="Filter jenis konten soal"
          className="flex flex-wrap gap-2 border-b border-[#DCE6CF] pb-3"
        >
          {CONTENT_TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeJenis === tab.id;
            const count = computedCounts[tab.id] ?? 0;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => navigateTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs sm:text-sm font-bold transition-colors ${
                  active
                    ? "bg-[#103D34] text-white border-[#103D34] shadow-sm"
                    : "bg-white text-brand-ink border-[#D8E1D2] hover:bg-studio-banner"
                }`}
              >
                <Icon
                  className={`h-4 w-4 ${active ? "text-studio-lime" : "text-slate-500"}`}
                  aria-hidden="true"
                />
                <span>{tab.label}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-extrabold ${
                    active
                      ? "bg-studio-lime text-[#123F34]"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Sub-filter 6 Kategori Resmi khusus Main Langsung */}
        {activeJenis === "main_langsung" && (
          <div className="rounded-2xl border border-[#DCE6CF] bg-[#F7FAF3] p-4 space-y-2.5">
            <p className="text-xs font-bold text-[#103D34]">
              Kategori Main Langsung (6 Kategori CMS Live)
            </p>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => navigateTab("main_langsung", "semua")}
                className={`rounded-lg border px-3 py-1.5 text-xs font-bold transition-colors ${
                  activeKategori === "semua"
                    ? "bg-[#103D34] text-white border-[#103D34]"
                    : "bg-white text-brand-ink border-[#D8E1D2] hover:bg-studio-banner"
                }`}
              >
                Semua Kategori ({computedCounts.main_langsung ?? 0})
              </button>
              {MAIN_LANGSUNG_CATEGORIES.map((cat) => {
                const active = activeKategori === cat.slug;
                const cCount = categoryCounts[cat.slug] ?? 0;
                return (
                  <button
                    key={cat.slug}
                    type="button"
                    onClick={() => navigateTab("main_langsung", cat.slug)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      active
                        ? "bg-[#103D34] text-white border-[#103D34]"
                        : "bg-white text-brand-ink border-[#D8E1D2] hover:bg-studio-banner"
                    }`}
                  >
                    {cat.label}{" "}
                    <span className={active ? "text-studio-lime" : "text-slate-500"}>
                      ({cCount})
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Baris Pencarian & Filter */}
        <div className="rounded-2xl border border-[#DCE6CF] bg-white p-4 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search
              className="h-4 w-4 text-slate-400 absolute left-3 top-2.5"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Cari judul tema, nama paket, volume, atau #id..."
              aria-label="Cari hasil generate"
              className="w-full rounded-xl border border-slate-300 bg-studio-bg/50 pl-9 pr-3 py-2 text-xs sm:text-sm"
            />
          </div>

          <select
            aria-label="Filter bahasa"
            value={bahasaFilter}
            onChange={(e) => setBahasaFilter(e.target.value)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs sm:text-sm font-medium"
          >
            <option value="semua">Semua Bahasa</option>
            <option value="id">Indonesia</option>
            <option value="en">English</option>
            <option value="min">Minangkabau</option>
          </select>

          <select
            aria-label="Filter seri paket"
            value={paketFilter}
            onChange={(e) => setPaketFilter(e.target.value)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs sm:text-sm font-medium max-w-[240px]"
          >
            <option value="semua">Semua Seri Paket</option>
            {availablePackages.map(([pid, nama]) => (
              <option key={pid} value={String(pid)}>
                {nama}
              </option>
            ))}
          </select>

          {(activeJenis === "paket_volume" ||
            (activeJenis === "main_langsung" && activeKategori === "semua")) && (
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-brand-ink ml-auto cursor-pointer">
              <input
                type="checkbox"
                checked={groupByPackage}
                onChange={(e) => setGroupByPackage(e.target.checked)}
                className="rounded border-slate-300 text-[#103D34]"
              />
              <span>
                {activeJenis === "paket_volume"
                  ? "Kelompokkan per Seri Paket"
                  : "Kelompokkan per Kategori"}
              </span>
            </label>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div
            role="status"
            className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600"
          >
            Memuat koleksi hasil generate...
          </div>
        ) : filteredJobs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center space-y-3">
            <FileCheck2
              className="h-10 w-10 text-slate-400 mx-auto"
              aria-hidden="true"
            />
            <p className="text-base font-bold text-brand-ink">
              Belum ada hasil generate untuk filter ini
            </p>
            <p className="text-sm text-slate-600">
              {activeJenis !== "semua"
                ? `Belum ada soal bertipe "${activeTabMeta.label}". Buat sekarang dari menu Generate Soal.`
                : "Mulai dari menu Generate Soal untuk membuat batch soal pertama Anda."}
            </p>
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-xl bg-[#103D34] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#0B2C25]"
            >
              <span>Ke Generate Soal</span>
            </Link>
          </div>
        ) : groupedSections ? (
          <div className="space-y-7">
            {groupedSections.map((group) => (
              <section key={group.key} className="space-y-3">
                <div className="flex items-center justify-between gap-2 border-b border-[#DCE6CF] pb-2">
                  <h2 className="text-base font-extrabold text-[#103D34]">
                    {group.title}
                  </h2>
                  <span className="rounded-full bg-[#EAF4DC] border border-[#C8DFA8] px-2.5 py-0.5 text-xs font-bold text-[#103D34]">
                    {group.subtitle}
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                  {group.items.map((job) => (
                    <JobCard key={job.id} job={job} />
                  ))}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {filteredJobs.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

export default function JobsListPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-studio-bg text-sm text-studio-muted">
          Memuat koleksi hasil generate...
        </div>
      }
    >
      <JobsCollectionContent />
    </Suspense>
  );
}
