export interface User {
  id: number;
  username: string;
  dibuat_pada?: string | null;
}

export interface PackageItem {
  id: number;
  nama: string;
  jumlah_soal: number;
  komposisi: Record<string, number>;
  batas_huruf: number;
  kata_min: number;
  kata_maks: number;
  bahasa_konten: "id" | "en" | "min" | string;
  kesulitan_diizinkan: string[];
  latest_volume?: number;
  next_volume?: string;
}

export type ContentModeType =
  | "paket_volume"
  | "main_langsung"
  | "liga_mingguan"
  | "soal_arena";

export interface LicenseMeta {
  jenis_lisensi: string;
  pemilik: string;
  sumber: string;
  url_bukti_lisensi: string;
  atribusi: string;
  prompt_sumber?: string;
}

export interface IconItem {
  id: number;
  kode_hex: string;
  nama_id: string;
  kata_utama: string;
  ambigu: boolean;
  sinonim: string[];
  nama_en: string;
  deskripsi_netral: string;
  deskripsi_netral_en: string;
  tag: string[];
  lisensi_meta?: LicenseMeta | null;
  sha256?: string;
  export_png_url?: string;
}

export interface RebusItem {
  tipe: "ikon" | "huruf";
  kode_hex?: string;
  kata?: string;
  coret?: string | null;
  ganti?: string | null;
  gaya_balon?: "coret" | "posisi" | "ganti" | string;
  teks?: string;
  ikon_id?: number | null;
  bahasa_ikon?: "id" | "en" | string;
}

export type ValidationStatus = "lolos" | "perlu_ditinjau" | "gagal";

export interface ValidationRuleResult {
  status: ValidationStatus;
  pesan: string;
  [key: string]: unknown;
}

export interface DraftValidation {
  status: ValidationStatus;
  bisa_disetujui: boolean;
  huruf: number;
  kata: number;
  duplikat: boolean;
  bocor: boolean;
  aturan: Record<string, ValidationRuleResult>;
  pesan: string[];
}

export interface DraftItem {
  id: number;
  job_id: number;
  bab?: number;
  urutan: number;
  jawaban_utama: string;
  jumlah_huruf: number;
  jumlah_kata: number;
  deskripsi_visual: string;
  kesulitan: string;
  kesulitan_skor: number;
  kesulitan_manual: boolean;
  varian_jawaban: string[];
  petunjuk: string;
  penjelasan: string;
  rebus: RebusItem[];
  gambar_path: string | null;
  gambar_url?: string | null;
  warna_latar?: string | null;
  gambar_status: "otomatis" | "butuh_susunan_manual" | "gambar_manual" | string;
  validasi: DraftValidation;
  status: "draf" | "disetujui" | "ditolak" | string;
}

export interface LlmUsageSummary {
  provider: string;
  model: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimasi_biaya_usd: number;
}

export interface CompositionCheck {
  status: ValidationStatus;
  pesan: string;
  terpenuhi: boolean;
  target: Record<string, number>;
  aktual: Record<string, number>;
  kurang: Record<string, number>;
  lebih: Record<string, number>;
}

export interface BabCompositionSummary {
  bab: number;
  jumlah: number;
  disetujui: number;
  total_skor?: number;
  target: Record<string, number>;
  komposisi_disetujui: CompositionCheck;
}

export interface JobSummary {
  target_komposisi: Record<string, number>;
  komposisi_draf: CompositionCheck;
  komposisi_disetujui: CompositionCheck;
  komposisi_per_bab?: Record<string, BabCompositionSummary>;
  jumlah_disetujui?: number;
  jumlah_total?: number;
}

export interface GenerationJob {
  id: number;
  paket_id: number;
  paket_nama?: string | null;
  tema: string;
  nama_volume?: string;
  jenis_konten?: ContentModeType | string;
  kategori_slug?: string;
  lisensi_meta?: LicenseMeta | null;
  jumlah: number;
  jumlah_bab?: number;
  catatan: string;
  bahasa: string;
  komposisi: Record<string, number> | null;
  llm_usage?: LlmUsageSummary | null;
  status: string;
  dibuat_pada: string | null;
  jumlah_draf: number;
  jumlah_disetujui?: number;
  jumlah_ditolak?: number;
  drafts?: DraftItem[];
}

export interface CmsImportPayload {
  schema_version: string;
  judul: string;
  slug: string;
  import_key: string;
  language: string;
  content_type: string;
  jenis_konten?: ContentModeType | string;
  category_slug?: string | null;
  tema?: string;
  nama_volume?: string;
  jumlah_bab?: number;
  license: Record<string, unknown>;
  total_puzzles: number;
  puzzles: Array<Record<string, unknown>>;
}

export interface DifficultyWeights {
  per_extra_cell: number;
  per_crossed_char: number;
  per_added_char: number;
  per_ambiguous_icon: number;
  extra_words_gt3: number;
}

export interface RuntimeSettings {
  bobot_skor: DifficultyWeights;
  skor_per_level?: Record<string, number>;
  warna_pastel: string[];
  mode_netral: boolean;
  gaya_warna_ikon?: "natural" | "red_monochrome" | string;
  kesulitan_diizinkan: string[];
}

export interface ExistingQuestionItem {
  id: number;
  jawaban: string;
  jawaban_norm: string;
  paket_id: number | null;
  sumber: string;
}

export interface ModelQuotaItem {
  priority: number;
  model: string;
  label: string;
  enabled: boolean;
  notes: string;
  status: "aktif" | "cadangan" | "hampir_habis" | "kuota_habis" | "nonaktif";
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  daily_token_limit: number;
  tokens_remaining: number;
  remaining_pct: number;
  requests: number;
  daily_request_limit: number;
  requests_remaining: number;
  exhausted_until: string | null;
  last_error: string | null;
  last_used_at: string | null;
}

export interface FailoverEvent {
  timestamp: string;
  from_model: string;
  to_model: string;
  reason: string;
}

export interface ModelQuotaSnapshot {
  date: string;
  provider: string;
  active_model: string;
  total_tokens_used: number;
  total_tokens_limit: number;
  total_tokens_remaining: number;
  total_remaining_pct: number;
  total_requests_today: number;
  bank_soal_total?: number;
  bank_puzzles_sql_total?: number;
  models: ModelQuotaItem[];
  failover_events: FailoverEvent[];
}

export interface CompareModelQuestionItem {
  urutan: number;
  jawaban_utama: string;
  jumlah_huruf: number;
  jumlah_kata: number;
  kesulitan: string;
  kesulitan_skor: number;
  petunjuk: string;
  deskripsi_visual: string;
  penjelasan: string;
  rebus: RebusItem[];
  duplikat_bank: boolean;
  validasi: DraftValidation;
  card_filename: string | null;
  card_url: string | null;
}

export interface CompareModelResult {
  model: string;
  status: "berhasil" | "gagal";
  error: string | null;
  duration_sec: number;
  usage: {
    calls: number;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
  };
  quota_after: {
    total_tokens: number;
    daily_token_limit: number;
    tokens_remaining: number;
    remaining_pct: number;
    status: string;
  } | null;
  generated_count: number;
  valid_count: number;
  duplicate_bank_count: number;
  items: CompareModelQuestionItem[];
}

export interface CompareModelsResponse {
  compare_id: string;
  created_at: string;
  paket_id: number;
  paket_nama: string;
  tema: string;
  bahasa: string;
  jumlah: number;
  gaya_soal: string;
  bank_soal_total: number;
  results: CompareModelResult[];
  screenshot_url: string;
  quota_snapshot: ModelQuotaSnapshot;
}
