"""MockLLMProvider: bank jawaban lengkap (ID 24 soal, EN 20 soal, MIN 20 soal) untuk uji 1 Volume (20 soal) tanpa API key."""

from __future__ import annotations

import json
from typing import Any

from backend.core.normalizer import normalize_for_comparison
from backend.services.llm.base import LLMProvider

# 24 jawaban Bahasa Indonesia (<= 17 huruf, 2-4 kata, petunjuk bebas bocor)
_MOCK_ID_BANK: list[dict[str, str]] = [
    {"jawaban_utama": "BUNGA KAMBOJA", "petunjuk": "Tanaman hias harum berkelopak putih kekuningan yang sering tumbuh di taman.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "NASI BUBUR", "petunjuk": "Hidangan sarapan berbahan beras yang dimasak hingga lembut sekali.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KUCING BURUK", "petunjuk": "Hewan peliharaan berbulu yang tampak lusuh dan kurang terawat.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PAGAR MAKAN TANAMAN", "petunjuk": "Orang yang diberi amanah menjaga sesuatu malah merusaknya sendiri.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "KUCING DALAM KARUNG", "petunjuk": "Membeli suatu barang tanpa memeriksa wujud dan isinya terlebih dahulu.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "NASI JADI BUBUR", "petunjuk": "Suatu kekeliruan sudah terlanjur berlangsung dan tidak dapat diubah lagi.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BERSATU KITA TEGUH", "petunjuk": "Kebersamaan membuat kelompok menjadi kokoh dan sulit dikalahkan.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BUAH TANGAN", "petunjuk": "Oleh-oleh yang dibawa pulang sesudah bepergian jauh.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KAKI TANGAN", "petunjuk": "Orang suruhan yang membantu menjalankan rencana pihak tertentu.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MATA HATI", "petunjuk": "Perasaan batin terdalam saat menilai baik dan buruk.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BATU LONCATAN", "petunjuk": "Sarana sementara untuk meraih kedudukan atau jenjang lebih tinggi.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BUNGA TIDUR", "petunjuk": "Pengalaman khayalan yang muncul di benak saat terlelap malam.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PANJANG TANGAN", "petunjuk": "Kebiasaan buruk mengambil barang milik orang lain diam-diam.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "RENDAH HATI", "petunjuk": "Sikap sopan yang tidak sombong meski punya banyak kelebihan.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KAMBING HITAM", "petunjuk": "Pihak yang dipersalahkan atas kesalahan yang dilakukan orang lain.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "ANAK BUAH", "petunjuk": "Bawahan atau pengikut yang bekerja di bawah arahan pemimpin.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BULAN MADU", "petunjuk": "Perjalanan liburan romantis bagi pasangan yang baru menikah.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "TULANG PUNGGUNG", "petunjuk": "Sosok utama yang menanggung nafkah seluruh keluarga.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "ANGIN LALU", "petunjuk": "Ucapan atau kabar yang diabaikan begitu saja tanpa dipikirkan.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BESAR KEPALA", "petunjuk": "Sifat angkuh atau merasa diri jauh lebih hebat dari sesama.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "RINGAN TANGAN", "petunjuk": "Suka menolong orang lain dengan cekatan tanpa diminta dulu.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BUAH BIBIR", "petunjuk": "Topik hangat yang ramai dibicarakan banyak orang di sekitar.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MEJA HIJAU", "petunjuk": "Sebutan kiasan untuk ruang sidang pengadilan perkara hukum.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "DARAH DAGING", "petunjuk": "Keturunan kandung yang memiliki ikatan keluarga sangat erat.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KUTU BUKU", "petunjuk": "Julukan akrab bagi seseorang yang sangat gemar membaca bacaan.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "TANGAN KANAN", "petunjuk": "Orang kepercayaan utama yang diandalkan oleh seorang pemimpin.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "NAIK DAUN", "petunjuk": "Sedang berada di puncak ketenaran atau meraih kesuksesan pesat.", "usulan_kesulitan": "Mudah"},
]

# 20 jawaban English Beginner (<= 20 huruf, solvable otomatis dengan ikon katalog nama_en)
_MOCK_EN_BANK: list[dict[str, str]] = [
    {"jawaban_utama": "FISH BOWL", "petunjuk": "A clear round glass tank for keeping small aquatic pets.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BOOK WORM", "petunjuk": "Someone who loves reading novels and stories all day.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MOON LIGHT", "petunjuk": "Soft silver glow shining down across the quiet night sky.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KEY BOARD", "petunjuk": "A panel of typed buttons used for entering text on computers.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "GOLD FISH", "petunjuk": "A bright orange little swimmer commonly kept in home aquariums.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "RAIN COAT", "petunjuk": "A waterproof outer jacket worn during wet stormy weather.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BIRD CAGE", "petunjuk": "A wire enclosure built to house a small singing pet.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "HOT DOG", "petunjuk": "A grilled sausage tucked inside a warm sliced bun with mustard.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "SNOW BALL", "petunjuk": "A packed sphere of winter frost tossed playfully outdoors.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BED ROOM", "petunjuk": "A private space inside a home used for sleeping at night.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "ROSE BUD", "petunjuk": "A young unopened garden petal cluster just starting to bloom.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "APPLE PIE", "petunjuk": "A sweet baked orchard pastry with flaky golden crust.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "SUN FLOWER", "petunjuk": "A tall summer plant with bright yellow petals facing the sky.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "CAT WALK", "petunjuk": "A narrow raised stage where fashion models stroll gracefully.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "CAR WASH", "petunjuk": "A soapy drive-through station that cleans dusty vehicles.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "FIRE FLY", "petunjuk": "A tiny nocturnal insect glowing gently in summer meadows.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BEAR HUG", "petunjuk": "A tight, warm, affectionate embrace wrapping both arms around.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "LION KING", "petunjuk": "A majestic royal ruler roaming proudly over the savanna.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "MILK SHAKE", "petunjuk": "A thick chilled dairy treat blended with ice cream and syrup.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "MOUSE PAD", "petunjuk": "A smooth desk mat placed beneath a computer pointing device.", "usulan_kesulitan": "Sulit"},
]

# 20 jawaban Bahasa Minangkabau (kata & ungkapan sehari-hari)
_MOCK_MIN_BANK: list[dict[str, str]] = [
    {"jawaban_utama": "RUMAH GADANG", "petunjuk": "Hunian adat tradisional beratap melengkung runcing khas ranah Minang.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "BUNDO KANDUANG", "petunjuk": "Sebutan terhormat bagi sosok ibu bijaksana penjaga adat kaum.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "LAMAK BANA", "petunjuk": "Ungkapan pujian saat mencicipi hidangan yang terasa sangat lezat.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PULANG KAMPUANG", "petunjuk": "Tradisi kembali ke tanah kelahiran menjelang hari raya besar.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "ANAK DARAH", "petunjuk": "Sebutan pengantin perempuan dalam upacara pernikahan tradisional.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "RANDANG DAGIANG", "petunjuk": "Masakan khas bersantan rempah dimasak lama hingga kering kecokelatan.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "SATE PADANG", "petunjuk": "Tusukan potongan kuah kental kekuningan yang disajikan bersama ketupat.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KATO NAN AMPEK", "petunjuk": "Empat aturan kesantunan berbicara kepada tua, muda, sebaya, dan sejajar.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "URANG AWAK", "petunjuk": "Sapaan akrab sesama perantau asal Sumatra Barat saat berjumpa.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "MAKAN BAJAMBA", "petunjuk": "Tradisi bersantap bersama dalam satu nampan besar penuh kebersamaan.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "TARI PIRIANG", "petunjuk": "Pertunjukan gerak lincah memegang wadah makan di kedua telapak.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "AYAM POP", "petunjuk": "Olahan unggas gurih berwarna pucat yang disantap dengan sambal merah.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "KACANG PADI", "petunjuk": "Sebutan khas sehari-hari untuk biji kecil hijau bahan bubur manis.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KAIN SONGKET", "petunjuk": "Tenunan mewah berbenang emas yang dikenakan pada acara adat.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "BAREH SOLOK", "petunjuk": "Hasil panen sawah terkenal pulen dari wilayah dataran tinggi Sumatra Barat.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KULIK MANIH", "petunjuk": "Rempah wangi dari batang pohon kering untuk penyedap masakan dan minuman.", "usulan_kesulitan": "Sedang"},
    {"jawaban_utama": "KOPO KOPI", "petunjuk": "Minuman seduhan hangat yang biasa dinikmati di lapau pagi hari.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "LAPAU KOPI", "petunjuk": "Warung sederhana tempat warga berkumpul berbincang santai sambil minum.", "usulan_kesulitan": "Mudah"},
    {"jawaban_utama": "PANTUN MINANG", "petunjuk": "Karya sastra lisan bersajak yang sering dilantunkan dalam pasambahan.", "usulan_kesulitan": "Sulit"},
    {"jawaban_utama": "DANAU MANINJAU", "petunjuk": "Perairan kaldera luas dikelilingi perbukitan hijau dan kelok jalan.", "usulan_kesulitan": "Sulit"},
]

_HINT_MAP = {
    normalize_for_comparison(item["jawaban_utama"]): item["petunjuk"]
    for item in (_MOCK_ID_BANK + _MOCK_EN_BANK + _MOCK_MIN_BANK)
}


class MockLLMProvider(LLMProvider):
    """Provider tiruan deterministik untuk pengujian otomatis dan demo lokal tanpa API key."""

    provider_name = "mock"
    model_name = "mock-deterministic-v1"

    def __init__(self) -> None:
        super().__init__()

    def _build_text_entry(
        self,
        jawaban: str,
        bahasa: str,
        deskripsi_bahan: str,
        penjelasan_bahan: str,
    ) -> dict[str, str]:
        norm = normalize_for_comparison(jawaban)
        petunjuk = _HINT_MAP.get(norm)
        if not petunjuk:
            if bahasa == "en":
                petunjuk = "A well-known phrase represented visually by the puzzle."
            else:
                petunjuk = "Ungkapan populer yang maknanya berkaitan dengan situasi sehari-hari."

        penjelasan = penjelasan_bahan or (
            f"Visual arrangement representing the phrase {jawaban}."
            if bahasa == "en"
            else f"Susunan teka-teki yang membentuk ungkapan {jawaban}."
        )
        deskripsi = deskripsi_bahan or (
            "Text puzzle layout requiring manual visual design."
            if bahasa == "en"
            else "Susunan visual belum tersedia dan perlu diatur manual."
        )
        return {
            "petunjuk": petunjuk,
            "penjelasan": penjelasan,
            "deskripsi_visual": deskripsi,
        }

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        est_in = max(1, len((system_prompt + user_prompt).split()))
        task = context.get("task")

        if task == "propose_answers":
            jumlah = int(context.get("jumlah", 10))
            bahasa = str(context.get("bahasa", "id")).lower()
            avoid = {
                normalize_for_comparison(a)
                for a in (context.get("avoid_answers") or [])
            }
            if bahasa == "en":
                bank = _MOCK_EN_BANK
            elif bahasa == "min":
                bank = _MOCK_MIN_BANK
            else:
                bank = _MOCK_ID_BANK

            selected = []
            for item in bank:
                norm = normalize_for_comparison(item["jawaban_utama"])
                if norm in avoid:
                    continue
                selected.append(
                    {
                        "jawaban_utama": item["jawaban_utama"],
                        "usulan_kesulitan": item["usulan_kesulitan"],
                    }
                )
                if len(selected) >= jumlah:
                    break

            if not selected:
                selected.append(
                    {
                        "jawaban_utama": bank[0]["jawaban_utama"],
                        "usulan_kesulitan": bank[0]["usulan_kesulitan"],
                    }
                )

            out = json.dumps({"soal": selected}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "write_question_texts":
            jawaban = str(context.get("jawaban_utama", ""))
            bahasa = str(context.get("bahasa", "id")).lower()
            entry = self._build_text_entry(
                jawaban,
                bahasa,
                str(context.get("deskripsi_bahan", "")),
                str(context.get("penjelasan_bahan", "")),
            )
            out = json.dumps(entry, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "write_question_texts_batch":
            bahasa = str(context.get("bahasa", "id")).lower()
            items = context.get("items") or []
            out_items = []
            for it in items:
                entry = self._build_text_entry(
                    str(it.get("jawaban_utama", "")),
                    bahasa,
                    str(it.get("deskripsi_bahan", "")),
                    str(it.get("penjelasan_bahan", "")),
                )
                out_items.append({"urutan": int(it["urutan"]), **entry})
            out = json.dumps({"items": out_items}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "repair_leaked_hints":
            bahasa = str(context.get("bahasa", "id")).lower()
            items = context.get("items") or []
            repaired = []
            for it in items:
                safe_hint = (
                    "A familiar phrase depicted through visual clues."
                    if bahasa == "en"
                    else "Istilah akrab dalam keseharian yang maknanya mudah dikenali."
                )
                repaired.append({"urutan": int(it["urutan"]), "petunjuk": safe_hint})
            out = json.dumps({"items": repaired}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "suggest_icon_metadata":
            q = str(context.get("query", "benda")).strip().lower()
            presets = {
                "pizza": ("1f355", "pizza", "pizza", "potongan segitiga keemasan berlapis lelehan kuning dan bulatan merah", "a golden triangular wedge topped with melted yellow layer and red circles", ["makanan"]),
                "penguin": ("1f427", "penguin", "penguin", "hewan berbulu hitam putih berparuh oranye kecil", "a black and white flightless creature with a small orange beak", ["hewan"]),
                "bola": ("26bd", "bola", "soccer", "bulatan putih bermotif segi lima hitam simetris", "a white sphere patterned with black pentagons", ["olahraga"]),
                "kaktus": ("1f335", "kaktus", "cactus", "tanaman hijau tegak berlengan lengkung di kiri dan kanan", "a tall green desert plant with curved arms on each side", ["alam"]),
                "stroberi": ("1f353", "stroberi", "strawberry", "bentuk merah mengerucut berbintik kecil dengan mahkota daun hijau", "a red tapered berry dotted with tiny seeds and a green leafy crown", ["buah"]),
            }
            if q in presets:
                hx, nid, nen, d_id, d_en, tags = presets[q]
            else:
                clean = "".join(ch for ch in q if ch.isalpha()) or "objek"
                hx, nid, nen = "1f355", clean, clean
                d_id = "bentuk ilustrasi berwarna cerah dengan garis tepi rapi"
                d_en = "a brightly colored illustrated object with crisp outlines"
                tags = ["umum"]
            out = json.dumps(
                {
                    "kode_hex": hx,
                    "nama_id": nid,
                    "kata_utama": nid,
                    "nama_en": nen,
                    "ambigu": False,
                    "sinonim": [],
                    "deskripsi_netral": d_id,
                    "deskripsi_netral_en": d_en,
                    "tag": tags,
                },
                ensure_ascii=False,
            )
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        if task == "generate_cartoon_svg":
            svg = (
                "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 256 256'>"
                "<defs>"
                "<radialGradient id='mockBody' cx='40%' cy='35%' r='65%'>"
                "<stop offset='0%' stop-color='#FF9E64'/>"
                "<stop offset='65%' stop-color='#F25F4C'/>"
                "<stop offset='100%' stop-color='#C9382B'/>"
                "</radialGradient>"
                "<linearGradient id='mockLeaf' x1='0%' y1='0%' x2='100%' y2='100%'>"
                "<stop offset='0%' stop-color='#7AE582'/>"
                "<stop offset='100%' stop-color='#25A18E'/>"
                "</linearGradient>"
                "</defs>"
                "<ellipse cx='128' cy='224' rx='66' ry='14' fill='#2B1B17' opacity='0.18'/>"
                "<path d='M124 54 C118 28 152 18 168 38 C154 54 136 60 124 54 Z' fill='url(#mockLeaf)' stroke='#2B1B17' stroke-width='5' stroke-linejoin='round'/>"
                "<path d='M128 56 C70 56 44 104 48 152 C52 198 86 218 128 218 C170 218 204 198 208 152 C212 104 186 56 128 56 Z' fill='url(#mockBody)' stroke='#2B1B17' stroke-width='5.5' stroke-linejoin='round'/>"
                "<path d='M78 96 C88 76 112 72 126 74' fill='none' stroke='#FFFFFF' stroke-width='8' stroke-linecap='round' opacity='0.65'/>"
                "<circle cx='98' cy='132' r='20' fill='#FFFFFF' stroke='#2B1B17' stroke-width='4.5'/>"
                "<circle cx='158' cy='132' r='20' fill='#FFFFFF' stroke='#2B1B17' stroke-width='4.5'/>"
                "<circle cx='103' cy='134' r='10' fill='#2B1B17'/>"
                "<circle cx='153' cy='134' r='10' fill='#2B1B17'/>"
                "<circle cx='99' cy='128' r='4' fill='#FFFFFF'/>"
                "<circle cx='149' cy='128' r='4' fill='#FFFFFF'/>"
                "<ellipse cx='74' cy='158' rx='11' ry='6' fill='#FF758F' opacity='0.65'/>"
                "<ellipse cx='182' cy='158' rx='11' ry='6' fill='#FF758F' opacity='0.65'/>"
                "<path d='M110 166 Q128 184 146 166' fill='none' stroke='#2B1B17' stroke-width='5' stroke-linecap='round'/>"
                "</svg>"
            )
            out = json.dumps({"svg": svg}, ensure_ascii=False)
            self._record_usage(est_in, max(1, len(out.split())))
            return out

        self._record_usage(est_in, 1)
        return "{}"
