"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Download,
  Edit2,
  Loader2,
  Paintbrush,
  Plus,
  RefreshCw,
  Save,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
  X,
} from "lucide-react";
import {
  ApiError,
  createIcon,
  deleteIcon,
  downloadIconTransparentPng,
  generateIconSuggestion,
  illustrateExistingIcon,
  updateIcon,
} from "@/lib/api";
import { twemojiSvgUrl } from "@/lib/composition";
import type { IconItem } from "@/lib/types";

interface IconCatalogManagerProps {
  icons: IconItem[];
  onChanged: () => Promise<void>;
  onIconSaved?: (icon: IconItem) => void;
  onFeedback: (type: "success" | "error", msg: string) => void;
}

const EMPTY_FORM = {
  kode_hex: "",
  nama_id: "",
  kata_utama: "",
  ambigu: false,
  sinonim: "",
  nama_en: "",
  deskripsi_netral: "",
  deskripsi_netral_en: "",
  tag: "benda",
  jenis_lisensi: "original_inatechno",
  pemilik: "INATECHNO",
  sumber: "Ilustrasi orisinal AI Editor Studio Main Yuk!",
  url_bukti_lisensi: "",
  atribusi: "Main Yuk by INATECHNO",
  prompt_sumber: "",
};

const CARTOON_STYLE_PRESETS = [
  {
    label: "Kartun 2D Lucu (Bermata)",
    prompt:
      "gaya animasi kartun 2D lucu ceria dengan mata besar berkilau, garis tepi tebal, warna cerah",
  },
  {
    label: "Kartun Objek / Makanan",
    prompt:
      "ilustrasi kartun 2D cerah bergaya game Tebak Gambar, detail bentuk autentik, cel-shading mengilap, tanpa mata wajah",
  },
  {
    label: "Komik Tebak Gambar",
    prompt:
      "gaya ilustrasi komik kartun Indonesia yang ekspresif, siluet mudah dikenali, outline tegas",
  },
  {
    label: "Karakter Animasi Ceria",
    prompt:
      "karakter animasi 2D ekspresif bergaya film kartun anak dengan shading lembut dan sorotan cahaya",
  },
];

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Gagal membaca file gambar."));
    reader.readAsDataURL(file);
  });
}

export function IconCatalogManager({
  icons,
  onChanged,
  onIconSaved,
  onFeedback,
}: IconCatalogManagerProps) {
  const [search, setSearch] = useState("");
  const [showAddForm, setShowAddForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingOriginalHex, setEditingOriginalHex] = useState<string>("");
  const [form, setForm] = useState(EMPTY_FORM);
  const [formNotice, setFormNotice] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const [genMode, setGenMode] = useState<"ai_cartoon" | "twemoji">("ai_cartoon");
  const [genQuery, setGenQuery] = useState("");
  const [styleNote, setStyleNote] = useState("");
  const [svgContent, setSvgContent] = useState("");
  const [pngBase64, setPngBase64] = useState("");
  const [artworkLabel, setArtworkLabel] = useState("");
  const [generatingIcon, setGeneratingIcon] = useState(false);
  const [illustratingRowId, setIllustratingRowId] = useState<number | null>(null);
  const [downloadingPngHex, setDownloadingPngHex] = useState<string | null>(null);
  const [cacheVersions, setCacheVersions] = useState<Record<string, number>>({});
  const [saving, setSaving] = useState(false);
  const formRef = useRef<HTMLFormElement | null>(null);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(t);
  }, [toast]);

  function notify(type: "success" | "error", text: string) {
    onFeedback(type, text);
    setToast({ type, text });
  }

  useEffect(() => {
    if (editingId === null) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && !saving && !generatingIcon) {
        resetForm();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [editingId, saving, generatingIcon]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return icons;
    return icons.filter((ic) => {
      const hay = [
        ic.kode_hex,
        ic.nama_id,
        ic.nama_en,
        ic.deskripsi_netral,
        ...ic.sinonim,
        ...ic.tag,
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [icons, search]);

  function startEdit(icon: IconItem) {
    setEditingId(icon.id);
    setEditingOriginalHex(icon.kode_hex);
    setShowAddForm(true);
    setFormNotice(null);
    setGenMode("ai_cartoon");
    setGenQuery(icon.kata_utama || icon.nama_id);
    setStyleNote("");
    setSvgContent("");
    setPngBase64("");
    setArtworkLabel("");
    const lm = icon.lisensi_meta;
    setForm({
      kode_hex: icon.kode_hex,
      nama_id: icon.nama_id,
      kata_utama: icon.kata_utama || icon.nama_id,
      ambigu: Boolean(icon.ambigu),
      sinonim: (icon.sinonim || []).join(", "),
      nama_en: icon.nama_en || "",
      deskripsi_netral: icon.deskripsi_netral,
      deskripsi_netral_en: icon.deskripsi_netral_en || "",
      tag: (icon.tag || []).join(", "),
      jenis_lisensi: lm?.jenis_lisensi || "original_inatechno",
      pemilik: lm?.pemilik || "INATECHNO",
      sumber: lm?.sumber || "",
      url_bukti_lisensi: lm?.url_bukti_lisensi || "",
      atribusi: lm?.atribusi || "",
      prompt_sumber: lm?.prompt_sumber || "",
    });
  }

  function resetForm() {
    setEditingId(null);
    setEditingOriginalHex("");
    setShowAddForm(false);
    setFormNotice(null);
    setForm(EMPTY_FORM);
    setSvgContent("");
    setPngBase64("");
    setArtworkLabel("");
    setGenQuery("");
    setStyleNote("");
  }

  async function handleGenerateIcon(artworkOnly = false) {
    const queryText = (genQuery || form.nama_id || "").trim();
    if (!queryText) {
      const msg = "Ketik nama benda terlebih dahulu untuk menggambar ilustrasi.";
      setFormNotice({ type: "error", text: msg });
      notify("error", msg);
      return;
    }
    setFormNotice(null);
    setGeneratingIcon(true);
    try {
      const res = await generateIconSuggestion(queryText, {
        mode: genMode,
        style_note: styleNote.trim(),
        artwork_only: artworkOnly || Boolean(editingId),
        existing_meta:
          artworkOnly || editingId
            ? {
                kode_hex: form.kode_hex,
                nama_id: form.nama_id || queryText,
                kata_utama: form.kata_utama || form.nama_id || queryText,
                nama_en: form.nama_en,
                ambigu: form.ambigu,
                sinonim: form.sinonim
                  .split(",")
                  .map((s) => s.trim())
                  .filter(Boolean),
                deskripsi_netral: form.deskripsi_netral,
                deskripsi_netral_en: form.deskripsi_netral_en,
                tag: form.tag
                  .split(",")
                  .map((t) => t.trim())
                  .filter(Boolean),
              }
            : undefined,
      });

      const s = res.suggestion;
      const lm = s.lisensi_meta;
      if (!artworkOnly && !editingId) {
        setForm({
          kode_hex: s.kode_hex || "",
          nama_id: s.nama_id || "",
          kata_utama: s.kata_utama || s.nama_id || "",
          ambigu: Boolean(s.ambigu),
          sinonim: (s.sinonim || []).join(", "),
          nama_en: s.nama_en || "",
          deskripsi_netral: s.deskripsi_netral || "",
          deskripsi_netral_en: s.deskripsi_netral_en || "",
          tag: (s.tag || []).join(", "),
          jenis_lisensi: lm?.jenis_lisensi || "original_inatechno",
          pemilik: lm?.pemilik || "INATECHNO",
          sumber: lm?.sumber || "Ilustrasi orisinal AI Editor Studio Main Yuk!",
          url_bukti_lisensi: lm?.url_bukti_lisensi || "",
          atribusi: lm?.atribusi || "Main Yuk by INATECHNO",
          prompt_sumber: lm?.prompt_sumber || queryText,
        });
      } else if (lm) {
        setForm((prev) => ({
          ...prev,
          jenis_lisensi: lm.jenis_lisensi || prev.jenis_lisensi,
          pemilik: lm.pemilik || prev.pemilik,
          sumber: lm.sumber || prev.sumber,
          url_bukti_lisensi: lm.url_bukti_lisensi ?? prev.url_bukti_lisensi,
          atribusi: lm.atribusi || prev.atribusi,
          prompt_sumber: lm.prompt_sumber || queryText,
        }));
      }

      if (res.artwork) {
        if (res.artwork.format === "png" && res.artwork.png_base64) {
          setPngBase64(res.artwork.png_base64);
          setSvgContent("");
          setArtworkLabel(
            `Kartun Animasi AI (PNG${res.artwork.model ? ` · ${res.artwork.model}` : ""})`
          );
        } else if (res.artwork.svg_content) {
          setSvgContent(res.artwork.svg_content);
          setPngBase64("");
          setArtworkLabel(
            `Kartun Animasi 2D AI (${res.artwork.model || "Gemini"})`
          );
        }
        const okMsg = `Ilustrasi kartun AI untuk '${s.nama_id || queryText}' selesai digambar! Klik "${
          editingId !== null ? "Simpan Perubahan" : "Simpan Ikon"
        }" untuk menyimpannya, atau klik "Gambar Ulang Variasi" untuk pose lain.`;
        setFormNotice({ type: "success", text: okMsg });
        notify("success", okMsg);
      } else {
        setSvgContent("");
        setPngBase64("");
        setArtworkLabel(`Twemoji (${s.kode_hex})`);
        const msg = res.already_exists
          ? `Detail ikon '${s.nama_id}' (${s.kode_hex}) ditemukan, namun kode ini sudah ada di katalog.`
          : `Detail ikon Twemoji '${s.nama_id}' (${s.kode_hex}) berhasil diisi${
              res.svg_cached ? " & SVG terunduh" : ""
            }. Periksa lalu klik Simpan Ikon.`;
        setFormNotice({ type: "success", text: msg });
        notify("success", msg);
      }
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.message : "Gagal menggambar ilustrasi AI.";
      setFormNotice({ type: "error", text: msg });
      notify("error", msg);
    } finally {
      setGeneratingIcon(false);
    }
  }

  async function handleIllustrateRow(icon: IconItem) {
    setIllustratingRowId(icon.id);
    try {
      const res = await illustrateExistingIcon(icon.id);
      setCacheVersions((prev) => ({
        ...prev,
        [icon.kode_hex]: Date.now(),
      }));
      if (res.icon) {
        onIconSaved?.(res.icon);
      }
      notify(
        "success",
        `Ikon "${icon.kata_utama || icon.nama_id}" berhasil diubah menjadi ilustrasi kartun animasi AI (${res.artwork.model || "Gemini"}).`
      );
      await onChanged();
    } catch (err) {
      notify(
        "error",
        err instanceof ApiError
          ? err.message
          : `Gagal menggambar kartun AI untuk "${icon.nama_id}".`
      );
    } finally {
      setIllustratingRowId(null);
    }
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const isPng =
      file.type === "image/png" || file.name.toLowerCase().endsWith(".png");
    const isSvg =
      file.type === "image/svg+xml" || file.name.toLowerCase().endsWith(".svg");

    if (isPng) {
      const dataUrl = await fileToBase64(file);
      const b64 = dataUrl.includes(",") ? dataUrl.split(",")[1] : dataUrl;
      setPngBase64(b64);
      setSvgContent("");
      setArtworkLabel(`Upload PNG: ${file.name}`);
    } else if (isSvg) {
      const text = await file.text();
      if (!text.toLowerCase().includes("<svg")) {
        onFeedback("error", "File yang diunggah bukan berkas SVG yang valid.");
        return;
      }
      setSvgContent(text);
      setPngBase64("");
      setArtworkLabel(`Upload SVG: ${file.name}`);
    } else {
      onFeedback("error", "Harap unggah file .svg atau .png.");
      return;
    }

    if (!form.kode_hex.trim()) {
      const slug = file.name
        .replace(/\.(svg|png)$/i, "")
        .toLowerCase()
        .replace(/[^a-z0-9_-]+/g, "_");
      setForm((prev) => ({
        ...prev,
        kode_hex: `custom_${slug || Date.now()}`,
      }));
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormNotice(null);
    setSaving(true);
    try {
      const payload = {
        kode_hex: form.kode_hex.trim().toLowerCase(),
        nama_id: form.nama_id.trim().toLowerCase(),
        kata_utama: (form.kata_utama || form.nama_id).trim().toLowerCase(),
        ambigu: Boolean(form.ambigu),
        sinonim: form.sinonim
          .split(",")
          .map((s) => s.trim().toLowerCase())
          .filter(Boolean),
        nama_en: form.nama_en.trim().toLowerCase(),
        deskripsi_netral: form.deskripsi_netral.trim(),
        deskripsi_netral_en: form.deskripsi_netral_en.trim(),
        tag: form.tag
          .split(",")
          .map((t) => t.trim().toLowerCase())
          .filter(Boolean),
        lisensi_meta: {
          jenis_lisensi: form.jenis_lisensi.trim() || "original_inatechno",
          pemilik: form.pemilik.trim() || "INATECHNO",
          sumber: form.sumber.trim(),
          url_bukti_lisensi: form.url_bukti_lisensi.trim(),
          atribusi: form.atribusi.trim(),
          prompt_sumber: form.prompt_sumber.trim(),
        },
        ...(svgContent ? { svg_content: svgContent } : {}),
        ...(pngBase64 ? { png_base64: pngBase64 } : {}),
      };

      const now = Date.now();
      if (editingId !== null) {
        const saved = await updateIcon(editingId, payload);
        setCacheVersions((prev) => ({
          ...prev,
          ...(editingOriginalHex ? { [editingOriginalHex]: now } : {}),
          [saved.kode_hex]: now,
        }));
        onIconSaved?.(saved);
        notify("success", `Perubahan pada ikon "${saved.nama_id}" berhasil disimpan.`);
      } else {
        const saved = await createIcon(payload);
        setCacheVersions((prev) => ({
          ...prev,
          [saved.kode_hex]: now,
        }));
        onIconSaved?.(saved);
        notify(
          "success",
          `Ilustrasi "${saved.nama_id}" berhasil ditambahkan ke katalog dan siap dipakai di soal!`
        );
      }
      resetForm();
      await onChanged();
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.message : "Gagal menyimpan data ikon.";
      setFormNotice({ type: "error", text: msg });
      notify("error", msg);
    } finally {
      setSaving(false);
    }
  }

  async function handleDownloadIconPng(kodeHex: string, namaId: string) {
    setDownloadingPngHex(kodeHex);
    try {
      const { filename, sha256 } = await downloadIconTransparentPng(
        kodeHex,
        namaId,
        1024
      );
      notify(
        "success",
        `PNG transparan 1024×1024 "${filename}" diunduh${
          sha256 ? ` (SHA-256: ${sha256.slice(0, 12)}...)` : ""
        }. Siap unggah ke Pustaka Ilustrasi CMS Live.`
      );
    } catch (err) {
      notify(
        "error",
        err instanceof ApiError
          ? err.message
          : "Gagal mengekspor PNG transparan 1024×1024."
      );
    } finally {
      setDownloadingPngHex(null);
    }
  }

  async function handleDelete(icon: IconItem) {
    setSaving(true);
    try {
      await deleteIcon(icon.id);
      notify("success", `Ikon "${icon.nama_id}" dihapus.`);
      await onChanged();
    } catch (err) {
      notify(
        "error",
        err instanceof ApiError ? err.message : "Gagal menghapus ikon."
      );
    } finally {
      setSaving(false);
    }
  }

  const hasPreview = Boolean(svgContent || pngBase64 || form.kode_hex);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search
            className="h-4 w-4 text-slate-400 absolute left-3 top-3"
            aria-hidden="true"
          />
          <label htmlFor="cari-ikon" className="sr-only">
            Cari ikon berdasarkan nama, sinonim, kode hex, atau tag
          </label>
          <input
            id="cari-ikon"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari ikon (nama, sinonim, kode hex, tag)..."
            className="w-full rounded-xl border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm"
          />
        </div>

        <button
          type="button"
          onClick={() => {
            if (showAddForm) {
              resetForm();
            } else {
              setEditingId(null);
              setForm(EMPTY_FORM);
              setSvgContent("");
              setPngBase64("");
              setArtworkLabel("");
              setGenMode("ai_cartoon");
              setShowAddForm(true);
            }
          }}
          className="inline-flex items-center gap-1.5 rounded-[10px] bg-studio-terracotta px-4 py-2 text-sm font-bold text-white hover:bg-studio-terracotta-dark"
        >
          {showAddForm ? (
            <>
              <X className="h-4 w-4" aria-hidden="true" />
              <span>Tutup Formulir</span>
            </>
          ) : (
            <>
              <Plus className="h-4 w-4 text-studio-lime" aria-hidden="true" />
              <span>Gambar Kartun AI / Tambah Ikon</span>
            </>
          )}
        </button>
      </div>

      {showAddForm && (
        <div
          className={
            editingId !== null
              ? "fixed inset-0 z-50 flex items-center justify-center bg-slate-900/55 p-4 backdrop-blur-[1px]"
              : ""
          }
          onClick={
            editingId !== null
              ? (e) => {
                  if (e.target === e.currentTarget && !saving && !generatingIcon) {
                    resetForm();
                  }
                }
              : undefined
          }
          role={editingId !== null ? "dialog" : undefined}
          aria-modal={editingId !== null ? true : undefined}
          aria-label={
            editingId !== null ? `Edit ikon ${form.kata_utama || form.nama_id}` : undefined
          }
        >
        <form
          ref={formRef}
          onSubmit={handleSubmit}
          className={
            editingId !== null
              ? "w-full max-w-4xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#DCE6CF] bg-[#F7FAF3] p-5 shadow-2xl space-y-4"
              : "rounded-2xl border border-[#DCE6CF] bg-studio-banner/60 p-5 space-y-4"
          }
        >
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-brand-ink">
                {editingId
                  ? `Edit & Gambar Ulang Kartun AI — "${form.kata_utama || form.nama_id}"`
                  : "Studio Gambar Ilustrasi Kartun Animasi AI"}
              </h3>
              <p className="text-xs text-studio-muted mt-0.5">
                AI menggambar sendiri ilustrasi kartun 2D bergaya animasi (bukan sekadar ikon emoji datar) dengan gradasi warna, highlight, dan outline kartun.
              </p>
            </div>
            <button
              type="button"
              onClick={resetForm}
              aria-label="Tutup formulir ikon"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Tutup</span>
            </button>
          </div>

          {formNotice && (
            <div
              role={formNotice.type === "error" ? "alert" : "status"}
              className={`rounded-xl border px-3.5 py-2.5 text-xs font-semibold ${
                formNotice.type === "error"
                  ? "border-rose-300 bg-rose-50 text-rose-900"
                  : "border-emerald-300 bg-emerald-50 text-emerald-950"
              }`}
            >
              {formNotice.text}
            </div>
          )}

          <div className="rounded-xl border border-[#D8E1D2] bg-white p-4 space-y-3.5">
            {!editingId && (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setGenMode("ai_cartoon")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold border transition-colors ${
                    genMode === "ai_cartoon"
                      ? "bg-[#103D34] text-white border-[#103D34]"
                      : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <Paintbrush className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                  <span>Gambar Kartun Animasi AI (Disarankan)</span>
                </button>
                <button
                  type="button"
                  onClick={() => setGenMode("twemoji")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold border transition-colors ${
                    genMode === "twemoji"
                      ? "bg-[#103D34] text-white border-[#103D34]"
                      : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <Search className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Cari Ikon Twemoji Standar</span>
                </button>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
              <div className="lg:col-span-8 space-y-3">
                <div className="flex flex-wrap items-end gap-2">
                  <div className="flex-1 min-w-[200px]">
                    <label
                      htmlFor="generate-icon-query"
                      className="block text-xs font-semibold text-brand-ink mb-1"
                    >
                      {genMode === "ai_cartoon"
                        ? "Objek / Karakter yang Ingin Digambar AI"
                        : "Cari Nama Benda di Twemoji"}
                    </label>
                    <input
                      id="generate-icon-query"
                      type="text"
                      value={genQuery}
                      onChange={(e) => setGenQuery(e.target.value)}
                      disabled={generatingIcon || saving}
                      placeholder="Contoh: udang lucu, becak, mangkok bakso, kucing oren, wayang, perahu..."
                      className="w-full rounded-lg border border-slate-300 bg-studio-input px-3 py-2 text-sm"
                    />
                  </div>
                  <button
                    type="button"
                    disabled={generatingIcon || saving || !(genQuery || form.nama_id).trim()}
                    onClick={() => handleGenerateIcon(false)}
                    className="min-h-[38px] inline-flex items-center gap-1.5 rounded-lg bg-studio-terracotta px-4 py-2 text-xs font-bold text-white hover:bg-studio-terracotta-dark disabled:opacity-50"
                  >
                    {generatingIcon ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        <span>AI sedang menggambar...</span>
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3.5 w-3.5 text-studio-lime" aria-hidden="true" />
                        <span>
                          {genMode === "ai_cartoon" ? "Gambar Kartun AI" : "Cari Twemoji"}
                        </span>
                      </>
                    )}
                  </button>
                </div>

                {genMode === "ai_cartoon" && (
                  <div className="space-y-2">
                    <label
                      htmlFor="cartoon-style-note"
                      className="block text-xs font-semibold text-slate-700"
                    >
                      Arahan Gaya Animasi (opsional)
                    </label>
                    <div className="flex flex-wrap gap-1.5">
                      {CARTOON_STYLE_PRESETS.map((preset) => (
                        <button
                          key={preset.label}
                          type="button"
                          onClick={() => setStyleNote(preset.prompt)}
                          className="rounded-full border border-[#D4DFC8] bg-[#F4F8EE] px-2.5 py-1 text-[11px] font-semibold text-[#103D34] hover:bg-[#E7F1DA]"
                        >
                          {preset.label}
                        </button>
                      ))}
                    </div>
                    <input
                      id="cartoon-style-note"
                      type="text"
                      value={styleNote}
                      onChange={(e) => setStyleNote(e.target.value)}
                      disabled={generatingIcon || saving}
                      placeholder="Contoh: warna merah cerah melengkung tersenyum dengan mata kartun besar..."
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                    />
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100">
                  <label className="inline-flex items-center gap-2 text-xs font-semibold text-brand-ink cursor-pointer">
                    <Upload className="h-3.5 w-3.5 text-studio-muted" aria-hidden="true" />
                    <span>Atau unggah gambar custom (.svg / .png):</span>
                    <input
                      type="file"
                      accept=".svg,.png,image/svg+xml,image/png"
                      onChange={handleFileUpload}
                      className="text-xs font-normal"
                    />
                  </label>
                </div>
              </div>

              {/* Panggung Pratinjau Ilustrasi di atas Latar Kartu Soal #FDE5C9 */}
              <div className="lg:col-span-4 flex flex-col items-center">
                <div className="w-full max-w-[200px] aspect-square rounded-2xl border-2 border-[#E5D3B3] bg-[#FDE5C9] flex items-center justify-center p-3 shadow-inner overflow-hidden">
                  {generatingIcon ? (
                    <div className="flex flex-col items-center gap-2 text-center px-2">
                      <Loader2 className="h-8 w-8 animate-spin text-studio-terracotta" />
                      <span className="text-[11px] font-semibold text-brand-ink">
                        AI sedang melukis kartun 2D...
                      </span>
                    </div>
                  ) : pngBase64 ? (
                    /* eslint-disable-next-line @next/next/no-img-element */
                    <img
                      src={`data:image/png;base64,${pngBase64}`}
                      alt={`Pratinjau kartun ${form.nama_id || genQuery}`}
                      className="h-full w-full object-contain"
                    />
                  ) : svgContent ? (
                    <div
                      className="h-full w-full flex items-center justify-center [&>svg]:h-full [&>svg]:w-full [&>svg]:max-h-[168px] [&>svg]:max-w-[168px]"
                      dangerouslySetInnerHTML={{ __html: svgContent }}
                    />
                  ) : hasPreview ? (
                    /* eslint-disable-next-line @next/next/no-img-element */
                    <img
                      src={
                        twemojiSvgUrl(form.kode_hex, cacheVersions[form.kode_hex]) || ""
                      }
                      alt={`Pratinjau ${form.nama_id || form.kode_hex}`}
                      className="h-36 w-36 object-contain"
                    />
                  ) : (
                    <div className="text-center text-xs text-amber-900/70 px-3">
                      <Paintbrush className="h-7 w-7 mx-auto mb-1.5 opacity-60" />
                      Pratinjau kartun animasi di latar kartu soal
                    </div>
                  )}
                </div>

                {artworkLabel && (
                  <span className="mt-1.5 text-[11px] font-semibold text-studio-muted text-center">
                    {artworkLabel}
                  </span>
                )}

                {genMode === "ai_cartoon" && (svgContent || pngBase64) && !generatingIcon && (
                  <button
                    type="button"
                    onClick={() => handleGenerateIcon(true)}
                    className="mt-2 inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-brand-ink hover:bg-slate-50"
                  >
                    <RefreshCw className="h-3 w-3" aria-hidden="true" />
                    <span>Gambar Ulang Variasi</span>
                  </button>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label
                htmlFor="icon-hex"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Kode Ikon / Slug *
              </label>
              <input
                id="icon-hex"
                type="text"
                value={form.kode_hex}
                onChange={(e) => setForm({ ...form, kode_hex: e.target.value })}
                placeholder="Contoh: ai_becak atau 1f990"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                required
              />
            </div>

            <div>
              <label
                htmlFor="icon-nama-id"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Kata Utama (Indonesia) *
              </label>
              <input
                id="icon-nama-id"
                type="text"
                value={form.nama_id}
                onChange={(e) =>
                  setForm({
                    ...form,
                    nama_id: e.target.value,
                    kata_utama: e.target.value,
                  })
                }
                placeholder="Contoh: becak"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                required
              />
            </div>

            <div className="flex items-end pb-2">
              <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.ambigu}
                  onChange={(e) => setForm({ ...form, ambigu: e.target.checked })}
                  className="rounded border-slate-300 text-brand-navy"
                />
                <span>Ikon ambigu (hanya untuk Sulit)</span>
              </label>
            </div>

            <div>
              <label
                htmlFor="icon-sinonim"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Sinonim (pisahkan koma)
              </label>
              <input
                id="icon-sinonim"
                type="text"
                value={form.sinonim}
                onChange={(e) => setForm({ ...form, sinonim: e.target.value })}
                placeholder="jam, waktu"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="icon-tag"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Tag (pisahkan koma)
              </label>
              <input
                id="icon-tag"
                type="text"
                value={form.tag}
                onChange={(e) => setForm({ ...form, tag: e.target.value })}
                placeholder="hewan, kartun_ai, makanan"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2">
              <label
                htmlFor="icon-desc-id"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Deskripsi Netral (ID) — tanpa menyebut nama benda *
              </label>
              <textarea
                id="icon-desc-id"
                rows={2}
                value={form.deskripsi_netral}
                onChange={(e) =>
                  setForm({ ...form, deskripsi_netral: e.target.value })
                }
                placeholder="Jelaskan bentuk, warna, dan bagian tanpa menyebut nama bendanya."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                required
              />
            </div>

            <div>
              <label
                htmlFor="icon-nama-en"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Nama Inggris
              </label>
              <input
                id="icon-nama-en"
                type="text"
                value={form.nama_en}
                onChange={(e) => setForm({ ...form, nama_en: e.target.value })}
                placeholder="pedicab"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="icon-desc-en"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Deskripsi Netral (EN)
              </label>
              <textarea
                id="icon-desc-en"
                rows={2}
                value={form.deskripsi_netral_en}
                onChange={(e) =>
                  setForm({ ...form, deskripsi_netral_en: e.target.value })
                }
                placeholder="Neutral visual description in English"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
          </div>

          <details className="rounded-xl border border-[#D8E1D2] bg-white px-3.5 py-2.5">
            <summary className="cursor-pointer list-none flex items-center justify-between gap-2 text-xs font-bold text-[#103D34]">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-[#24694F]" aria-hidden="true" />
                <span>
                  Lisensi &amp; Provenance Pustaka Ilustrasi ({form.jenis_lisensi} · {form.pemilik})
                </span>
              </span>
              <span className="text-[11px] font-normal text-slate-500">
                Klik untuk lihat / ubah
              </span>
            </summary>
            <div className="mt-3 pt-3 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label
                  htmlFor="icon-lisensi-jenis"
                  className="block font-semibold text-slate-700 mb-1"
                >
                  Jenis Lisensi
                </label>
                <select
                  id="icon-lisensi-jenis"
                  value={form.jenis_lisensi}
                  onChange={(e) =>
                    setForm({ ...form, jenis_lisensi: e.target.value })
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="original_inatechno">Original INATECHNO</option>
                  <option value="cc_by_4">CC BY 4.0 (Twemoji / Atribusi)</option>
                  <option value="public_domain">Domain Publik (CC0)</option>
                  <option value="licensed_external">Berlisensi Eksternal</option>
                </select>
              </div>
              <div>
                <label
                  htmlFor="icon-lisensi-pemilik"
                  className="block font-semibold text-slate-700 mb-1"
                >
                  Pemilik / Kreator
                </label>
                <input
                  id="icon-lisensi-pemilik"
                  type="text"
                  value={form.pemilik}
                  onChange={(e) => setForm({ ...form, pemilik: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div className="sm:col-span-2">
                <label
                  htmlFor="icon-lisensi-sumber"
                  className="block font-semibold text-slate-700 mb-1"
                >
                  Sumber / Provenance (Prompt &amp; Catatan)
                </label>
                <input
                  id="icon-lisensi-sumber"
                  type="text"
                  value={form.sumber}
                  onChange={(e) => setForm({ ...form, sumber: e.target.value })}
                  placeholder="Catatan sumber karya sendiri / model AI & prompt"
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label
                  htmlFor="icon-lisensi-url"
                  className="block font-semibold text-slate-700 mb-1"
                >
                  URL Bukti Lisensi
                </label>
                <input
                  id="icon-lisensi-url"
                  type="url"
                  value={form.url_bukti_lisensi}
                  onChange={(e) =>
                    setForm({ ...form, url_bukti_lisensi: e.target.value })
                  }
                  placeholder="https://..."
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label
                  htmlFor="icon-lisensi-atribusi"
                  className="block font-semibold text-slate-700 mb-1"
                >
                  Atribusi
                </label>
                <input
                  id="icon-lisensi-atribusi"
                  type="text"
                  value={form.atribusi}
                  onChange={(e) => setForm({ ...form, atribusi: e.target.value })}
                  placeholder="Main Yuk by INATECHNO"
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
            </div>
          </details>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={resetForm}
              className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={saving || generatingIcon}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-green-dark px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {saving
                  ? "Menyimpan..."
                  : editingId !== null
                    ? "Simpan Perubahan"
                    : "Simpan Ikon"}
              </span>
            </button>
          </div>
        </form>
        </div>
      )}

      <div className="text-xs text-slate-600 flex flex-wrap items-center justify-between gap-2">
        <span>
          Menampilkan <strong>{filtered.length}</strong> dari{" "}
          <strong>{icons.length}</strong> ikon.
        </span>
        <span>
          Sumber ilustrasi: <strong>Kartun Animasi AI</strong> &amp;{" "}
          <strong>Twemoji</strong> (lisensi{" "}
          <a
            href="https://creativecommons.org/licenses/by/4.0/"
            target="_blank"
            rel="noreferrer"
            className="text-brand-navy underline"
          >
            CC-BY 4.0
          </a>
          ). Klik tombol <strong>Kartun AI</strong> pada baris mana pun untuk menggambar ulang ikon jadi gaya animasi 2D.
        </span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full text-left text-xs sm:text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
            <tr>
              <th scope="col" className="px-3 py-2.5">Ilustrasi</th>
              <th scope="col" className="px-3 py-2.5">Nama &amp; Sinonim</th>
              <th scope="col" className="px-3 py-2.5">Deskripsi Netral</th>
              <th scope="col" className="px-3 py-2.5">Tag</th>
              <th scope="col" className="px-3 py-2.5 text-right">Aksi</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.map((ic) => {
              const isCartoonRow =
                ic.kode_hex.startsWith("ai_") ||
                (ic.tag || []).includes("kartun_ai");
              const isRowDrawing = illustratingRowId === ic.id;
              return (
                <tr key={ic.id} className="hover:bg-slate-50/70">
                  <td className="px-3 py-2.5 whitespace-nowrap">
                    <div className="flex items-center gap-2.5">
                      <div className="h-10 w-10 rounded-lg bg-[#FDE5C9] border border-[#E6D7BC] flex items-center justify-center p-1 overflow-hidden">
                        {isRowDrawing ? (
                          <Loader2 className="h-4 w-4 animate-spin text-studio-terracotta" />
                        ) : (
                          /* eslint-disable-next-line @next/next/no-img-element */
                          <img
                            src={
                              twemojiSvgUrl(
                                ic.kode_hex,
                                cacheVersions[ic.kode_hex]
                              ) || ""
                            }
                            alt={ic.nama_id}
                            className="h-8 w-8 object-contain"
                            loading="lazy"
                          />
                        )}
                      </div>
                      <div className="flex flex-col">
                        <code className="text-[11px] text-slate-500">
                          {ic.kode_hex}
                        </code>
                        <div className="flex flex-wrap items-center gap-1 mt-0.5">
                          {isCartoonRow && (
                            <span className="inline-flex w-fit items-center gap-0.5 rounded bg-[#EAF4DC] border border-[#C8DFA8] px-1.5 py-0.5 text-[10px] font-bold text-[#103D34]">
                              Kartun AI
                            </span>
                          )}
                          {ic.lisensi_meta?.jenis_lisensi && (
                            <span
                              title={ic.lisensi_meta.sumber || ic.lisensi_meta.pemilik}
                              className="inline-flex w-fit items-center rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600"
                            >
                              {ic.lisensi_meta.jenis_lisensi}
                            </span>
                          )}
                        </div>
                        {ic.sha256 && (
                          <code
                            title={`SHA-256: ${ic.sha256}`}
                            className="text-[9px] text-slate-400 mt-0.5"
                          >
                            SHA {ic.sha256.slice(0, 10)}…
                          </code>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-brand-ink">
                        {ic.kata_utama || ic.nama_id}
                      </span>
                      {ic.ambigu && (
                        <span className="rounded bg-amber-100 border border-amber-300 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">
                          Ambigu
                        </span>
                      )}
                    </div>
                    {ic.sinonim.length > 0 && (
                      <div className="text-xs text-slate-500">
                        Sinonim: {ic.sinonim.join(", ")}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-xs text-slate-700 max-w-md">
                    {ic.deskripsi_netral}
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="flex flex-wrap gap-1">
                      {ic.tag.map((t) => (
                        <span
                          key={t}
                          className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700"
                        >
                          {t}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-3 py-2.5 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        disabled={isRowDrawing || saving || illustratingRowId !== null}
                        onClick={() => handleIllustrateRow(ic)}
                        title="Gambar ulang ikon ini menjadi ilustrasi kartun animasi 2D buatan AI"
                        className="inline-flex items-center gap-1 rounded-md border border-[#C8DFA8] bg-[#F4F8EE] px-2 py-1 text-[11px] font-bold text-[#103D34] hover:bg-[#E7F1DA] disabled:opacity-50"
                      >
                        {isRowDrawing ? (
                          <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                        ) : (
                          <Wand2 className="h-3 w-3" aria-hidden="true" />
                        )}
                        <span>Kartun AI</span>
                      </button>
                      <button
                        type="button"
                        disabled={downloadingPngHex === ic.kode_hex || saving}
                        onClick={() => handleDownloadIconPng(ic.kode_hex, ic.nama_id)}
                        title="Unduh PNG transparan 1024×1024 (< 2 MiB) siap unggah ke Pustaka Ilustrasi CMS Live"
                        aria-label={`Unduh PNG transparan ${ic.nama_id}`}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-[#103D34] hover:bg-[#F1F7EC] disabled:opacity-50"
                      >
                        {downloadingPngHex === ic.kode_hex ? (
                          <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                        ) : (
                          <Download className="h-3 w-3" aria-hidden="true" />
                        )}
                        <span>PNG</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => startEdit(ic)}
                        title={`Edit detail atau gambar ikon ${ic.nama_id}`}
                        aria-label={`Edit ikon ${ic.nama_id}`}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-brand-navy hover:bg-brand-navy-light"
                      >
                        <Edit2 className="h-3 w-3" aria-hidden="true" />
                        <span>Edit</span>
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleDelete(ic)}
                        aria-label={`Hapus ikon ${ic.nama_id}`}
                        className="rounded-md border border-rose-200 p-1.5 text-rose-700 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {toast && (
        <div
          role={toast.type === "error" ? "alert" : "status"}
          className={`fixed bottom-5 right-5 z-[60] max-w-md rounded-xl border px-4 py-3 text-xs sm:text-sm font-semibold shadow-lg ${
            toast.type === "error"
              ? "border-rose-300 bg-rose-50 text-rose-900"
              : "border-emerald-300 bg-emerald-50 text-emerald-950"
          }`}
        >
          <div className="flex items-start justify-between gap-3">
            <span>{toast.text}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              aria-label="Tutup notifikasi"
              className="opacity-70 hover:opacity-100"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
