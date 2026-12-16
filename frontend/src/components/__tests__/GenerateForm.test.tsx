import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { GenerateForm } from "../GenerateForm";
import type { PackageItem } from "@/lib/types";

const SAMPLE_PACKAGES: PackageItem[] = [
  {
    id: 1,
    nama: "Tebak Peribahasa Populer",
    jumlah_soal: 10,
    komposisi: { Mudah: 4, Sedang: 4, Sulit: 2 },
    batas_huruf: 17,
    kata_min: 2,
    kata_maks: 4,
    bahasa_konten: "id",
    kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
    latest_volume: 4,
    next_volume: "Vol. 5",
  },
  {
    id: 2,
    nama: "English - Beginner",
    jumlah_soal: 10,
    komposisi: { Mudah: 4, Sedang: 4, Sulit: 2 },
    batas_huruf: 20,
    kata_min: 2,
    kata_maks: 5,
    bahasa_konten: "en",
    kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
    latest_volume: 37,
    next_volume: "Vol. 38",
  },
  {
    id: 3,
    nama: "Minangkabau — Kata Sehari-hari",
    jumlah_soal: 10,
    komposisi: { Mudah: 4, Sedang: 4, Sulit: 2 },
    batas_huruf: 17,
    kata_min: 1,
    kata_maks: 3,
    bahasa_konten: "min",
    kesulitan_diizinkan: ["Mudah", "Sedang", "Sulit"],
    latest_volume: 0,
    next_volume: "Vol. 1",
  },
];

describe("GenerateForm (Layar 1 Atur Ketentuan)", () => {
  it("default 2 bab = 20 soal dan menghitung sisa 7 soal menjadi 4 Mudah, 3 Sedang, 0 Sulit", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    expect(screen.getByText("Ketentuan Paket")).toBeInTheDocument();
    expect(screen.getByText("≤ 17 huruf")).toBeInTheDocument();
    expect(screen.getByText("2 sampai 4 kata")).toBeInTheDocument();

    // Default 2 bab x 10 soal = 20 soal (8/8/4)
    const jumlahInput = screen.getByLabelText("Total Jumlah Soal") as HTMLInputElement;
    expect(jumlahInput.value).toBe("20");
    expect((screen.getByLabelText("Mudah") as HTMLInputElement).value).toBe("8");
    expect((screen.getByLabelText("Sedang") as HTMLInputElement).value).toBe("8");
    expect((screen.getByLabelText("Sulit") as HTMLInputElement).value).toBe("4");

    // Uji sisa 7 soal -> 4 Mudah, 3 Sedang, 0 Sulit
    fireEvent.change(jumlahInput, { target: { value: "7" } });
    expect((screen.getByLabelText("Mudah") as HTMLInputElement).value).toBe("4");
    expect((screen.getByLabelText("Sedang") as HTMLInputElement).value).toBe("3");
    expect((screen.getByLabelText("Sulit") as HTMLInputElement).value).toBe("0");
  });

  it("memfilter daftar paket berdasarkan Bahasa (Indonesia, English, Minangkabau)", () => {
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );

    fireEvent.change(screen.getByLabelText("Bahasa"), {
      target: { value: "min" },
    });
    const pkgSelect = screen.getByLabelText("Pilih Seri Paket") as HTMLSelectElement;
    expect(pkgSelect.options).toHaveLength(1);
    expect(pkgSelect.options[0].textContent).toContain("Minangkabau");
  });

  it("menolak submit bila total komposisi tidak sama dengan jumlah soal", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    fireEvent.change(screen.getByLabelText("Mudah"), { target: { value: "12" } });
    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Total komposisi kesulitan (24) harus sama dengan jumlah soal (20)."
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("mengirim payload volume 2 bab x 10 soal (20 soal) saat tombol Generate diklik", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    fireEvent.change(screen.getByLabelText("Tema Soal"), {
      target: { value: "Peribahasa Klasik" },
    });
    fireEvent.change(screen.getByLabelText("Nama / Nomor Volume"), {
      target: { value: "Vol. 5" },
    });
    fireEvent.click(screen.getByRole("button", { name: /\+ Ramah semua umur/i }));
    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));

    expect(onSubmit).toHaveBeenCalledWith({
      paket_id: 1,
      tema: "Peribahasa Klasik",
      nama_volume: "Vol. 5",
      jenis_konten: "paket_volume",
      kategori_slug: "",
      lisensi_meta: {
        jenis_lisensi: "original_inatechno",
        pemilik: "INATECHNO",
        sumber: "AI Editor Studio Main Yuk!",
        url_bukti_lisensi: "",
        atribusi: "Main Yuk by INATECHNO",
      },
      jumlah: 20,
      jumlah_bab: 2,
      catatan: "Gunakan kosakata akrab yang mudah dikenali semua umur.",
      bahasa: "id",
      komposisi: { Mudah: 8, Sedang: 8, Sulit: 4 },
      gaya_warna_ikon: "natural",
      gaya_soal: "mixed",
    });
  });

  it("mendukung 4 target konten Main Yuk Live (Liga Mingguan 5 soal & Main Langsung 6 kategori)", () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={onSubmit}
      />
    );

    // Pilih mode Liga Mingguan -> otomatis 5 soal (1 bab)
    fireEvent.click(screen.getByRole("button", { name: /Liga Mingguan/i }));
    const jumlahInput = screen.getByLabelText("Total Jumlah Soal") as HTMLInputElement;
    expect(jumlahInput.value).toBe("5");

    // Pilih mode Main Langsung -> tampil 6 kategori resmi dan kirim kategori_slug="foods"
    fireEvent.click(screen.getByRole("button", { name: /Main Langsung/i }));
    expect(screen.getByRole("button", { name: /Tebak Kota/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Tebak Makanan/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Tebak Benda/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Tebak Ungkapan/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Campuran/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Minang/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Tebak Makanan/i }));
    fireEvent.click(screen.getByRole("button", { name: /Generate Soal/i }));

    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        jenis_konten: "main_langsung",
        kategori_slug: "foods",
        jumlah: 10,
        jumlah_bab: 1,
      })
    );
  });

  it("otomatis lanjut nomor volume sesuai paket terpilih & menampilkan timer saat submitting", () => {
    const { rerender } = render(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={false}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );

    const volInput = screen.getByLabelText("Nama / Nomor Volume") as HTMLInputElement;
    expect(volInput.value).toBe("Vol. 5");

    fireEvent.change(screen.getByLabelText("Pilih Seri Paket"), {
      target: { value: "2" },
    });
    expect(volInput.value).toBe("Vol. 38");

    rerender(
      <GenerateForm
        packages={SAMPLE_PACKAGES}
        submitting={true}
        error={null}
        onSubmit={vi.fn().mockResolvedValue(undefined)}
      />
    );
    expect(screen.getByText(/Waktu berjalan:/i)).toBeInTheDocument();
  });
});
