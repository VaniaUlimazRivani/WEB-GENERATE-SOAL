"""Tes end-to-end REST API (auth, packages, generate, edit, approve, reject, regenerate, export, import)."""

from __future__ import annotations

import csv
import io
import json


def test_protected_endpoints_require_jwt(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/packages").status_code == 401
    assert client.post("/api/generate", json={}).status_code == 401


def test_seed_package_and_icons_via_api(client, auth_headers):
    resp = client.get("/api/packages", headers=auth_headers)
    assert resp.status_code == 200
    packages = resp.get_json()["packages"]
    assert len(packages) >= 1

    pkg = packages[0]
    assert pkg["nama"] == "Tebak Peribahasa Populer"
    assert pkg["jumlah_soal"] == 10
    assert pkg["komposisi"] == {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assert pkg["batas_huruf"] == 17
    assert pkg["kata_min"] == 2
    assert pkg["kata_maks"] == 4
    assert pkg["bahasa_konten"] == "id"

    resp_detail = client.get(f"/api/packages/{pkg['id']}", headers=auth_headers)
    assert resp_detail.status_code == 200
    assert resp_detail.get_json()["nama"] == "Tebak Peribahasa Populer"

    resp_icons = client.get("/api/icons", headers=auth_headers)
    assert resp_icons.status_code == 200
    assert resp_icons.get_json()["total"] >= 110


def test_full_generate_review_approve_export_and_send_workflow(client, auth_headers):
    pkg_id = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]

    # 1. Impor soal eksisting lewat CSV terlebih dahulu
    csv_payload = "jawaban,paket_id,sumber\nANGIN LALU,1,admin\n"
    imp_resp = client.post(
        "/api/existing-questions/import",
        headers=auth_headers,
        data={"file": (io.BytesIO(csv_payload.encode("utf-8")), "existing.csv")},
        content_type="multipart/form-data",
    )
    assert imp_resp.status_code == 200
    assert imp_resp.get_json()["diimpor"] == 1

    # 2. Generate 10 soal (memakai MockLLMProvider)
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": pkg_id,
            "tema": "Peribahasa Nusantara",
            "jumlah": 10,
            "catatan": "Hindari istilah sulit",
            "bahasa": "id",
        },
    )
    assert gen_resp.status_code == 201
    gen_data = gen_resp.get_json()
    job = gen_data["job"]
    drafts = job["drafts"]
    assert len(drafts) == 10
    assert gen_data["ringkasan"]["target_komposisi"] == {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assert gen_data["ringkasan"]["komposisi_draf"]["terpenuhi"] is True

    # Pastikan jawaban eksisting "ANGIN LALU" tidak muncul
    assert all(d["jawaban_utama"] != "ANGIN LALU" for d in drafts)

    # 3. Cek GET /api/jobs/{id} dan GET /api/drafts?job_id=...
    assert client.get(f"/api/jobs/{job['id']}", headers=auth_headers).status_code == 200
    list_drafts_resp = client.get(f"/api/drafts?job_id={job['id']}", headers=auth_headers)
    assert list_drafts_resp.status_code == 200
    assert len(list_drafts_resp.get_json()["drafts"]) == 10

    # 4. Uji blokir persetujuan bila soal gagal validasi (buat petunjuk bocor lewat PATCH)
    first_valid = next(d for d in drafts if d["validasi"].get("bisa_disetujui"))
    leaked_word = first_valid["jawaban_utama"].split()[0]
    patch_fail = client.patch(
        f"/api/drafts/{first_valid['id']}",
        headers=auth_headers,
        json={"petunjuk": f"Ini petunjuk yang menyebut {leaked_word} secara langsung."},
    )
    assert patch_fail.status_code == 200
    assert patch_fail.get_json()["draft"]["validasi"]["bocor"] is True
    assert patch_fail.get_json()["draft"]["validasi"]["bisa_disetujui"] is False

    approve_blocked = client.post(
        f"/api/drafts/{first_valid['id']}/approve", headers=auth_headers
    )
    assert approve_blocked.status_code == 400

    # 5. Perbaiki petunjuk dan tambahkan varian yang valid -> setujui berhasil
    patch_fix = client.patch(
        f"/api/drafts/{first_valid['id']}",
        headers=auth_headers,
        json={
            "petunjuk": "Ungkapan kiasan populer tentang sikap manusia dalam kehidupan.",
            "varian_jawaban": [first_valid["jawaban_utama"].replace(" ", "-")],
        },
    )
    assert patch_fix.status_code == 200
    assert patch_fix.get_json()["draft"]["validasi"]["status"] == "lolos"

    approve_ok = client.post(
        f"/api/drafts/{first_valid['id']}/approve", headers=auth_headers
    )
    assert approve_ok.status_code == 200
    assert approve_ok.get_json()["draft"]["status"] == "disetujui"

    # 6. Uji reject dan regenerate pada draf lain
    second_draft = next(d for d in drafts if d["id"] != first_valid["id"])
    rej_resp = client.post(f"/api/drafts/{second_draft['id']}/reject", headers=auth_headers)
    assert rej_resp.status_code == 200
    assert rej_resp.get_json()["draft"]["status"] == "ditolak"

    regen_resp = client.post(
        f"/api/drafts/{second_draft['id']}/regenerate",
        headers=auth_headers,
        json={"catatan": "Ganti ide baru"},
    )
    assert regen_resp.status_code == 200
    assert regen_resp.get_json()["draft"]["status"] == "draf"

    # 7. Ekspor JSON & CSV (hanya yang disetujui = 1 soal)
    exp_json_resp = client.get(
        f"/api/jobs/{job['id']}/export?format=json", headers=auth_headers
    )
    assert exp_json_resp.status_code == 200
    exported_json = json.loads(exp_json_resp.data.decode("utf-8"))
    assert len(exported_json) == 1
    item = exported_json[0]
    assert set(item.keys()) == {
        "jawaban_utama",
        "deskripsi_visual",
        "kesulitan",
        "varian_jawaban",
        "petunjuk",
        "penjelasan",
        "gambar",
        "rebus",
        "validasi",
    }
    assert set(item["validasi"].keys()) == {"huruf", "kata", "duplikat", "bocor"}

    exp_csv_resp = client.get(
        f"/api/jobs/{job['id']}/export?format=csv", headers=auth_headers
    )
    assert exp_csv_resp.status_code == 200
    csv_rows = list(csv.DictReader(io.StringIO(exp_csv_resp.data.decode("utf-8"))))
    assert len(csv_rows) == 1
    assert csv_rows[0]["jawaban_utama"] == first_valid["jawaban_utama"]

    # 8. Kirim ke web admin (FileAdminClient)
    send_resp = client.post(
        f"/api/jobs/{job['id']}/send-to-admin", headers=auth_headers
    )
    assert send_resp.status_code == 200
    send_data = send_resp.get_json()
    assert send_data["status"] == "berhasil"
    assert send_data["hasil_admin"]["terkirim"] == 1
    assert send_data["ditambahkan_ke_existing"] == 1


def test_icons_and_settings_crud(client, auth_headers):
    # Tambah ikon baru
    create_resp = client.post(
        "/api/icons",
        headers=auth_headers,
        json={
            "kode_hex": "1f9e9",
            "nama_id": "teka",
            "sinonim": ["keping"],
            "nama_en": "puzzle",
            "deskripsi_netral": "kepingan hijau saling berkait dengan lekukan bulat",
            "deskripsi_netral_en": "an interlocking green curved piece",
            "tag": ["benda"],
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.get_json()["kode_hex"] == "1f9e9"

    # Baca & ubah pengaturan
    get_s = client.get("/api/settings", headers=auth_headers)
    assert get_s.status_code == 200
    assert get_s.get_json()["settings"]["mode_netral"] is True

    patch_s = client.patch(
        "/api/settings",
        headers=auth_headers,
        json={"mode_netral": False},
    )
    assert patch_s.status_code == 200
    assert patch_s.get_json()["settings"]["mode_netral"] is False


def test_english_rebus_marks_manual_image_and_manual_rebus_edit(client, auth_headers):
    # Buat paket English Rebus
    pkg_resp = client.post(
        "/api/packages",
        headers=auth_headers,
        json={
            "nama": "English Rebus Populer",
            "jumlah_soal": 4,
            "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
            "batas_huruf": 20,
            "kata_min": 2,
            "kata_maks": 5,
            "bahasa_konten": "en",
        },
    )
    assert pkg_resp.status_code == 201
    en_pkg_id = pkg_resp.get_json()["id"]

    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": en_pkg_id,
            "tema": "Common Idioms",
            "jumlah": 4,
            "bahasa": "en",
        },
    )
    assert gen_resp.status_code == 201
    data = gen_resp.get_json()
    assert data["ringkasan"]["target_komposisi"] == {"Mudah": 4, "Sedang": 0, "Sulit": 0}
    for d in data["job"]["drafts"]:
        assert d["gambar_status"] == "otomatis"
        assert 3 <= len(d["rebus"]) <= 4
        assert d["gambar_path"]
        assert d["validasi"]["bisa_disetujui"] is True
        img_resp = client.get(f"/api/drafts/{d['id']}/image", headers=auth_headers)
        assert img_resp.status_code == 200
        assert img_resp.mimetype == "image/png"

    # Uji penyusunan rebus manual + auto_build_texts lewat PATCH
    id_pkg = client.get("/api/packages", headers=auth_headers).get_json()["packages"][0]["id"]
    gen_id = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": id_pkg, "tema": "Peribahasa", "jumlah": 2, "bahasa": "id"},
    )
    assert gen_id.status_code == 201
    drafts_id = gen_id.get_json()["job"]["drafts"]
    draft_id = next(
        (d["id"] for d in drafts_id if d["jawaban_utama"] == "BUNGA KAMBOJA"),
        drafts_id[0]["id"],
    )

    icons = client.get("/api/icons", headers=auth_headers).get_json()["icons"]
    by_hex = {ic["kode_hex"]: ic["id"] for ic in icons}

    patch_manual = client.patch(
        f"/api/drafts/{draft_id}",
        headers=auth_headers,
        json={
            "jawaban_utama": "BUNGA KAMBOJA",
            "petunjuk": "Tanaman hias harum berkelopak putih kekuningan di taman.",
            "rebus": [
                {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
                {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
                {"tipe": "huruf", "teks": "OJA"},
            ],
            "auto_build_texts": True,
        },
    )
    assert patch_manual.status_code == 200
    updated = patch_manual.get_json()["draft"]
    assert updated["validasi"]["status"] == "lolos"
    assert "Digabung: BUNGA KAMBOJA." in updated["penjelasan"]
    assert "balon ucapan berisi huruf ING yang dicoret" in updated["deskripsi_visual"]


def test_12_seed_packages_and_volume_20_questions_2_chapters(client, auth_headers):
    packages = client.get("/api/packages", headers=auth_headers).get_json()["packages"]
    assert len(packages) == 12
    langs = {p["bahasa_konten"] for p in packages}
    assert langs == {"id", "en", "min"}

    # Uji generate 1 Volume = 20 soal (2 bab x 10 soal)
    id_pkg = next(p for p in packages if p["nama"] == "Tebak Peribahasa Populer")
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": id_pkg["id"],
            "tema": "Peribahasa Nusantara",
            "nama_volume": "Vol. 5",
            "jumlah": 20,
            "jumlah_bab": 2,
            "bahasa": "id",
        },
    )
    assert gen_resp.status_code == 201
    data = gen_resp.get_json()
    job = data["job"]
    assert job["nama_volume"] == "Vol. 5"
    assert job["jumlah_bab"] == 2
    assert len(job["drafts"]) == 20

    bab1 = [d for d in job["drafts"] if d["bab"] == 1]
    bab2 = [d for d in job["drafts"] if d["bab"] == 2]
    assert len(bab1) == 10
    assert len(bab2) == 10

    # Setiap bab terpetakan tepat 4 Mudah / 4 Sedang / 2 Sulit
    for bab_drafts in (bab1, bab2):
        counts = {"Mudah": 0, "Sedang": 0, "Sulit": 0}
        for d in bab_drafts:
            counts[d["kesulitan"]] += 1
        assert counts == {"Mudah": 4, "Sedang": 4, "Sulit": 2}

    # Mode batch hanya membutuhkan 3 panggilan LLM (1 propose + 2 batch teks) untuk 20 soal
    assert job["llm_usage"]["calls"] == 3

    # Uji bahasa Minangkabau
    min_pkg = next(p for p in packages if p["bahasa_konten"] == "min")
    min_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": min_pkg["id"],
            "tema": "Kata Sehari-hari",
            "jumlah": 4,
            "jumlah_bab": 1,
            "bahasa": "min",
        },
    )
    assert min_resp.status_code == 201
    assert len(min_resp.get_json()["job"]["drafts"]) == 4


def test_generator_filters_overlength_and_unsolvable_llm_candidates(app):
    import json
    from backend.models import Package
    from backend.services.generator_service import generate_job_with_drafts
    from backend.services.llm.base import LLMProvider

    class NoisyLLM(LLMProvider):
        provider_name = "gemini"
        model_name = "fake-gemini"

        def _complete_json(self, system_prompt, user_prompt, context):
            task = context.get("task")
            if task == "propose_answers":
                return json.dumps(
                    {
                        "soal": [
                            # 22 huruf (> 17) — harus ditolak otomatis
                            {"jawaban_utama": "MENGADU DOMBA KAWAN SENDIRI", "usulan_kesulitan": "Sulit"},
                            # 1 kata (< kata_min=2) — harus ditolak otomatis
                            {"jawaban_utama": "BUNGA", "usulan_kesulitan": "Mudah"},
                            # Tidak bisa disusun rebus dari katalog ikon — harus ditolak otomatis
                            {"jawaban_utama": "QZXW VBNM", "usulan_kesulitan": "Sedang"},
                            # Valid & solvable
                            {"jawaban_utama": "BUNGA KAMBOJA", "usulan_kesulitan": "Sedang"},
                            {"jawaban_utama": "KUCING BURUK", "usulan_kesulitan": "Mudah"},
                        ]
                    }
                )
            if task == "write_question_texts_batch":
                items = context.get("items") or []
                return json.dumps(
                    {
                        "items": [
                            {
                                "urutan": it["urutan"],
                                "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                                "penjelasan": it.get("penjelasan_bahan") or "Penjelasan.",
                                "deskripsi_visual": it.get("deskripsi_bahan") or "Deskripsi.",
                            }
                            for it in items
                        ]
                    }
                )
            return json.dumps(
                {
                    "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                    "penjelasan": context.get("penjelasan_bahan") or "Penjelasan.",
                    "deskripsi_visual": context.get("deskripsi_bahan") or "Deskripsi.",
                }
            )

    with app.app_context():
        pkg = Package.query.filter_by(bahasa_konten="id").first()
        job, _summary = generate_job_with_drafts(
            package=pkg,
            tema="Uji Penyaringan",
            jumlah=2,
            catatan="",
            bahasa="id",
            komposisi_override=None,
            llm=NoisyLLM(),
            jumlah_bab=1,
            nama_volume="Vol. Filter",
        )
        answers = [d.jawaban_utama for d in job.drafts]
        assert set(answers) == {"BUNGA KAMBOJA", "KUCING BURUK"}
        # Urutan terurut dari skor terendah ke tertinggi (#1 = KUCING BURUK, #2 = BUNGA KAMBOJA)
        assert [d.urutan for d in sorted(job.drafts, key=lambda x: x.urutan)] == [1, 2]
        for d in job.drafts:
            assert d.gambar_status == "otomatis"
            assert 3 <= len(d.rebus) <= 4
            assert d.validasi["bisa_disetujui"] is True


def test_vania_features_auto_volume_level_order_move_mix_and_icon_gen(client, auth_headers):
    # 1. Auto-lanjut nomor Volume dari seri eksisting
    pkgs = client.get("/api/packages", headers=auth_headers).get_json()["packages"]
    en_pkg = next(p for p in pkgs if p["nama"] == "English - Beginner")
    assert en_pkg["latest_volume"] == 37
    assert en_pkg["next_volume"] == "Vol. 38"

    id_pkg = next(p for p in pkgs if p["nama"] == "Tebak Peribahasa Populer")
    assert id_pkg["next_volume"] == "Vol. 5"

    # 2. Tema opsional + urutan level Mudah -> Sedang -> Sulit dengan tanda #1..#10 per Bab
    gen_resp = client.post(
        "/api/generate",
        headers=auth_headers,
        json={
            "paket_id": id_pkg["id"],
            "tema": "",
            "nama_volume": "Vol. 5",
            "jumlah": 20,
            "jumlah_bab": 2,
            "bahasa": "mix",
            "gaya_warna_ikon": "natural",
        },
    )
    assert gen_resp.status_code == 201
    job = gen_resp.get_json()["job"]
    assert job["tema"] == id_pkg["nama"]

    # Setelah Vol. 5 dibuat, paket otomatis melanjutkan ke Vol. 6
    pkg_after = client.get(f"/api/packages/{id_pkg['id']}", headers=auth_headers).get_json()
    assert pkg_after["next_volume"] == "Vol. 6"

    # Cek penomoran #1..#10 per bab & urutan level Mudah -> Sedang -> Sulit
    rank = {"Mudah": 0, "Sedang": 1, "Sulit": 2}
    for bab_num in (1, 2):
        bab_drafts = sorted(
            [d for d in job["drafts"] if d["bab"] == bab_num],
            key=lambda x: x["urutan"],
        )
        assert [d["urutan"] for d in bab_drafts] == list(range(1, 11))
        levels = [rank[d["kesulitan"]] for d in bab_drafts]
        assert levels == sorted(levels)
        # Skor seragam per level: Mudah=5, Sedang=7, Sulit=10 -> total 10 soal = 68
        expected_score_map = {"Mudah": 5, "Sedang": 7, "Sulit": 10}
        for d in bab_drafts:
            assert d["kesulitan_skor"] == expected_score_map[d["kesulitan"]]
        assert sum(d["kesulitan_skor"] for d in bab_drafts) == 68
        # Cek mode campuran: minimal 1 ikon EN & 1 ikon ID dalam 1 gambar soal
        first_langs = {
            c.get("bahasa_ikon")
            for c in bab_drafts[0]["rebus"]
            if c.get("tipe") == "ikon"
        }
        assert first_langs == {"id", "en"}

    # 2b. Edit & Buat Ulang pada soal #3 TIDAK boleh mengubah nomor #3 atau mengacak nomor lain
    bab1_before = sorted(
        [d for d in job["drafts"] if d["bab"] == 1], key=lambda x: x["urutan"]
    )
    target_no3 = bab1_before[2]
    assert target_no3["urutan"] == 3
    patch_no3 = client.patch(
        f"/api/drafts/{target_no3['id']}",
        headers=auth_headers,
        json={"kesulitan": "Sulit"},
    )
    assert patch_no3.status_code == 200
    assert patch_no3.get_json()["draft"]["urutan"] == 3
    assert patch_no3.get_json()["draft"]["kesulitan_skor"] == 10

    regen_no3 = client.post(
        f"/api/drafts/{target_no3['id']}/regenerate",
        headers=auth_headers,
        json={},
    )
    assert regen_no3.status_code == 200
    assert regen_no3.get_json()["draft"]["urutan"] == 3
    assert regen_no3.get_json()["draft"]["bab"] == 1
    assert regen_no3.get_json()["draft"]["kesulitan"] == "Sulit"
    assert regen_no3.get_json()["draft"]["kesulitan_skor"] == 10

    # 3. Fitur pindah soal (naik/turun & pindah bab)
    bab1 = sorted(
        [d for d in job["drafts"] if d["bab"] == 1], key=lambda x: x["urutan"]
    )
    first_id, second_id = bab1[0]["id"], bab1[1]["id"]
    move_down = client.post(
        f"/api/drafts/{first_id}/move",
        headers=auth_headers,
        json={"direction": "down"},
    )
    assert move_down.status_code == 200
    assert move_down.get_json()["draft"]["urutan"] == 2

    move_bab = client.post(
        f"/api/drafts/{second_id}/move",
        headers=auth_headers,
        json={"target_bab": 2},
    )
    assert move_bab.status_code == 200
    assert move_bab.get_json()["draft"]["bab"] == 2

    # 4. Generate Ikon otomatis (mode Twemoji & mode Kartun Animasi AI) + unggah SVG custom
    gen_twemoji = client.post(
        "/api/icons/generate",
        headers=auth_headers,
        json={"query": "pizza", "mode": "twemoji"},
    )
    assert gen_twemoji.status_code == 200
    sugg = gen_twemoji.get_json()["suggestion"]
    assert sugg["kode_hex"] == "1f355"
    assert sugg["nama_id"] == "pizza"

    gen_cartoon = client.post(
        "/api/icons/generate",
        headers=auth_headers,
        json={"query": "becak", "mode": "ai_cartoon", "style_note": "kartun 2D ceria"},
    )
    assert gen_cartoon.status_code == 200
    cartoon_body = gen_cartoon.get_json()
    assert cartoon_body["mode"] == "ai_cartoon"
    assert cartoon_body["suggestion"]["kode_hex"].startswith("ai_")
    assert cartoon_body["artwork"]["format"] == "svg"
    assert "<svg" in cartoon_body["artwork"]["svg_content"].lower()

    custom_create = client.post(
        "/api/icons",
        headers=auth_headers,
        json={
            "kode_hex": "custom_bintang_uji",
            "nama_id": "bintang_uji",
            "kata_utama": "bintang",
            "nama_en": "star",
            "deskripsi_netral": "bentuk bersudut lima berwarna kuning cerah",
            "svg_content": cartoon_body["artwork"]["svg_content"],
        },
    )
    assert custom_create.status_code == 201
    created_icon_id = custom_create.get_json()["id"]
    img_resp = client.get("/api/icons/custom_bintang_uji/image", headers=auth_headers)
    assert img_resp.status_code == 200
    assert b"<svg" in img_resp.data

    # Uji 1-klik upgrade ikon katalog ke Kartun Animasi AI
    illus_resp = client.post(
        f"/api/icons/{created_icon_id}/illustrate",
        headers=auth_headers,
        json={"style_note": "kartun lucu"},
    )
    assert illus_resp.status_code == 200
    assert "kartun_ai" in illus_resp.get_json()["icon"]["tag"]

    # Uji edit penuh ikon (nama, sinonim, ambigu, deskripsi, tag, & SVG baru) dan pastikan tetap tersimpan meski seed_all dijalankan ulang
    from backend.seeds.seed_db import seed_all

    edit_icon = client.patch(
        f"/api/icons/{created_icon_id}",
        headers=auth_headers,
        json={
            "kode_hex": "custom_bintang_uji",
            "nama_id": "bintang_kartun",
            "kata_utama": "bintang_kartun",
            "ambigu": True,
            "sinonim": ["kejora", "gemintang"],
            "nama_en": "cartoon_star",
            "deskripsi_netral": "bentuk bersudut lima berkilau keemasan",
            "deskripsi_netral_en": "a glowing golden five-pointed shape",
            "tag": ["alam", "kartun_ai", "teredit"],
            "svg_content": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><circle cx="128" cy="128" r="90" fill="#12B886" stroke="#2B1B17" stroke-width="5"/></svg>',
        },
    )
    assert edit_icon.status_code == 200
    edited = edit_icon.get_json()
    assert edited["nama_id"] == "bintang_kartun"
    assert edited["ambigu"] is True
    assert edited["sinonim"] == ["kejora", "gemintang"]
    assert "teredit" in edited["tag"]

    # Pastikan editan pada ikon bawaan (seed) tidak tertimpa saat seed_all() dijalankan lagi
    first_seed = client.get("/api/icons", headers=auth_headers).get_json()["icons"][0]
    seed_edit = client.patch(
        f"/api/icons/{first_seed['id']}",
        headers=auth_headers,
        json={
            "ambigu": not first_seed["ambigu"],
            "deskripsi_netral_en": "custom edited seed description",
            "sinonim": ["edit_sinonim"],
        },
    )
    assert seed_edit.status_code == 200
    seed_all(client.application)
    reloaded = [
        ic
        for ic in client.get("/api/icons", headers=auth_headers).get_json()["icons"]
        if ic["id"] == first_seed["id"]
    ][0]
    assert reloaded["ambigu"] is (not first_seed["ambigu"])
    assert reloaded["deskripsi_netral_en"] == "custom edited seed description"
    assert reloaded["sinonim"] == ["edit_sinonim"]

    # Verifikasi gambar baru ikut tersimpan
    img_after = client.get("/api/icons/custom_bintang_uji/image", headers=auth_headers)
    assert img_after.status_code == 200
    assert b"#12B886" in img_after.data

    # Bersihkan berkas SVG uji agar tidak mengotori cache proyek
    from pathlib import Path
    test_svg = Path(client.application.config["TWEMOJI_CACHE_DIR"]) / "custom_bintang_uji.svg"
    if test_svg.exists():
        test_svg.unlink()


def test_unique_icons_across_volume_no_repetition(app):
    import json
    from backend.models import Package
    from backend.services.generator_service import generate_job_with_drafts
    from backend.services.llm.base import LLMProvider

    # 20 frasa Indonesia beragam agar setiap soal dapat disusun tanpa pengulangan kode_hex
    diverse_phrases = [
        "BUNGA KAMBOJA",
        "KUCING BURUK",
        "NASI BUBUR",
        "MATA HARI",
        "BUAH TANGAN",
        "KAKI SERIBU",
        "BATU KARANG",
        "BULAN MADU",
        "DAUN SIRIH",
        "ROTI BAKAR",
        "API UNGGUN",
        "IKAN MAS",
        "KUDA NIL",
        "ULAR NAGA",
        "RUMAH SAKIT",
        "BUKU TULIS",
        "PINTU MASUK",
        "KAPAL SELAM",
        "KUNCI PINTU",
        "TOPI MIRING",
        "BAJU BARU",
        "SEPATU RODA",
        "PISANG GORENG",
        "MANGGA MUDA",
        "AYAM GORENG",
        "SAPI PERAH",
        "BEBEK BAKAR",
        "SINGA LAUT",
        "GAJAH MADA",
        "KATAK HIJAU",
        "POHON BERINGIN",
        "AWAN MENDUNG",
        "BINTANG JATUH",
        "GUNUNG MERAPI",
        "PALU HAKIM",
        "PISAU DAPUR",
        "LILIN MALAM",
        "CINCIN EMAS",
        "KURSI TAMU",
        "TANGGA NADA",
    ]

    class DiverseLLM(LLMProvider):
        provider_name = "gemini"
        model_name = "fake-gemini-diverse"

        def _complete_json(self, system_prompt, user_prompt, context):
            task = context.get("task")
            if task == "propose_answers":
                return json.dumps(
                    {
                        "soal": [
                            {"jawaban_utama": p, "usulan_kesulitan": "Mudah"}
                            for p in diverse_phrases
                        ]
                    }
                )
            if task == "write_question_texts_batch":
                items = context.get("items") or []
                return json.dumps(
                    {
                        "items": [
                            {
                                "urutan": it["urutan"],
                                "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                                "penjelasan": it.get("penjelasan_bahan") or "Penjelasan.",
                                "deskripsi_visual": it.get("deskripsi_bahan") or "Deskripsi.",
                            }
                            for it in items
                        ]
                    }
                )
            return json.dumps(
                {
                    "petunjuk": "Petunjuk singkat tanpa membocorkan jawaban utama.",
                    "penjelasan": context.get("penjelasan_bahan") or "Penjelasan.",
                    "deskripsi_visual": context.get("deskripsi_bahan") or "Deskripsi.",
                }
            )

    with app.app_context():
        pkg = Package.query.filter_by(bahasa_konten="id").first()
        job, _ = generate_job_with_drafts(
            package=pkg,
            tema="Uji Unik 20 Soal",
            jumlah=20,
            catatan="",
            bahasa="id",
            komposisi_override=None,
            llm=DiverseLLM(),
            jumlah_bab=2,
            nama_volume="Vol. 99",
        )
        assert len(job.drafts) == 20
        all_hexes: list[str] = []
        for d in job.drafts:
            assert 3 <= len(d.rebus) <= 4
            for c in d.rebus:
                if c.get("tipe") == "ikon":
                    all_hexes.append(c["kode_hex"])
        # Tidak boleh ada satupun ikon (kode_hex) yang terulang di seluruh 20 soal
        assert len(all_hexes) == len(set(all_hexes)), (
            f"Ditemukan ikon berulang: total={len(all_hexes)}, unik={len(set(all_hexes))}"
        )


def test_move_draft_across_volumes_and_approve_all(client, auth_headers):
    pkgs = client.get("/api/packages", headers=auth_headers).get_json()["packages"]
    id_pkgs = [p for p in pkgs if p["bahasa_konten"] == "id"]
    assert len(id_pkgs) >= 2
    pkg_a, pkg_b = id_pkgs[0], id_pkgs[1]

    # Buat 2 volume di 2 jenis paket berbeda
    job_a = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": pkg_a["id"], "jumlah": 4, "jumlah_bab": 1, "bahasa": "id"},
    ).get_json()["job"]
    job_b = client.post(
        "/api/generate",
        headers=auth_headers,
        json={"paket_id": pkg_b["id"], "jumlah": 3, "jumlah_bab": 1, "bahasa": "id"},
    ).get_json()["job"]

    # 1. Pindahkan 1 soal dari Job A ke Job B (Volume & Paket berbeda)
    moved_draft = job_a["drafts"][0]
    move_res = client.post(
        f"/api/drafts/{moved_draft['id']}/move",
        headers=auth_headers,
        json={"target_job_id": job_b["id"], "target_bab": 1},
    )
    assert move_res.status_code == 200
    body = move_res.get_json()
    assert body["moved_across_job"] is True
    assert body["target_job"]["id"] == job_b["id"]
    assert body["target_job"]["paket_id"] == pkg_b["id"]
    assert len(body["job"]["drafts"]) == 3
    assert [d["urutan"] for d in body["job"]["drafts"]] == [1, 2, 3]

    # Pastikan soal benar-benar masuk ke Job B
    job_b_after = client.get(f"/api/jobs/{job_b['id']}", headers=auth_headers).get_json()["job"]
    assert len(job_b_after["drafts"]) == 4
    assert any(d["id"] == moved_draft["id"] for d in job_b_after["drafts"])

    # 2. Pindahkan 1 soal ke Volume baru di Paket lain (target_paket_id)
    second_draft = body["job"]["drafts"][0]
    move_new = client.post(
        f"/api/drafts/{second_draft['id']}/move",
        headers=auth_headers,
        json={
            "target_paket_id": pkg_b["id"],
            "target_nama_volume": "Vol. 77",
            "target_bab": 1,
        },
    )
    assert move_new.status_code == 200
    new_body = move_new.get_json()
    assert new_body["moved_across_job"] is True
    assert new_body["target_job"]["nama_volume"] == "Vol. 77"
    assert new_body["target_job"]["jumlah"] == 1

    # 3. Tolak 1 soal di Job B, lalu uji Setujui Semua Soal (approve-all)
    rejected_id = job_b_after["drafts"][0]["id"]
    assert (
        client.post(f"/api/drafts/{rejected_id}/reject", headers=auth_headers).status_code
        == 200
    )
    approve_all = client.post(
        f"/api/jobs/{job_b['id']}/approve-all",
        headers=auth_headers,
        json={},
    )
    assert approve_all.status_code == 200
    all_body = approve_all.get_json()
    assert all_body["dilewati_ditolak"] == 1
    assert all_body["disetujui_baru"] >= 1
    statuses = {d["id"]: d["status"] for d in all_body["job"]["drafts"]}
    assert statuses[rejected_id] == "ditolak"
    for d in all_body["job"]["drafts"]:
        if d["id"] != rejected_id and d["validasi"]["bisa_disetujui"]:
            assert d["status"] == "disetujui"




