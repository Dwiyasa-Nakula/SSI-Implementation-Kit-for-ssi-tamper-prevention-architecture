# User Acceptance Testing (UAT)

## Sistem Self-Sovereign Identity dengan Threeshold Governance

| Informasi      | Nilai                                             |
| -------------- | ------------------------------------------------- |
| Proyek         | SSI Revocation Protocol with Threshold Governance |
| Jenis sistem   | Proof-of-Concept aplikasi SSI berbasis web        |
| Versi dokumen  | 1.1                                               |
| Tanggal        | 21 Juni 2026                                      |
| Status dokumen | Draft untuk pelaksanaan UAT                       |

## 1. Tujuan

Dokumen ini mendefinisikan kriteria penerimaan pengguna untuk memastikan sistem dapat digunakan oleh **Issuer**, **Holder**, dan **Verifier/Relying Party** dalam menjalankan siklus utama SSI:

1. membuat identitas dan koneksi DIDComm;
2. menerbitkan dan menerima Verifiable Credential;
3. membuat serta mempresentasikan bukti dengan selective disclosure dan ZKP;
4. memverifikasi kredensial menggunakan challenge nonce;
5. mencabut kredensial melalui governance 3-dari-5;
6. menyediakan audit trail dan transparency log.

UAT berfokus pada hasil yang terlihat oleh pengguna. Pengujian keamanan, privasi, kinerja, dan desentralisasi pada folder `Eval/` digunakan sebagai bukti pendukung, bukan pengganti UAT.

## 2. Ruang Lingkup

### 2.1 Termasuk

- Dashboard React dan gateway FastAPI.
- ACA-Py Issuer, Holder, dan Verifier.
- Hyperledger Indy/VON Network.
- Accumulator Service dan ZKP.
- Governance Service dengan threshold 3-dari-5.
- Verification Gateway.
- Transparency Log/Rekor.
- Live events, audit log, dan fraud alert.

### 2.2 Tidak Termasuk

- Identitas penduduk atau ijazah produksi.
- Wallet perangkat bergerak dan hardware-backed key.
- Integrasi lintas negara atau trust registry produksi.
- Pengujian disaster recovery skala produksi.
- Sertifikasi formal W3C, eIDAS 2.0, EUDI, atau PCTF.

## 3. Peran Penguji

| Peran                | Tanggung jawab                                                 |
| -------------------- | -------------------------------------------------------------- |
| Koordinator UAT      | Menyiapkan lingkungan, test data, dan rekap hasil              |
| Pengguna Issuer      | Menerbitkan serta mengajukan pencabutan kredensial             |
| Pengguna Holder      | Menerima, menyimpan, memilih atribut, dan mengirim proof       |
| Pengguna Verifier/RP | Meminta dan memeriksa bukti kredensial                         |
| Validator Governance | Memberikan persetujuan revokasi                                |
| Observer/Auditor     | Memeriksa accumulator, ledger, audit log, dan transparency log |

## 4. Kriteria Masuk

UAT dapat dimulai jika seluruh kondisi berikut terpenuhi:

- Deployment Kubernetes berhasil dan pod utama berstatus `Running`/`Ready`.
- Port-forward dan gateway dashboard telah berjalan sesuai `Frontend/DEMO_GUIDE.md`.
- Endpoint health Issuer, Holder, Verification Gateway, Governance, Accumulator, VON, dan Rekor dapat diakses.
- Indikator **LIVE** pada dashboard berwarna hijau.
- Issuer memiliki public DID yang terdaftar pada ledger.
- Minimal satu schema dan credential definition tersedia.
- Issuer dan Holder telah memiliki koneksi DIDComm aktif.
- Konfigurasi governance menggunakan `k = 3` dan `n = 5`.
- Data uji tidak menggunakan data pribadi nyata.
- Browser, waktu sistem, dan jaringan pengujian berfungsi normal.

## 5. Data Uji Utama

| Field                     | Nilai contoh            |
| ------------------------- | ----------------------- |
| Nama                      | Alice Smith             |
| Degree                    | Bachelor of Informatics |
| University                | ITS Surabaya            |
| GPA                       | 3.82                    |
| Date issued               | 2025-07-15              |
| Schema                    | Degree_Schema           |
| Credential definition tag | default                 |
| Predicate                 | `gpa >= 3.0`          |
| Requested attributes      | degree, university      |
| Threshold governance      | 3-dari-5 validator      |

Setiap pelaksanaan dapat menambahkan suffix unik pada nama schema untuk mencegah konflik dengan data ledger sebelumnya.

## 6. Kriteria Kelulusan Umum

Sistem dinyatakan **diterima** jika:

- 100% skenario prioritas **Critical** lulus.
- Minimal 90% dari seluruh skenario UAT lulus.
- Tidak ada defect Severity 1 atau Severity 2 yang masih terbuka.
- Issuance, presentation, verification, dan revocation dapat dilacak melalui bukti sistem.
- Atribut yang tidak dipilih Holder tidak tampil pada hasil Verifier.
- Kredensial yang telah dicabut tidak dapat menghasilkan hasil verifikasi valid.
- Revokasi tidak boleh efektif sebelum quorum 3 validator sah tercapai.
- Proof yang sama tidak dapat digunakan ulang dengan nonce yang sama.
- Token hasil verifikasi hanya diterbitkan untuk presentation yang valid.
- Audit log bersifat append-only dan epoch accumulator tidak pernah menurun.
- Target benchmark backend full round-trip verification adalah kurang dari 600 ms dan throughput 15–20 TPS sesuai target internal penelitian. Waktu interaksi UI, polling, penulisan ledger, dan persetujuan manual dicatat terpisah.

Keputusan **diterima dengan catatan** dapat diberikan jika hanya tersisa defect Severity 3 atau 4, terdapat workaround yang terdokumentasi, dan pemilik sistem menyetujui risikonya.

## 7. Skenario UAT

Kolom **Hasil Aktual**, **Status**, dan **Bukti** diisi saat pelaksanaan. Status menggunakan `PASS`, `FAIL`, `BLOCKED`, atau `NOT RUN`.

### 7.1 Lingkungan dan Kesiapan Sistem

| ID         | Prioritas | Skenario dan langkah ringkas                           | Hasil yang diharapkan                                                                                |
| ---------- | --------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| UAT-ENV-01 | Critical  | Buka dashboard setelah seluruh service dijalankan.     | Dashboard tampil tanpa error fatal dan indikator LIVE menjadi hijau maksimal 5 detik.                |
| UAT-ENV-02 | High      | Buka status service pada dashboard/endpoint health.    | Seluruh komponen utama menunjukkan status sehat dan komponen yang gagal ditampilkan secara jelas.    |
| UAT-ENV-03 | Medium    | Hentikan satu service pendukung, lalu lakukan refresh. | UI tidak blank/crash dan menampilkan pesan kegagalan yang dapat dipahami tanpa stack trace sensitif. |

### 7.2 Setup Issuer dan Koneksi

| ID         | Prioritas | Skenario dan langkah ringkas                                 | Hasil yang diharapkan                                                                   |
| ---------- | --------- | ------------------------------------------------------------ | --------------------------------------------------------------------------------------- |
| UAT-ISS-01 | Critical  | Provision public DID Issuer.                                 | DID dibuat, terdaftar, dan dapat ditemukan pada VDR ledger.                             |
| UAT-ISS-02 | Critical  | Publish schema dengan atribut data uji.                      | Schema berhasil ditulis ke ledger dan muncul pada daftar schema.                        |
| UAT-ISS-03 | Critical  | Publish credential definition dari schema.                   | Credential definition berhasil dibuat dan dapat dipilih untuk issuance.                 |
| UAT-CON-01 | Critical  | Issuer membuat invitation dan Holder melakukan Join Network. | Koneksi Issuer–Holder berstatus aktif/completed maksimal 15 detik pada kondisi normal. |
| UAT-CON-02 | High      | Kirim invitation yang rusak atau tidak lengkap.              | Koneksi ditolak dengan pesan validasi; tidak ada koneksi palsu yang tersimpan.          |

### 7.3 Penerbitan dan Penyimpanan Credential

| ID          | Prioritas | Skenario dan langkah ringkas                                                         | Hasil yang diharapkan                                                                                              |
| ----------- | --------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------ |
| UAT-CRED-01 | Critical  | Issuer memilih koneksi, credential definition, mengisi atribut, lalu mengirim offer. | Offer terkirim satu kali dan muncul pada Holder.                                                                   |
| UAT-CRED-02 | Critical  | Holder menerima credential offer.                                                    | Credential diterbitkan dan tersimpan pada wallet Holder dengan atribut yang sama seperti input Issuer.             |
| UAT-CRED-03 | Critical  | Periksa Accumulator setelah issuance selesai.                                        | Hash credential terdaftar, jumlah member bertambah, dan epoch meningkat. Hash mentah tidak tampil kepada Verifier. |
| UAT-CRED-04 | High      | Coba issuance tanpa koneksi atau credential definition.                              | Sistem menolak proses dan menunjukkan field yang harus diperbaiki.                                                 |
| UAT-CRED-05 | High      | Klik tombol issuance berulang saat request masih berjalan.                           | Sistem mencegah duplikasi offer/credential atau memberikan status idempotensi yang jelas.                          |

### 7.4 Holder, Selective Disclosure, dan ZKP

| ID         | Prioritas | Skenario dan langkah ringkas                                           | Hasil yang diharapkan                                                                             |
| ---------- | --------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| UAT-HLD-01 | Critical  | Holder membuka credential yang tersimpan.                              | Semua atribut credential dapat ditinjau oleh Holder.                                              |
| UAT-ZKP-01 | Critical  | Holder membuat non-membership proof menggunakan nonce aktif.           | Proof berhasil dibuat dan memuat witness/proof hash serta epoch tanpa mengekspos credential hash. |
| UAT-ZKP-02 | High      | Holder membuat predicate proof`gpa >= 3.0`.                          | Predicate dinyatakan valid tanpa membuka nilai GPA sebenarnya kepada Verifier.                    |
| UAT-ZKP-03 | High      | Holder mencoba predicate yang tidak terpenuhi, misalnya`gpa >= 4.0`. | Pembuatan/verifikasi proof ditolak dan tidak menghasilkan klaim valid.                            |
| UAT-PRV-01 | Critical  | Holder hanya memilih`degree` dan `university`, lalu membangun VP.  | VP hanya berisi atribut yang dipilih;`name`, `gpa`, dan `date_issued` tidak terungkap.      |
| UAT-PRV-02 | High      | Buat dua VP dari credential yang sama dengan nonce berbeda.            | Nonce, commitment, atau proof hash berbeda sehingga presentasi tidak mudah dikorelasikan.         |

### 7.5 Verifikasi oleh Relying Party

| ID         | Prioritas | Skenario dan langkah ringkas                           | Hasil yang diharapkan                                                                                      |
| ---------- | --------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| UAT-VER-01 | Critical  | Verifier menerbitkan challenge.                        | Sistem menghasilkan nonce unik dengan entropi memadai dan kode 6 karakter yang dapat dibaca pengguna.      |
| UAT-VER-02 | Critical  | Verifier meminta atribut`degree` dan `university`. | Proof request muncul pada Holder dan menampilkan atribut yang diminta.                                     |
| UAT-VER-03 | Critical  | Holder menyetujui dan mengirim presentation.           | Pipeline menyelesaikan validasi signature, nonce, status revocation, dan proof.                            |
| UAT-VER-04 | Critical  | Verifikasi presentation valid.                         | Verifier menampilkan status berhasil, hanya atribut yang diminta, dan threshold-signed verification token. |
| UAT-VER-05 | High      | Validasi token hasil verifikasi.                       | Token valid diterima; token yang diubah atau tidak lengkap ditolak.                                        |
| UAT-VER-06 | High      | Holder menolak/tidak merespons proof request.          | Verifier tetap dalam status menunggu atau timeout secara jelas dan tidak menerbitkan token.                |

### 7.6 Keamanan dan Negative Test

| ID         | Prioritas | Skenario dan langkah ringkas                                              | Hasil yang diharapkan                                                    |
| ---------- | --------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| UAT-SEC-01 | Critical  | Kirim ulang presentation/proof yang sama dengan nonce yang telah dipakai. | Percobaan kedua ditolak sebagai replay dan token baru tidak diterbitkan. |
| UAT-SEC-02 | Critical  | Ubah proof hash sebelum verifikasi.                                       | Proof ditolak karena integritas tidak valid.                             |
| UAT-SEC-03 | Critical  | Panggil operasi accumulator tanpa API key yang sah.                       | Request ditolak dengan HTTP 401/403 dan state tidak berubah.             |
| UAT-SEC-04 | Critical  | Buat proposal governance menggunakan JWT palsu.                           | Request ditolak dengan HTTP 401/403 dan proposal tidak dibuat.           |
| UAT-SEC-05 | High      | Gunakan proof dari epoch lama setelah state accumulator berubah.          | Proof ditolak atau ditandai`epoch_valid = false`.                      |
| UAT-SEC-06 | High      | Tambahkan credential hash yang sama dua kali.                             | Operasi kedua ditolak dan jumlah member tidak bertambah.                 |

### 7.7 Revocation dan Threshold Governance

| ID         | Prioritas | Skenario dan langkah ringkas                                      | Hasil yang diharapkan                                                                                 |
| ---------- | --------- | ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| UAT-REV-01 | Critical  | Issuer mengajukan revocation.                                     | Proposal berstatus`PENDING`; credential masih valid sebelum quorum tercapai.                        |
| UAT-REV-02 | Critical  | Dua validator berbeda menyetujui proposal.                        | Proposal tetap`PENDING`, accumulator belum berubah, dan credential masih dapat diverifikasi.        |
| UAT-REV-03 | Critical  | Validator ketiga memberikan approval sah.                         | Proposal menjadi`EXECUTED`, revocation dijalankan tepat satu kali, dan epoch accumulator meningkat. |
| UAT-REV-04 | Critical  | Verifikasi ulang credential setelah revocation dieksekusi.        | ZKP/verifikasi gagal karena credential telah dicabut dan token valid tidak diterbitkan.               |
| UAT-REV-05 | High      | Validator yang sama memberikan vote dua kali.                     | Vote kedua ditolak dan tidak menambah quorum.                                                         |
| UAT-REV-06 | High      | Coba revoke credential yang tidak terdaftar.                      | Request ditolak dengan status not found dan accumulator tidak berubah.                                |
| UAT-REV-07 | High      | Dua validator tidak tersedia, tiga validator lainnya tetap aktif. | Governance masih dapat mencapai quorum dan mengeksekusi proposal yang sah.                            |

### 7.8 Audit, Transparansi, dan Fraud Detection

| ID          | Prioritas | Skenario dan langkah ringkas                                         | Hasil yang diharapkan                                                                            |
| ----------- | --------- | -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| UAT-AUD-01  | Critical  | Periksa audit log setelah ADD dan REVOKE.                            | Kedua operasi tercatat dengan epoch dan timestamp berurutan serta tidak dapat diedit melalui UI. |
| UAT-AUD-02  | Critical  | Periksa Transparency Log setelah verifikasi berhasil.                | Entri baru tersedia pada Rekor/Trillian dan tree size tidak menurun.                             |
| UAT-AUD-03  | High      | Lakukan beberapa operasi accumulator.                                | Epoch selalu bertambah atau tetap; tidak pernah rollback.                                        |
| UAT-FRD-01  | High      | Simulasikan revocation cepat berulang sesuai data uji terisolasi.    | Fraud detector menghasilkan alert`RAPID_REVOCATION` atau alert setara.                         |
| UAT-LIVE-01 | Medium    | Jalankan issuance, proof, dan revocation sambil membuka Live Events. | Event muncul otomatis tanpa refresh manual dan sesuai urutan operasi.                            |

## 8. Lembar Pencatatan Hasil

Gunakan satu baris untuk setiap ID skenario.

| ID UAT  | Tanggal    | Penguji | Hasil Aktual | Status  | ID Defect | Bukti/Screenshot |
| ------- | ---------- | ------- | ------------ | ------- | --------- | ---------------- |
| UAT-... | YYYY-MM-DD | Nama    |              | NOT RUN |           |                  |

## 9. Klasifikasi Defect

| Severity               | Definisi                                                                         | Contoh                                                                 |
| ---------------------- | -------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Severity 1 — Critical | Fungsi inti gagal total, kehilangan/integritas data, atau bypass keamanan kritis | Credential palsu diterima; revocation dapat dilakukan tanpa quorum     |
| Severity 2 — High     | Fungsi utama gagal dan tidak ada workaround yang layak                           | Holder tidak dapat menerima credential; revoked credential tetap lolos |
| Severity 3 — Medium   | Fungsi terganggu tetapi tersedia workaround                                      | Live event terlambat tetapi data benar setelah refresh                 |
| Severity 4 — Low      | Masalah minor, kosmetik, atau teks                                               | Label tidak konsisten atau layout terpotong                            |

Format defect minimum:

```text
ID Defect:
ID UAT:
Environment:
Precondition:
Steps to Reproduce:
Expected Result:
Actual Result:
Severity:
Evidence:
Owner:
Status:
```

## 10. Status Perbaikan Gap Implementasi

Per 21 Juni 2026, alur revocation telah diubah agar:

1. `POST /issuer/revoke` hanya membuat proposal governance yang idempotent;
2. accumulator tidak berubah selama proposal masih `PENDING`;
3. setiap vote diverifikasi menggunakan signature Ed25519 validator;
4. vote harus berasal dari validator unik;
5. vote ketiga mengeksekusi revocation melalui kredensial service khusus;
6. `proposal_id` mencegah eksekusi accumulator lebih dari satu kali;
7. state proposal dan distributed lock disimpan pada Redis.

Integration check tersedia pada `test/test_governance_uat.py`. Status gap tetap
**belum ditutup secara formal** sampai UAT-REV-01, UAT-REV-02, dan UAT-REV-03
dijalankan pada deployment aktual serta bukti epoch/member count dilampirkan.

Tombol validator pada dashboard merupakan simulator PoC. Penggunaan validator
independen dan penyimpanan private key pada perangkat/HSM terpisah tetap menjadi
persyaratan deployment produksi, tetapi tidak menjadi blocker untuk UAT PoC.

## 11. Kriteria Keluar dan Sign-off

UAT selesai ketika:

- semua skenario Critical telah dijalankan;
- seluruh bukti pengujian telah disimpan;
- defect telah ditutup atau diterima risikonya secara tertulis;
- ringkasan hasil telah disetujui oleh pihak terkait.

| Peran                     | Nama | Keputusan                           | Tanggal | Tanda tangan |
| ------------------------- | ---- | ----------------------------------- | ------- | ------------ |
| Koordinator UAT           |      | Diterima / Ditolak / Dengan catatan |         |              |
| Perwakilan Issuer         |      | Diterima / Ditolak / Dengan catatan |         |              |
| Perwakilan Holder         |      | Diterima / Ditolak / Dengan catatan |         |              |
| Perwakilan Verifier       |      | Diterima / Ditolak / Dengan catatan |         |              |
| Pemilik Sistem/Pembimbing |      | Diterima / Ditolak / Dengan catatan |         |              |

## 12. Referensi Internal

- `readme.md`
- `Frontend/DEMO_GUIDE.md`
- `evaluation_guide.md`
- `BAB 3.md`
- `test/test_e2e.py`
- `Eval/eval_security.py`
- `Eval/eval_privacy.py`
- `Eval/eval_performance.py`
- `Eval/eval_decentralisation.py`
- `Eval/eval_compliance.py`
