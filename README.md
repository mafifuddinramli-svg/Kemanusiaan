# Kemanusiaan – Pantau NGO & Yayasan Malaysia

Laman pantauan undang-undang, garis panduan dan penguatkuasaan terhadap NGO dan yayasan di Malaysia.

- `index.html` – laman utama (GitHub Pages).
- `data/berita.json` – berita yang dikumpul automatik.
- `scripts/kumpul_berita.py` – pengumpul berita (Google News RSS, pustaka standard Python sahaja).
  - Domestik: carian Bahasa Malaysia, edisi Malaysia.
  - Antarabangsa: berita, pandangan dan kenyataan dari luar negara tentang NGO/yayasan Malaysia (edisi AS, UK, SG, AU, IN, ID). Tajuk diterjemah automatik ke Bahasa Malaysia (Google Translate, sandaran MyMemory); tajuk asal disimpan dalam `tajuk_asal`.
- `.github/workflows/pantau.yml` – berjalan setiap hari 08:17 waktu Malaysia, atau secara manual (Actions → Pantau berita NGO → Run workflow).

## Tambah kata kunci

Sunting kamus `KATEGORI` dalam `scripts/kumpul_berita.py`.

## Aktifkan laman

Settings → Pages → Source: *Deploy from a branch* → `main` / `(root)`.

Maklumat umum daripada sumber terbuka; bukan nasihat undang-undang atau cukai.
