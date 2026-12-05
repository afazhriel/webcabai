# Font PDF Hallmark — Petunjuk Aktivasi

Kode aplikasi tidak menyertakan berkas font mentah. Untuk memakai font asli pada **PDF yang dibuat server**, letakkan lima font yang Anda miliki dan berhak gunakan ke folder `fonts/` di root repository (sejajar dengan `app.py`):

- `Ranade-400.ttf`
- `Ranade-500.ttf`
- `Ranade-700.ttf`
- `Gambarino-400.ttf`
- `GeistMono.ttf`

Jika memakai folder lain, tentukan variabel lingkungan `CABAI_PDF_FONTS_DIR` menuju folder tersebut sebelum menjalankan `python app.py`.

## Verifikasi

1. Instal dependensi: `python -m pip install -r requirements.txt`.
2. Jalankan aplikasi: `python app.py`.
3. Buka `/api/pdf-fonts` pada alamat aplikasi. Semua lima `embedded` harus bernilai `true`, dan `mode` harus `embedded`.
4. Jalankan U02 dan U07, lalu unduh PDF. Respons endpoint `/api/consult/pdf` memberikan header `X-Cabai-PDF-Font-Mode: embedded` saat kelima font berhasil didaftarkan.
5. Lakukan pengujian `python -m unittest -v test_validation test_progres2 test_final test_pdf_fonts`.

Bila font tidak tersedia atau tidak valid, endpoint akan menunjukkan `fallback`. PDF tetap dibuat dengan pengganti standar, tetapi **tidak sama persis** dengan rancangan Hallmark.

Catatan: jangan unggah font ke repository publik jika lisensinya tidak mengizinkan redistribusi. Pengunggahan dan hak penggunaan font merupakan tanggung jawab pemilik repository.
