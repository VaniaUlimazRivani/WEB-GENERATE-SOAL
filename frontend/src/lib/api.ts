import type {
  CmsImportPayload,
  CompareModelsResponse,
  ContentModeType,
  DraftItem,
  ExistingQuestionItem,
  GenerationJob,
  IconItem,
  JobSummary,
  LicenseMeta,
  ModelQuotaItem,
  ModelQuotaSnapshot,
  PackageItem,
  RebusItem,
  RuntimeSettings,
  User,
} from "./types";

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    cache: "no-store",
    credentials: "same-origin",
    headers: {
      Accept: "application/json",
      ...(init?.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(init?.headers || {}),
    },
  });

  if (res.status === 401 && typeof window !== "undefined") {
    if (!window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
  }

  let data: Record<string, unknown> | null = null;
  try {
    data = (await res.json()) as Record<string, unknown>;
  } catch {
    data = null;
  }

  if (!res.ok) {
    const msg =
      (data && typeof data.error === "string" && data.error) ||
      (data && typeof data.msg === "string" && data.msg) ||
      `Permintaan gagal (HTTP ${res.status}).`;
    throw new ApiError(msg, res.status, data);
  }

  return data as T;
}

// --- Autentikasi (Cookie HttpOnly via Next.js Route Handlers) ---
export function loginSession(username: string, password: string) {
  return requestJson<{ user: User }>("/api/session/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function logoutSession() {
  return requestJson<{ status: string }>("/api/session/logout", {
    method: "POST",
  });
}

export function fetchCurrentUser() {
  return requestJson<{ user: User }>("/api/session/me");
}

// --- Paket ---
export function fetchPackages() {
  return requestJson<{ packages: PackageItem[] }>("/api/backend/packages");
}

// --- Generate & Jobs ---
export function createGenerationJob(payload: {
  paket_id: number;
  tema?: string;
  nama_volume?: string;
  jenis_konten?: ContentModeType;
  kategori_slug?: string;
  lisensi_meta?: Partial<LicenseMeta>;
  jumlah: number;
  jumlah_bab?: number;
  catatan: string;
  bahasa: string;
  komposisi?: Record<string, number>;
  gaya_warna_ikon?: "natural" | "red_monochrome" | string;
  gaya_soal?: "mixed" | "challenging" | "classic" | string;
}) {
  return requestJson<{ job: GenerationJob; ringkasan: JobSummary }>(
    "/api/backend/generate",
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function rerenderJobImages(
  jobId: number | string,
  gayaWarnaIkon: "natural" | "red_monochrome"
) {
  return requestJson<{
    rendered: number;
    gaya_warna_ikon: string;
    job: GenerationJob;
    ringkasan: JobSummary;
  }>(`/api/backend/jobs/${jobId}/rerender-images`, {
    method: "POST",
    body: JSON.stringify({ gaya_warna_ikon: gayaWarnaIkon }),
  });
}

export function fetchJobs(filters?: {
  jenis_konten?: string;
  kategori_slug?: string;
  bahasa?: string;
  paket_id?: number;
}) {
  const params = new URLSearchParams();
  if (filters?.jenis_konten) params.set("jenis_konten", filters.jenis_konten);
  if (filters?.kategori_slug) params.set("kategori_slug", filters.kategori_slug);
  if (filters?.bahasa) params.set("bahasa", filters.bahasa);
  if (filters?.paket_id) params.set("paket_id", String(filters.paket_id));
  const qs = params.toString() ? `?${params.toString()}` : "";
  return requestJson<{
    jobs: GenerationJob[];
    total?: number;
    total_semua?: number;
    counts_by_jenis?: Record<string, number>;
  }>(`/api/backend/jobs${qs}`);
}

export function fetchJobDetail(jobId: number | string) {
  return requestJson<{ job: GenerationJob; ringkasan: JobSummary }>(
    `/api/backend/jobs/${jobId}`
  );
}

export function fetchCmsImportJson(jobId: number | string) {
  return requestJson<CmsImportPayload>(
    `/api/backend/jobs/${jobId}/cms-import-json`
  );
}

export async function downloadJobExport(
  jobId: number | string,
  format: "json" | "csv" | "cms_json" | "zip_json" | "zip_csv"
): Promise<{ filename: string }> {
  const res = await fetch(
    `/api/backend/jobs/${jobId}/export?format=${format}`,
    {
      credentials: "same-origin",
    }
  );
  if (!res.ok) {
    let msg = `Gagal mengunduh ekspor ${format.toUpperCase()}.`;
    try {
      const err = (await res.json()) as { error?: string };
      if (err.error) msg = err.error;
    } catch {
      // abaikan
    }
    throw new ApiError(msg, res.status);
  }

  const blob = await res.blob();
  const filename =
    format === "zip_json"
      ? `job_${jobId}_approved_json.zip`
      : format === "zip_csv"
        ? `job_${jobId}_approved_csv.zip`
        : format === "cms_json"
          ? `job_${jobId}_cms_import.json`
          : `job_${jobId}_approved.${format}`;

  if (typeof window !== "undefined") {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  return { filename };
}

export function changeDraftBackground(draftId: number, warnaLatar?: string) {
  return requestJson<{ draft: DraftItem; warna_latar: string }>(
    `/api/backend/drafts/${draftId}/change-bg`,
    {
      method: "POST",
      body: JSON.stringify(warnaLatar ? { warna_latar: warnaLatar } : {}),
    }
  );
}

export async function downloadDraftImage(
  draftId: number,
  jawabanUtama: string
): Promise<string> {
  const res = await fetch(`/api/backend/drafts/${draftId}/image?download=1`, {
    credentials: "same-origin",
  });
  if (!res.ok) {
    throw new ApiError("Gagal mengunduh gambar PNG soal.", res.status);
  }
  const blob = await res.blob();
  const slug =
    jawabanUtama
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "") || `soal_${draftId}`;
  const filename = `${slug}.png`;

  if (typeof window !== "undefined") {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }
  return filename;
}

export function sendJobToAdmin(jobId: number | string) {
  return requestJson<{
    status: string;
    hasil_admin: Record<string, unknown>;
    ditambahkan_ke_existing: number;
  }>(`/api/backend/jobs/${jobId}/send-to-admin`, {
    method: "POST",
  });
}

export function approveAllJobDrafts(
  jobId: number | string,
  includeRejected = false
) {
  return requestJson<{
    job: GenerationJob;
    ringkasan: JobSummary;
    disetujui_baru: number;
    sudah_disetujui: number;
    dilewati_gagal_validasi: number;
    dilewati_ditolak: number;
  }>(`/api/backend/jobs/${jobId}/approve-all`, {
    method: "POST",
    body: JSON.stringify({ include_rejected: includeRejected }),
  });
}

// --- Draf ---
export function updateDraft(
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
  return requestJson<{ draft: DraftItem; ringkasan: JobSummary }>(
    `/api/backend/drafts/${draftId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export function approveDraft(draftId: number) {
  return requestJson<{ draft: DraftItem; ringkasan: JobSummary }>(
    `/api/backend/drafts/${draftId}/approve`,
    { method: "POST" }
  );
}

export function rejectDraft(draftId: number) {
  return requestJson<{ draft: DraftItem; ringkasan: JobSummary }>(
    `/api/backend/drafts/${draftId}/reject`,
    { method: "POST" }
  );
}

export function regenerateDraft(draftId: number, catatan?: string) {
  return requestJson<{ draft: DraftItem; ringkasan: JobSummary }>(
    `/api/backend/drafts/${draftId}/regenerate`,
    {
      method: "POST",
      body: JSON.stringify({ catatan: catatan || "" }),
    }
  );
}

export function moveDraft(
  draftId: number,
  payload: {
    direction?: "up" | "down";
    target_bab?: number;
    target_job_id?: number;
    target_paket_id?: number;
    target_nama_volume?: string;
  }
) {
  return requestJson<{
    draft: DraftItem;
    job: GenerationJob;
    ringkasan: JobSummary;
    moved_across_job?: boolean;
    target_job?: {
      id: number;
      paket_id: number;
      paket_nama: string;
      nama_volume: string;
      tema: string;
      jumlah: number;
      jumlah_bab: number;
    };
  }>(`/api/backend/drafts/${draftId}/move`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// --- Katalog Ikon ---
export function fetchIcons(query?: string) {
  const qs = query ? `?q=${encodeURIComponent(query)}` : "";
  return requestJson<{ icons: IconItem[]; total: number }>(
    `/api/backend/icons${qs}`
  );
}

export interface GeneratedIconArtwork {
  format: "svg" | "png";
  svg_content: string | null;
  png_base64: string | null;
  model?: string;
  source?: string;
}

export function generateIconSuggestion(
  query: string,
  options?: {
    mode?: "ai_cartoon" | "twemoji";
    style_note?: string;
    artwork_only?: boolean;
    existing_meta?: Partial<Omit<IconItem, "id">>;
  }
) {
  return requestJson<{
    mode: "ai_cartoon" | "twemoji";
    suggestion: Omit<IconItem, "id">;
    artwork: GeneratedIconArtwork | null;
    svg_cached: boolean;
    already_exists: boolean;
  }>("/api/backend/icons/generate", {
    method: "POST",
    body: JSON.stringify({
      query,
      mode: options?.mode || "ai_cartoon",
      style_note: options?.style_note || "",
      artwork_only: Boolean(options?.artwork_only),
      ...(options?.existing_meta || {}),
    }),
  });
}

export function illustrateExistingIcon(iconId: number, styleNote?: string) {
  return requestJson<{
    icon: IconItem;
    artwork: { format?: string; model?: string; source?: string };
  }>(`/api/backend/icons/${iconId}/illustrate`, {
    method: "POST",
    body: JSON.stringify({ style_note: styleNote || "" }),
  });
}

export function createIcon(
  payload: Omit<IconItem, "id"> & {
    svg_content?: string;
    png_base64?: string;
    strip_white_bg?: boolean;
  }
) {
  return requestJson<IconItem>("/api/backend/icons", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateIcon(
  iconId: number,
  payload: Partial<Omit<IconItem, "id">> & {
    svg_content?: string;
    png_base64?: string;
    strip_white_bg?: boolean;
  }
) {
  return requestJson<IconItem>(`/api/backend/icons/${iconId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteIcon(iconId: number) {
  return requestJson<{ status: string; id: number }>(
    `/api/backend/icons/${iconId}`,
    { method: "DELETE" }
  );
}

export async function downloadIconTransparentPng(
  kodeHex: string,
  namaId: string,
  size = 1024
): Promise<{ filename: string; sha256: string }> {
  const res = await fetch(
    `/api/backend/icons/${encodeURIComponent(kodeHex)}/export-png?size=${size}`,
    {
      credentials: "same-origin",
      cache: "no-store",
    }
  );
  if (!res.ok) {
    let msg = "Gagal mengekspor PNG transparan ikon.";
    try {
      const err = (await res.json()) as { error?: string };
      if (err.error) msg = err.error;
    } catch {
      // abaikan
    }
    throw new ApiError(msg, res.status);
  }
  const sha256 = res.headers.get("X-Asset-Sha256") || "";
  const blob = await res.blob();
  const slug =
    (namaId || kodeHex)
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "") || kodeHex;
  const filename = `${slug}_${size}px.png`;

  if (typeof window !== "undefined") {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }
  return { filename, sha256 };
}

// --- Pengaturan ---
export function fetchSettings() {
  return requestJson<{ settings: RuntimeSettings }>("/api/backend/settings");
}

export function updateSettings(payload: Partial<RuntimeSettings>) {
  return requestJson<{ settings: RuntimeSettings }>("/api/backend/settings", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

// --- Soal Eksisting & puzzles.sql ---
export function fetchExistingQuestions(q?: string, limit?: number) {
  const params = new URLSearchParams();
  if (q && q.trim()) params.set("q", q.trim());
  if (limit && limit > 0) params.set("limit", String(limit));
  const qs = params.toString() ? `?${params.toString()}` : "";
  return requestJson<{
    existing_questions: ExistingQuestionItem[];
    total: number;
    matched_total?: number;
    sumber_counts?: Record<string, number>;
    puzzles_sql_available?: boolean;
    puzzles_sql_name?: string | null;
  }>(`/api/backend/existing-questions${qs}`);
}

export function syncPuzzlesSqlBank() {
  return requestJson<{
    status: string;
    file: string;
    diimpor: number;
    dilewati: number;
    total_sql: number;
    total_bank: number;
  }>("/api/backend/existing-questions/sync-puzzles-sql", {
    method: "POST",
  });
}

export function importExistingQuestionsCsv(fileOrText: File | string, paketId?: number) {
  if (typeof fileOrText === "string") {
    const isSql =
      fileOrText.toLowerCase().includes("insert into") &&
      fileOrText.toLowerCase().includes("puzzles");
    return requestJson<{
      status: string;
      format?: string;
      diimpor: number;
      dilewati: number;
      total_bank?: number;
    }>("/api/backend/existing-questions/import", {
      method: "POST",
      body: JSON.stringify(
        isSql
          ? { sql: fileOrText, paket_id: paketId ?? null }
          : { csv: fileOrText, paket_id: paketId ?? null }
      ),
    });
  }
  const form = new FormData();
  form.append("file", fileOrText);
  if (paketId) {
    form.append("paket_id", String(paketId));
  }
  return requestJson<{
    status: string;
    format?: string;
    diimpor: number;
    dilewati: number;
    total_bank?: number;
  }>("/api/backend/existing-questions/import", {
    method: "POST",
    body: form,
  });
}

// --- Multi-Model Gemini, Sisa Kuota Token & Compare + SS ---
export function fetchModelsQuota() {
  return requestJson<ModelQuotaSnapshot>("/api/backend/models/quota");
}

export function updateModelsConfig(
  models: Array<
    Pick<
      ModelQuotaItem,
      "model" | "label" | "enabled" | "daily_token_limit" | "daily_request_limit" | "notes"
    >
  >
) {
  return requestJson<ModelQuotaSnapshot>("/api/backend/models/config", {
    method: "PATCH",
    body: JSON.stringify({ models }),
  });
}

export function resetModelsQuota(model?: string) {
  return requestJson<{ status: string; quota: ModelQuotaSnapshot }>(
    "/api/backend/models/quota/reset",
    {
      method: "POST",
      body: JSON.stringify(model ? { model } : {}),
    }
  );
}

export function compareModels(payload: {
  paket_id: number;
  models: string[];
  tema?: string;
  jumlah?: number;
  bahasa?: string;
  catatan?: string;
  gaya_soal?: "mixed" | "challenging" | "classic";
}) {
  return requestJson<CompareModelsResponse>("/api/backend/models/compare", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function downloadCompareScreenshot(compareId: string): Promise<string> {
  const res = await fetch(
    `/api/backend/models/compare/${encodeURIComponent(compareId)}/screenshot?download=1`,
    { credentials: "same-origin", cache: "no-store" }
  );
  if (!res.ok) {
    throw new ApiError("Gagal mengunduh screenshot perbandingan.", res.status);
  }
  const blob = await res.blob();
  const filename = `${compareId}_perbandingan_model.png`;
  if (typeof window !== "undefined") {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }
  return filename;
}
