# finance_intelligence

Aplikasi Android (Flutter) untuk **Finance Intelligence AI**.

## Menjalankan di emulator

```bash
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

`10.0.2.2` adalah alamat localhost komputer dari dalam emulator Android.

## Menjalankan di HP asli

HP asli **tidak** bisa memakai `10.0.2.2`. Backend harus berjalan di
komputer Anda dan dijangkau lewat alamat IP Wi-Fi rumah.

**1. Jalankan backend agar menerima koneksi dari jaringan lokal**

```bash
uvicorn app.main:app --reload --host 0.0.0.0
```

**2. Cari alamat IP komputer Anda**

```bash
ipconfig
```

Di bagian "Wi-Fi" cari "IPv4 Address", misalnya `192.168.1.10`.

**3. Jalankan aplikasi dengan alamat itu**

```bash
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000
```

**4. HP dan komputer harus di Wi-Fi yang sama**, dan firewall Windows
harus mengizinkan Python/Java untuk jaringan privat.

> Kalau backend dijalankan di internet, pakai alamat HTTPS-nya, misalnya
> `https://domain-anda`. APK rilis memakai `network_security_config.xml`,
> yang hanya mengizinkan HTTP biasa untuk alamat jaringan lokal.

## Kunci API AI

Aplikasi punya layar **Pengaturan AI** (Beranda → Pengaturan AI):

1. Pilih penyedia AI — Google Gemini, Claude (Anthropic), atau ChatGPT
   (OpenAI).
2. Masukkan kunci API milik Anda sendiri.
3. Tekan **Simpan Kunci**.

Kunci disimpan terenkripsi di perangkat (Keystore Android) dan dikirim ke
backend hanya saat fitur AI benar-benar dipakai. Backend tidak menyimpannya
dan tidak menuliskannya ke log. Kunci **tidak pernah** ditanam di dalam APK.

## Menjalankan tes

```bash
flutter test
flutter analyze
```
