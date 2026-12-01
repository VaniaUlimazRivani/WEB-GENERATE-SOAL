import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DraftCard } from "../DraftCard";
import type { DraftItem, IconItem } from "@/lib/types";

const SAMPLE_ICONS: IconItem[] = [
  {
    id: 1,
    kode_hex: "1f338",
    nama_id: "bunga",
    kata_utama: "bunga",
    ambigu: false,
    sinonim: ["kembang"],
    nama_en: "blossom",
    deskripsi_netral: "kelopak merah berkelopak lima dengan pusat kecil di tengah",
    deskripsi_netral_en: "a five-petaled red blossom",
    tag: ["alam"],
  },
  {
    id: 2,
    kode_hex: "1f410",
    nama_id: "kambing",
    kata_utama: "kambing",
    ambigu: false,
    sinonim: ["domba"],
    nama_en: "goat",
    deskripsi_netral: "hewan berkaki empat bertanduk melengkung",
    deskripsi_netral_en: "a four-legged horned animal",
    tag: ["hewan"],
  },
];

const ICONS_BY_ID: Record<number, IconItem> = {
  1: SAMPLE_ICONS[0],
  2: SAMPLE_ICONS[1],
};

function makeDraft(overrides: Partial<DraftItem> = {}): DraftItem {
  return {
    id: 101,
    job_id: 1,
    urutan: 1,
    jawaban_utama: "BUNGA KAMBOJA",
    jumlah_huruf: 12,
    jumlah_kata: 2,
    deskripsi_visual:
      "Di kiri atas ada kelopak merah berkelopak lima. Di kanan atas ada hewan berkaki empat bertanduk melengkung dengan balon ucapan berisi huruf ING yang dicoret. Di bawah ada tulisan OJA.",
    kesulitan: "Sedang",
    kesulitan_skor: 9,
    kesulitan_manual: false,
    varian_jawaban: [],
    petunjuk: "Tanaman hias harum berkelopak putih kekuningan di taman.",
    penjelasan:
      "Gambar bunga adalah BUNGA. Gambar kambing adalah KAMBING; huruf ING dicoret menjadi KAMB. Ditambah huruf OJA. Digabung: BUNGA KAMBOJA.",
    rebus: [
      { tipe: "ikon", kode_hex: "1f338", kata: "BUNGA", coret: null, ikon_id: 1 },
      { tipe: "ikon", kode_hex: "1f410", kata: "KAMBING", coret: "ING", ikon_id: 2 },
      { tipe: "huruf", teks: "OJA" },
    ],
    gambar_path: null,
    warna_latar: "#FDE5C9",
    gambar_status: "otomatis",
    validasi: {
      status: "lolos",
      bisa_disetujui: true,
      huruf: 12,
      kata: 2,
      duplikat: false,
      bocor: false,
      aturan: {},
      pesan: [],
    },
    status: "draf",
    ...overrides,
  };
}

describe("DraftCard (Layar 2 Periksa Draf - Gaya 2x2)", () => {
  it("menonaktifkan tombol Setujui ketika soal gagal validasi", () => {
    const failedDraft = makeDraft({
      validasi: {
        status: "gagal",
        bisa_disetujui: false,
        huruf: 12,
        kata: 2,
        duplikat: false,
        bocor: true,
        aturan: {
          kebocoran_teks: {
            status: "gagal",
            pesan: "Petunjuk membocorkan kata jawaban 'BUNGA'.",
          },
        },
        pesan: ["Petunjuk membocorkan kata jawaban 'BUNGA'."],
      },
    });

    render(
      <DraftCard
        draft={failedDraft}
        allowedDifficulties={["Mudah", "Sedang", "Sulit"]}
        icons={SAMPLE_ICONS}
        iconsById={ICONS_BY_ID}
        onSaveEdit={vi.fn().mockResolvedValue(undefined)}
        onApprove={vi.fn().mockResolvedValue(undefined)}
        onReject={vi.fn().mockResolvedValue(undefined)}
        onRegenerate={vi.fn().mockResolvedValue(undefined)}
      />
    );

    expect(screen.getByRole("button", { name: /^Setujui$/i })).toBeDisabled();
    expect(screen.getByText("Gagal validasi")).toBeInTheDocument();
  });

  it("mendukung edit inline dan menyimpan perubahan untuk validasi ulang", async () => {
    const onSaveEdit = vi.fn().mockResolvedValue(undefined);
    render(
      <DraftCard
        draft={makeDraft()}
        allowedDifficulties={["Mudah", "Sedang", "Sulit"]}
        icons={SAMPLE_ICONS}
        iconsById={ICONS_BY_ID}
        onSaveEdit={onSaveEdit}
        onApprove={vi.fn().mockResolvedValue(undefined)}
        onReject={vi.fn().mockResolvedValue(undefined)}
        onRegenerate={vi.fn().mockResolvedValue(undefined)}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /^Edit$/i }));
    fireEvent.change(screen.getByLabelText(/Petunjuk/i), {
      target: { value: "Tanaman hias tropis beraroma lembut." },
    });
    fireEvent.click(
      screen.getByRole("button", { name: /Simpan & Validasi Ulang/i })
    );

    await waitFor(() => {
      expect(onSaveEdit).toHaveBeenCalledWith(
        101,
        expect.objectContaining({
          petunjuk: "Tanaman hias tropis beraroma lembut.",
        })
      );
    });
  });

  it("menyediakan penyusun rebus manual 3 sel (ikon + balon coretan + sel huruf)", async () => {
    const onSaveEdit = vi.fn().mockResolvedValue(undefined);
    const manualDraft = makeDraft({
      rebus: [],
      gambar_status: "butuh_susunan_manual",
      validasi: {
        status: "gagal",
        bisa_disetujui: false,
        huruf: 12,
        kata: 2,
        duplikat: false,
        bocor: false,
        aturan: {
          aturan_rebus: {
            status: "gagal",
            pesan: "Soal belum memiliki susunan sel rebus; butuh susunan manual.",
          },
        },
        pesan: ["Soal belum memiliki susunan sel rebus; butuh susunan manual."],
      },
    });

    render(
      <DraftCard
        draft={manualDraft}
        allowedDifficulties={["Mudah", "Sedang", "Sulit"]}
        icons={SAMPLE_ICONS}
        iconsById={ICONS_BY_ID}
        onSaveEdit={onSaveEdit}
        onApprove={vi.fn().mockResolvedValue(undefined)}
        onReject={vi.fn().mockResolvedValue(undefined)}
        onRegenerate={vi.fn().mockResolvedValue(undefined)}
      />
    );

    expect(screen.getByText("Butuh Susunan Manual")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Susun Rebus Manual/i }));

    fireEvent.change(screen.getByLabelText("Pilih ikon ke-1"), {
      target: { value: "1" },
    });
    fireEvent.change(screen.getByLabelText("Pilih ikon ke-2"), {
      target: { value: "2" },
    });
    const coretInputs = screen.getAllByPlaceholderText(/Kosongkan jika polos/i);
    fireEvent.change(coretInputs[1], { target: { value: "ING" } });

    const hurufInput = screen.getByPlaceholderText(/Contoh: OJA atau K/i);
    fireEvent.change(hurufInput, { target: { value: "OJA" } });

    expect(screen.getAllByText("BUNGAKAMBOJA")).toHaveLength(2);
    fireEvent.click(
      screen.getByRole("button", { name: /Simpan Susunan & Validasi/i })
    );

    await waitFor(() => {
      expect(onSaveEdit).toHaveBeenCalledWith(
        101,
        expect.objectContaining({
          auto_build_texts: true,
          rebus: [
            { tipe: "ikon", kode_hex: "1f338", kata: "BUNGA", coret: null, ikon_id: 1 },
            { tipe: "ikon", kode_hex: "1f410", kata: "KAMBING", coret: "ING", ikon_id: 2 },
            { tipe: "huruf", teks: "OJA" },
          ],
        })
      );
    });
  });

  it("menampilkan pratinjau PNG 980x780 dan tombol Unduh PNG", () => {
    const onDownload = vi.fn().mockResolvedValue(undefined);
    render(
      <DraftCard
        draft={makeDraft({
          gambar_path: "/tmp/bunga_kamboja.png",
          warna_latar: "#FDE5C9",
        })}
        allowedDifficulties={["Mudah", "Sedang", "Sulit"]}
        icons={SAMPLE_ICONS}
        iconsById={ICONS_BY_ID}
        onSaveEdit={vi.fn().mockResolvedValue(undefined)}
        onApprove={vi.fn().mockResolvedValue(undefined)}
        onReject={vi.fn().mockResolvedValue(undefined)}
        onRegenerate={vi.fn().mockResolvedValue(undefined)}
        onDownloadImage={onDownload}
      />
    );

    const img = screen.getByAltText(
      "Kartu soal rebus BUNGA KAMBOJA"
    ) as HTMLImageElement;
    expect(img.src).toContain("/api/backend/drafts/101/image");

    fireEvent.click(screen.getByRole("button", { name: /Unduh PNG/i }));
    expect(onDownload).toHaveBeenCalledWith(101, "BUNGA KAMBOJA");
  });

  it("menampilkan tombol Pindah Paket / Vol serta mempertahankan tombol Setujui dan Tolak", () => {
    const onOpenMoveVolume = vi.fn();
    const draft = makeDraft();
    render(
      <DraftCard
        draft={draft}
        allowedDifficulties={["Mudah", "Sedang", "Sulit"]}
        icons={SAMPLE_ICONS}
        iconsById={ICONS_BY_ID}
        onOpenMoveVolume={onOpenMoveVolume}
        onSaveEdit={vi.fn().mockResolvedValue(undefined)}
        onApprove={vi.fn().mockResolvedValue(undefined)}
        onReject={vi.fn().mockResolvedValue(undefined)}
        onRegenerate={vi.fn().mockResolvedValue(undefined)}
      />
    );

    const moveBtn = screen.getByRole("button", { name: /Pindah Paket \/ Vol/i });
    expect(moveBtn).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Setujui$/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Tolak$/i })).toBeInTheDocument();

    fireEvent.click(moveBtn);
    expect(onOpenMoveVolume).toHaveBeenCalledWith(draft);
  });
});
