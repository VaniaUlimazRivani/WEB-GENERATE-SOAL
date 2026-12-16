"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Clock, Cpu, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  GenerateForm,
  type GenerateFormValues,
} from "@/components/GenerateForm";
import {
  ApiError,
  createGenerationJob,
  fetchJobs,
  fetchModelsQuota,
  fetchPackages,
} from "@/lib/api";
import type { GenerationJob, ModelQuotaSnapshot, PackageItem } from "@/lib/types";

export default function HomeAturKetentuanPage() {
  const router = useRouter();
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [recentJobs, setRecentJobs] = useState<GenerationJob[]>([]);
  const [quota, setQuota] = useState<ModelQuotaSnapshot | null>(null);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchPackages(),
      fetchJobs(),
      fetchModelsQuota().catch(() => null),
    ])
      .then(([pkgRes, jobsRes, quotaRes]) => {
        if (!active) return;
        setPackages(pkgRes.packages || []);
        setRecentJobs(jobsRes.jobs || []);
        if (quotaRes) setQuota(quotaRes);
        setLoadingInitial(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Gagal memuat daftar paket dari server."
        );
        setLoadingInitial(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleGenerate(values: GenerateFormValues) {
    setError(null);
    setSubmitting(true);
    try {
      const res = await createGenerationJob(values);
      router.push(`/jobs/${res.job.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Gagal membuat draf soal. Silakan coba kembali."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell activeJobId={recentJobs[0]?.id ?? null}>
      <div className="space-y-7">
        {/* Heading & workflow banner seragam dengan Studio Konten Main Yuk */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <span className="block text-[0.69rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-2">
              STUDIO KONTEN
            </span>
            <h1 className="text-2xl sm:text-[2.1rem] font-extrabold tracking-[-0.035em] text-brand-ink leading-tight">
              Ruang untuk paket soal berikutnya.
            </h1>
            <p className="text-sm text-studio-muted mt-2">
              Atur ketentuan volume, hasilkan draf rebus otomatis, lalu periksa
              sebelum diekspor.
            </p>
          </div>
        </div>

        <section className="rounded-2xl bg-studio-banner border border-[#DCE6CF] px-6 py-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span className="block text-[0.67rem] font-extrabold tracking-[0.15em] text-studio-muted uppercase mb-1.5">
              PROSES YANG TERJAGA
            </span>
            <h2 className="text-base font-bold text-[#193C35] tracking-tight">
              Susun rebus. Validasi aturan. Terbitkan gambar 980×780.
            </h2>
            <p className="text-xs text-[#506642] mt-1 max-w-xl">
              AI mengusulkan kandidat jawaban, kode menyusun sel ikon 2×2 dan
              memeriksa batas huruf/kebocoran secara otomatis.
            </p>
          </div>
          <div className="flex items-center gap-3 text-xs text-[#506642] shrink-0">
            <span className="flex flex-col">
              <span className="text-[0.68rem]">01</span>
              <strong className="text-[#345541]">Atur Paket</strong>
            </span>
            <span aria-hidden="true">→</span>
            <span className="flex flex-col">
              <span className="text-[0.68rem]">02</span>
              <strong className="text-[#345541]">Periksa Draf</strong>
            </span>
            <span aria-hidden="true">→</span>
            <span className="flex flex-col">
              <span className="text-[0.68rem]">03</span>
              <strong className="text-[#345541]">Ekspor ZIP</strong>
            </span>
          </div>
        </section>

        {/* Status Multi-Model Gemini, Sisa Kuota Token & Bank Anti-Duplikat puzzles.sql */}
        {quota && (
          <section className="rounded-2xl border border-[#DCE6CF] bg-white px-5 py-4 grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
            <div className="space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-bold text-[#103D34]">
                <Cpu className="h-4 w-4 text-studio-terracotta" aria-hidden="true" />
                <span>Multi-Model Gemini Aktif</span>
              </div>
              <p className="text-sm font-extrabold text-brand-ink">
                {quota.active_model}
              </p>
              <p className="text-[11px] text-studio-muted">
                Otomatis lanjut ke{" "}
                {quota.models.filter((m) => m.enabled && m.status !== "kuota_habis").length - 1}{" "}
                model cadangan bila kuota habis.
              </p>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs font-semibold">
                <span className="text-studio-muted">Sisa Kuota Token Hari Ini</span>
                <strong className="text-[#103D34]">
                  {quota.total_tokens_remaining.toLocaleString("id-ID")} (
                  {quota.total_remaining_pct.toFixed(1)}%)
                </strong>
              </div>
              <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    quota.total_remaining_pct > 30
                      ? "bg-[#24694F]"
                      : quota.total_remaining_pct > 10
                        ? "bg-amber-500"
                        : "bg-rose-600"
                  }`}
                  style={{
                    width: `${Math.max(2, Math.min(100, quota.total_remaining_pct))}%`,
                  }}
                />
              </div>
              <p className="text-[11px] text-studio-muted">
                Terpakai: {quota.total_tokens_used.toLocaleString("id-ID")} /{" "}
                {quota.total_tokens_limit.toLocaleString("id-ID")} token ({quota.total_requests_today} panggilan)
              </p>
            </div>

            <div className="flex flex-col sm:flex-row md:flex-col lg:flex-row items-start sm:items-center justify-between gap-2 md:border-l md:border-slate-100 md:pl-4">
              <div>
                <div className="flex items-center gap-1.5 text-xs font-bold text-[#24694F]">
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                  <span>Anti-Duplikat puzzles.sql</span>
                </div>
                <p className="text-xs text-slate-700 mt-0.5">
                  <strong>
                    {(quota.bank_soal_total ?? 0).toLocaleString("id-ID")} soal
                  </strong>{" "}
                  terkunci agar tidak terulang.
                </p>
              </div>
              <Link
                href="/models"
                className="inline-flex items-center gap-1 rounded-lg border border-[#C8DFA8] bg-[#F4F8EE] px-3 py-1.5 text-xs font-bold text-[#103D34] hover:bg-[#E7F1DA] shrink-0"
              >
                <span>Compare &amp; Kuota</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </section>
        )}

        {loadingInitial ? (
          <div
            role="status"
            aria-live="polite"
            className="rounded-2xl border border-studio-border bg-white p-10 text-center text-sm text-studio-muted"
          >
            Memuat paket soal dan riwayat pekerjaan...
          </div>
        ) : (
          <GenerateForm
            packages={packages}
            submitting={submitting}
            error={error}
            onSubmit={handleGenerate}
          />
        )}

        {/* Riwayat Job Terbaru */}
        {recentJobs.length > 0 && (
          <section
            aria-labelledby="heading-riwayat"
            className="rounded-2xl border border-studio-border bg-white overflow-hidden"
          >
            <div className="px-6 py-5 flex items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-2 text-brand-ink">
                  <Clock className="h-4 w-4 text-studio-muted" aria-hidden="true" />
                  <h2 id="heading-riwayat" className="text-base font-bold">
                    Aktivitas Generate Terbaru
                  </h2>
                </div>
                <p className="text-xs text-studio-muted mt-1">
                  Setiap batch draf tersimpan dan dapat ditinjau ulang kapan saja.
                </p>
              </div>
              <Link
                href="/jobs"
                className="text-xs font-bold text-[#386A56] hover:underline"
              >
                Lihat koleksi →
              </Link>
            </div>

            <div className="px-6 pb-3 divide-y divide-[#EDF0E8]">
              {recentJobs.slice(0, 6).map((job) => (
                <Link
                  key={job.id}
                  href={`/jobs/${job.id}`}
                  className="group py-4 flex items-center gap-3.5 hover:bg-studio-bg/60 -mx-2 px-2 rounded-lg transition-colors"
                >
                  <span
                    className="h-2.5 w-2.5 rounded-full bg-[#A7C77C] shrink-0"
                    aria-hidden="true"
                  />
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded-full bg-[#EAF4DC] border border-[#C8DFA8] px-2 py-0.5 text-[10px] font-bold text-[#103D34]">
                        {job.jenis_konten === "main_langsung"
                          ? `Main Langsung${job.kategori_slug ? ` · ${job.kategori_slug}` : ""}`
                          : job.jenis_konten === "liga_mingguan"
                            ? "Liga Mingguan"
                            : job.jenis_konten === "soal_arena"
                              ? "Soal Arena"
                              : "Soal Solo"}
                      </span>
                      {job.nama_volume && (
                        <span className="rounded bg-[#103D34] text-studio-lime px-1.5 py-0.5 text-[10px] font-bold">
                          {job.nama_volume}
                        </span>
                      )}
                      <p className="text-sm font-bold text-brand-ink truncate">
                        Job #{job.id} · {job.tema}
                      </p>
                    </div>
                    <p className="text-xs text-studio-muted mt-0.5">
                      {job.paket_nama || `Paket #${job.paket_id}`} ·{" "}
                      {job.jumlah_disetujui ?? 0}/{job.jumlah_draf} disetujui ·{" "}
                      {job.bahasa.toUpperCase()}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#386A56] group-hover:translate-x-0.5 transition-transform shrink-0">
                    <span>Periksa</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                </Link>
              ))}
            </div>
          </section>
        )}
      </div>
    </AppShell>
  );
}
