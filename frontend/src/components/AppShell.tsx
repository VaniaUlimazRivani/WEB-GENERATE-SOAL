"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Cpu,
  Database,
  FolderKanban,
  Layers,
  LogOut,
  Settings,
  SlidersHorizontal,
  Swords,
  Trophy,
  Zap,
} from "lucide-react";
import {
  fetchCurrentUser,
  fetchJobs,
  fetchModelsQuota,
  logoutSession,
} from "@/lib/api";
import type { ModelQuotaSnapshot, User } from "@/lib/types";

interface AppShellProps {
  children: React.ReactNode;
  activeJobId?: number | string | null;
  activeContentType?: string | null;
}

interface SidebarNavProps {
  pathname: string;
  activeContentType?: string | null;
  totalJobs: number;
  countsByJenis: Record<string, number>;
}

function SidebarNavigationInner({
  pathname,
  activeContentType,
  totalJobs,
  countsByJenis,
}: SidebarNavProps) {
  const searchParams = useSearchParams();
  const currentJenis =
    pathname === "/jobs"
      ? (searchParams.get("jenis") || "").trim().toLowerCase()
      : pathname.startsWith("/jobs/")
        ? (activeContentType || "").trim().toLowerCase()
        : "";

  const workspaceItems = [
    {
      href: "/",
      label: "1. Generate Soal",
      icon: SlidersHorizontal,
      active: pathname === "/",
    },
    {
      href: "/settings",
      label: "2. Pengaturan & Ikon",
      icon: Settings,
      active: pathname.startsWith("/settings"),
    },
    {
      href: "/models",
      label: "3. Model AI & Compare",
      icon: Cpu,
      active: pathname.startsWith("/models"),
    },
  ];

  const collectionItems = [
    {
      href: "/jobs",
      label: "Semua Hasil",
      icon: FolderKanban,
      active: pathname === "/jobs" && !currentJenis,
      count: totalJobs,
    },
    {
      href: "/jobs?jenis=paket_volume",
      label: "Soal Solo (Volume)",
      icon: Layers,
      active: currentJenis === "paket_volume",
      count: countsByJenis.paket_volume ?? 0,
    },
    {
      href: "/jobs?jenis=main_langsung",
      label: "Main Langsung",
      icon: Zap,
      active: currentJenis === "main_langsung",
      count: countsByJenis.main_langsung ?? 0,
    },
    {
      href: "/jobs?jenis=liga_mingguan",
      label: "Liga Mingguan",
      icon: Trophy,
      active: currentJenis === "liga_mingguan",
      count: countsByJenis.liga_mingguan ?? 0,
    },
    {
      href: "/jobs?jenis=soal_arena",
      label: "Soal Arena",
      icon: Swords,
      active: currentJenis === "soal_arena",
      count: countsByJenis.soal_arena ?? 0,
    },
  ];

  return (
    <>
      <div className="hidden lg:block text-[0.6rem] font-bold tracking-[0.15em] text-[#82A69A] uppercase mt-8 mb-2.5 px-3">
        RUANG KERJA
      </div>

      <nav
        aria-label="Navigasi utama"
        className="flex lg:grid gap-1 ml-auto lg:ml-0 w-full sm:w-auto lg:w-full"
      >
        {workspaceItems.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={item.active ? "page" : undefined}
              className={`flex items-center justify-center lg:justify-start gap-2.5 rounded-[11px] px-3 py-2.5 text-[0.82rem] font-medium transition-colors flex-1 lg:flex-initial ${
                item.active
                  ? "bg-studio-sidebar-active text-white font-semibold shadow-[inset_3px_0_0_#D5EE9B]"
                  : "text-[#C5D9CF] hover:bg-studio-sidebar-active hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="hidden lg:block text-[0.6rem] font-bold tracking-[0.15em] text-[#82A69A] uppercase mt-6 mb-2.5 px-3">
        HASIL GENERATE
      </div>

      <nav
        aria-label="Navigasi koleksi hasil generate"
        className="flex flex-wrap lg:grid gap-1 w-full"
      >
        {collectionItems.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={item.active ? "page" : undefined}
              className={`flex items-center justify-between gap-2 rounded-[11px] px-3 py-2 text-[0.8rem] font-medium transition-colors ${
                item.active
                  ? "bg-studio-sidebar-active text-white font-semibold shadow-[inset_3px_0_0_#D5EE9B]"
                  : "text-[#C5D9CF] hover:bg-studio-sidebar-active hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span className="truncate">{item.label}</span>
              </span>
              {item.count > 0 && (
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[0.65rem] font-bold leading-none shrink-0 ${
                    item.active
                      ? "bg-studio-lime text-[#123F34]"
                      : "bg-[#225245] text-[#CFE4D8]"
                  }`}
                >
                  {item.count}
                </span>
              )}
            </Link>
          );
        })}
      </nav>
    </>
  );
}

export function AppShell({ children, activeContentType }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [quota, setQuota] = useState<ModelQuotaSnapshot | null>(null);
  const [totalJobs, setTotalJobs] = useState(0);
  const [countsByJenis, setCountsByJenis] = useState<Record<string, number>>({});
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((res) => {
        if (active) {
          setUser(res.user);
          setChecking(false);
          fetchModelsQuota()
            .then((q) => {
              if (active) setQuota(q);
            })
            .catch(() => null);
          fetchJobs()
            .then((jobsRes) => {
              if (!active) return;
              setTotalJobs(jobsRes.total_semua ?? jobsRes.jobs?.length ?? 0);
              if (jobsRes.counts_by_jenis) {
                setCountsByJenis(jobsRes.counts_by_jenis);
              }
            })
            .catch(() => null);
        }
      })
      .catch(() => {
        if (active) {
          setChecking(false);
          router.replace("/login");
        }
      });
    return () => {
      active = false;
    };
  }, [router, pathname]);

  async function handleLogout() {
    try {
      await logoutSession();
    } finally {
      router.replace("/login");
    }
  }

  if (checking) {
    return (
      <div
        className="min-h-screen flex items-center justify-center bg-studio-bg"
        role="status"
        aria-live="polite"
      >
        <div className="flex flex-col items-center gap-3 text-brand-navy">
          <div className="h-9 w-9 rounded-full border-4 border-brand-navy/20 border-t-studio-terracotta animate-spin" />
          <p className="text-sm font-medium">Memeriksa sesi studio...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <div className="min-h-screen bg-studio-bg text-brand-ink">
      {/* Sidebar kiri tetap (seragam dengan Studio Konten Main Yuk / mainyuk_dev) */}
      <aside className="bg-studio-sidebar text-[#E9F1E9] px-5 py-5 lg:fixed lg:inset-y-0 lg:left-0 lg:w-[246px] lg:px-[20px] lg:py-[26px] lg:overflow-y-auto flex flex-wrap lg:flex-col items-center lg:items-stretch gap-3 lg:gap-0 z-30">
        <Link
          href="/"
          className="flex items-center gap-[11px] font-extrabold tracking-tight hover:opacity-95"
        >
          <span className="grid place-items-center shrink-0 w-[43px] h-[43px] rounded-[14px] bg-studio-lime text-[#123F34] font-black text-[1.35rem] tracking-[-0.1em] pr-0.5">
            MY
          </span>
          <span className="leading-tight">
            <span className="block text-[1.15rem] tracking-[-0.035em] text-white">
              Main Yuk · Soal
            </span>
            <small className="block text-[0.55rem] font-bold tracking-[0.14em] text-[#ABC9B7] mt-0.5 uppercase">
              STUDIO GENERATOR
            </small>
          </span>
        </Link>

        <Suspense fallback={null}>
          <SidebarNavigationInner
            pathname={pathname}
            activeContentType={activeContentType}
            totalJobs={totalJobs}
            countsByJenis={countsByJenis}
          />
        </Suspense>

        {quota ? (
          <Link
            href="/models"
            className="hidden lg:block mt-5 p-3 border border-[#346052] bg-[#164A3F]/60 hover:bg-[#1A5649] rounded-[13px] text-[0.72rem] leading-relaxed transition-colors"
            title="Klik untuk kelola Multi-Model Gemini, kuota token, & bandingkan model"
          >
            <div className="flex items-center justify-between gap-1">
              <strong className="text-white font-bold flex items-center gap-1.5">
                <Cpu className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                <span>Sisa Token AI</span>
              </strong>
              <span className="text-[0.68rem] font-bold text-studio-lime">
                {quota.total_remaining_pct.toFixed(1)}%
              </span>
            </div>
            <div className="mt-1.5 h-1.5 w-full rounded-full bg-[#0C2F27] overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  quota.total_remaining_pct > 30
                    ? "bg-studio-lime"
                    : quota.total_remaining_pct > 10
                      ? "bg-amber-400"
                      : "bg-rose-400"
                }`}
                style={{ width: `${Math.max(2, Math.min(100, quota.total_remaining_pct))}%` }}
              />
            </div>
            <p className="text-[#C9DFD4] mt-1.5 text-[0.68rem] truncate">
              Aktif: <strong className="text-white">{quota.active_model}</strong>
            </p>
            <p className="text-[#A4C4B5] text-[0.66rem]">
              Sisa {quota.total_tokens_remaining.toLocaleString("id-ID")} · Terpakai{" "}
              {quota.total_tokens_used.toLocaleString("id-ID")}
            </p>
            {typeof quota.bank_soal_total === "number" && (
              <p className="text-[#D7ED9C] mt-1.5 pt-1.5 border-t border-[#2D5B4E] flex items-center gap-1 text-[0.66rem] font-semibold">
                <Database className="h-3 w-3 shrink-0" aria-hidden="true" />
                <span>
                  Anti-duplikat: {quota.bank_soal_total.toLocaleString("id-ID")} soal
                </span>
              </p>
            )}
          </Link>
        ) : (
          <div className="hidden lg:block mt-6 p-3.5 border border-[#346052] rounded-[13px] text-[0.74rem] leading-relaxed">
            <strong className="block text-white font-bold">
              Ide → validasi → ekspor
            </strong>
            <p className="text-[#A4C4B5] mt-1.5">
              Setiap jawaban, sel rebus 2×2, dan gambar 980×780 diperiksa sebelum
              disetujui.
            </p>
          </div>
        )}

        <div className="hidden lg:flex mt-auto pt-5 px-2 flex-col gap-1 text-[0.78rem]">
          <strong className="text-white">{user.username}</strong>
          <span className="text-[0.66rem] text-[#A1BFAE]">
            Editor Konten Internal
          </span>
          <span className="self-start text-[0.6rem] uppercase tracking-[0.08em] bg-[#2B594A] text-[#E9F1E9] rounded-[5px] px-2 py-0.5 my-1.5 font-semibold">
            EDITOR
          </span>
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 text-left text-[#C4D8CB] hover:text-white text-[0.72rem] font-semibold py-1.5 transition-colors"
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Keluar dari studio ↗</span>
          </button>
        </div>
      </aside>

      {/* Area kerja kanan */}
      <div className="lg:pl-[246px] min-h-screen flex flex-col">
        <header className="h-[64px] lg:h-[76px] border-b border-[#E2E7DD] bg-studio-bg/95 backdrop-blur flex items-center justify-between px-5 lg:px-11 text-xs font-semibold gap-3 sticky top-0 z-20">
          <span className="tracking-tight text-brand-ink">
            INATECHNO <span className="text-studio-muted font-normal">/</span>{" "}
            Studio Konten · Generator Soal
          </span>
          <div className="flex items-center gap-3">
            <span className="hidden sm:inline text-[0.72rem] text-studio-muted font-normal">
              Indonesia, English &amp; Minangkabau · paket terpisah
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="lg:hidden inline-flex items-center gap-1 text-xs font-semibold text-brand-navy hover:text-studio-terracotta"
            >
              <span>Keluar ↗</span>
            </button>
          </div>
        </header>

        <main
          id="konten-utama"
          tabIndex={-1}
          className="flex-1 max-w-[1500px] w-full mx-auto px-5 lg:px-11 py-7 lg:py-10"
        >
          {children}
        </main>

        <footer className="border-t border-[#E2E7DD] px-5 lg:px-11 py-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-[0.72rem] text-studio-muted">
          <span>
            Main Yuk · Generator Soal by INATECHNO ·{" "}
            <Link
              href="/attribution"
              className="font-semibold text-[#386A56] underline hover:text-studio-terracotta"
            >
              Atribusi Twemoji (CC-BY 4.0) &amp; Poppins
            </Link>
          </span>
          <span>Konten yang jelas. Proses yang tercatat.</span>
        </footer>
      </div>
    </div>
  );
}
