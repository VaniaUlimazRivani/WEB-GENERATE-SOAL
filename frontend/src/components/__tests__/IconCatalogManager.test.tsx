import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { IconCatalogManager } from "../IconCatalogManager";
import type { IconItem } from "@/lib/types";

const mockUpdateIcon = vi.fn();
const mockCreateIcon = vi.fn();
const mockDeleteIcon = vi.fn();
const mockGenerateIconSuggestion = vi.fn();
const mockIllustrateExistingIcon = vi.fn();

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    updateIcon: (...args: unknown[]) => mockUpdateIcon(...args),
    createIcon: (...args: unknown[]) => mockCreateIcon(...args),
    deleteIcon: (...args: unknown[]) => mockDeleteIcon(...args),
    generateIconSuggestion: (...args: unknown[]) => mockGenerateIconSuggestion(...args),
    illustrateExistingIcon: (...args: unknown[]) => mockIllustrateExistingIcon(...args),
  };
});

const SAMPLE_ICONS: IconItem[] = [
  {
    id: 133,
    kode_hex: "ai_truk",
    nama_id: "truk",
    kata_utama: "truk",
    ambigu: false,
    sinonim: ["pickup"],
    nama_en: "truck",
    deskripsi_netral: "kendaraan besar dengan bak terbuka di belakang",
    deskripsi_netral_en: "a large vehicle with an open cargo bed",
    tag: ["kendaraan", "kartun_ai"],
  },
];

describe("IconCatalogManager (Edit & Simpan Ikon)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("membuka dialog edit, menyimpan perubahan lewat PATCH, dan memperbarui state", async () => {
    const savedIcon: IconItem = {
      ...SAMPLE_ICONS[0],
      nama_id: "truk_biru",
      kata_utama: "truk_biru",
      sinonim: ["mobil_bak", "pickup"],
      deskripsi_netral: "kendaraan biru besar dengan bak kargo",
      ambigu: true,
    };
    mockUpdateIcon.mockResolvedValueOnce(savedIcon);

    const onChanged = vi.fn().mockResolvedValue(undefined);
    const onIconSaved = vi.fn();
    const onFeedback = vi.fn();

    render(
      <IconCatalogManager
        icons={SAMPLE_ICONS}
        onChanged={onChanged}
        onIconSaved={onIconSaved}
        onFeedback={onFeedback}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Edit ikon truk/i }));

    // Modal edit langsung muncul dengan data awal
    const dialog = screen.getByRole("dialog");
    expect(dialog).toBeInTheDocument();

    const namaInput = within(dialog).getByLabelText(/Kata Utama \(Indonesia\)/i);
    fireEvent.change(namaInput, { target: { value: "truk_biru" } });

    const sinonimInput = within(dialog).getByLabelText(/Sinonim \(pisahkan koma\)/i);
    fireEvent.change(sinonimInput, { target: { value: "mobil_bak, pickup" } });

    const descInput = within(dialog).getByLabelText(/Deskripsi Netral \(ID\)/i);
    fireEvent.change(descInput, {
      target: { value: "kendaraan biru besar dengan bak kargo" },
    });

    const ambiguCheckbox = within(dialog).getByRole("checkbox", {
      name: /Ikon ambigu/i,
    });
    fireEvent.click(ambiguCheckbox);

    fireEvent.click(within(dialog).getByRole("button", { name: /Simpan Perubahan/i }));

    await waitFor(() => {
      expect(mockUpdateIcon).toHaveBeenCalledWith(
        133,
        expect.objectContaining({
          kode_hex: "ai_truk",
          nama_id: "truk_biru",
          kata_utama: "truk_biru",
          ambigu: true,
          sinonim: ["mobil_bak", "pickup"],
          deskripsi_netral: "kendaraan biru besar dengan bak kargo",
        })
      );
    });

    await waitFor(() => {
      expect(onIconSaved).toHaveBeenCalledWith(savedIcon);
      expect(onChanged).toHaveBeenCalled();
    });
  });

  it("menampilkan galat langsung di dalam modal bila penyimpanan gagal", async () => {
    mockUpdateIcon.mockRejectedValueOnce(new Error("Gagal menyimpan ke server"));

    render(
      <IconCatalogManager
        icons={SAMPLE_ICONS}
        onChanged={vi.fn().mockResolvedValue(undefined)}
        onFeedback={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Edit ikon truk/i }));
    fireEvent.click(screen.getByRole("button", { name: /Simpan Perubahan/i }));

    await waitFor(() => {
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(screen.getAllByText(/Gagal menyimpan/i).length).toBeGreaterThan(0);
    });
  });
});
