# SSI System Evaluation & Benchmarking Guide

Dokumen ini menyediakan panduan teknis *step-by-step* untuk mengevaluasi kualitas rancangan sistem SSI berdasarkan metodologi Tugas Akhir.

---

## 🛠️ Daftar Alat (Toolbox)
*   **Keamanan & Fungsional**: `curl`, `Postman`, `Aries Toolbox`.
*   **Kinerja & Stress Test**: `k6` (JavaScript load testing), `Apache Benchmark (ab)`.
*   **Monitoring**: `kubectl top`, `Metric Server`, `Prometheus`.
*   **Audit**: `Rekor CLI`, `Trillian Log View`.

---

## 🔒 1. Evaluasi Keamanan (Security Evaluation)

### 1.1 Revocation Fraud Test
*   **Tujuan**: Menguji apakah admin tunggal bisa mencabut kredensial tanpa melalui Governance Service.
*   **Langkah**:
    1. Mencoba memanggil `/revocation/revoke` langsung ke port `8001` *Issuer Agent* dari luar cluster.
    2. Mencoba memanggil API tersebut dari pod lain di dalam cluster yang bukan `governance-service`.
*   **Hasil diharapkan**: `REJECTED` oleh NetworkPolicy atau `403 Forbidden`.

### 1.2 Replay Attack Resistance
*   **Tujuan**: Memastikan satu bukti (Presentation) tidak bisa dikirim ulang.
*   **Langkah**:
    1. Ambil payload `presentation` yang valid dari log Verifier Gateway.
    2. Kirim ulang payload yang sama ke `/verify`.
*   **Hasil diharapkan**: Verifikasi gagal karena `nonce` atau `timestamp` sudah kedaluwarsa.

### 1.3 Threat Modeling (STRIDE)
*   **Tujuan**: Analisis ancaman konseptual.
*   **Metode**: Gunakan tabel STRIDE untuk memetakan:
    *   **Spoofing**: Bagaimana Verifier tahu itu Issuer yang benar? (DID Ledger check).
    *   **Tampering**: Bagaimana audit trail di Rekor mencegah perubahan status?

---

## 🕵️ 2. Evaluasi Privasi (Privacy Evaluation)

### 2.1 Selective Disclosure Testing
*   **Langkah**:
    1. Buat Schema dengan 10 atribut (Nama, TGL Lahir, NIK, dll).
    2. Lakukan Proof Request yang hanya meminta 1 atribut (misal: "Age > 17").
    3. Cek di log Gateway apakah atribut lainnya (Nama/NIK) ikut terkirim.
*   **Hasil diharapkan**: Hanya atribut minimal yang terungkap.

### 2.2 ZKP Validation
*   **Langkah**: Gunakan **Indy CLI** untuk mengekstrak data dari Ledger dan memvalidasi struktur `anoncreds` proof. Pastikan data mentah tidak bocor melalui tanda tangan kriptografi.

---

## ⚡ 3. Evaluasi Kinerja (Performance Evaluation)

### 3.1 Issuance & Verification Latency
*   **Alat**: `k6`
*   **Langkah**: Jalankan script load test untuk mensimulasikan 100 request verifikasi secara bersamaan.
*   **Metrik**: Ukur rata-rata (avg), p95, dan p99 latency.
    ```bash
    # Contoh penggunaan k6
    k6 run --vus 10 --duration 30s test_script.js
    ```

### 3.2 Resource Usage (CPU/Memory)
*   **Langkah**: Saat load test berjalan, pantau beban infra:
    ```powershell
    kubectl top pods -n ssi-network
    ```
*   **Hasil**: Analisis efisiensi ACA-Py vs Node.js middleware.

---

## 🏛️ 4. Evaluasi Desentralisasi & Trust Model

### 4.1 Threshold Governance Simulation
*   **Langkah**:
    1. Set `THRESHOLD = 3` di Governance Service.
    2. Lakukan approval hanya dari 2 validator.
    3. Cek apakah status proposal berubah menjadi `EXECUTED`.
*   **Hasil diharapkan**: Status tetap `PENDING` dan perintah `revoke` tidak dikirim ke Issuer.

### 4.2 Trust Boundary Analysis
*   **Metode**: Analisis aliran data. Apakah ada titik tunggal yang jika mati, sistem total berhenti?
*   **Skenario**: Hapus pod `rekor-server`, apakah Gateway masih bisa melakukan verifikasi (Privacy vs Audit trade-off)?

---

## 📑 5. Compliance Review (Standard Audit)
Bandingkan desain sistem dengan poin-poin dari:
*   **eIDAS 2.0**: Level of Assurance (LoA).
*   **W3C DID**: Struktur DID Document yang tersimpan di Indy.

---
*Panduan ini disusun untuk menyelaraskan implementasi teknis dengan standar evaluasi akademik.*
