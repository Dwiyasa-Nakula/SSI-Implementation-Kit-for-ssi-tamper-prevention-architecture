# SSI Revocation Protocol with Threshold Governance

**Arsitektur Terdesentralisasi untuk Self-Sovereign Identity (SSI) dengan Mekanisme Pencegahan Manipulasi**

Sebuah *proof-of-concept* (PoC) implementasi protokol pencabutan (revocation) identitas digital terdesentralisasi (Self-Sovereign Identity / SSI) yang menggunakan **Threshold Governance** dan Immutable Audit Logs (via **Sigstore Trillian/Rekor**). Jalur keamanan hasil peningkatan menggunakan bukti non-revokasi **AnonCreds** native dan adapter *fail-closed* menuju layanan **FROST threshold signing** eksternal. Baca [`docs/cryptographic-upgrade.md`](docs/cryptographic-upgrade.md) sebelum melakukan deployment atau menggunakan hasil evaluasi.

> **Pemberitahuan migrasi:** endpoint RSA accumulator/ZKP Python dipertahankan hanya untuk eksperimen historis; endpoint tersebut bukan sumber status otoritatif dan bukan bukti zero knowledge atau unlinkability. Bundle HMAC/Ed25519 lama telah dihapus. Penerbitan token kini memerlukan grup signer FROST terpisah dan group public key yang di-pin. Semua evaluasi lama harus dijalankan ulang.

Dokumen publikasi: [`ringkasan upgrade Q1`](docs/Q1_UPGRADE_SUMMARY.md), [`roadmap langkah demi langkah`](docs/Q1_EXECUTION_ROADMAP.md), dan [`panduan evaluasi`](evaluation_guide.md).

## ✨ Fitur Utama

### 1. Security & Tamper-Prevention

* **Threshold Governance (k-of-n):** Mencegah *single point of compromise*. Pencabutan kredensial (Revocation) memerlukan tanda tangan kriptografi (Ed25519) dari $k$ validator independen sebelum ditulis ke Ledger.
* **Immutable Audit Trail:** Setiap verifikasi sukses dicatat ke dalam **Transparency Log** (berbasis Merkle Tree via Trillian/Rekor) untuk memastikan sejarah verifikasi tidak dapat diubah diam-diam.
* **Zero-Zero Trust Network:** Komunikasi antar layanan dibatasi menggunakan **Kubernetes NetworkPolicies**. Hanya jalur spesifik (misal: Governance -> Issuer) yang diizinkan.
* **Secret Management:** Kredensial sensitif (Wallet Keys, DB Passwords, JWT Secrets) disuntikkan secara aman melalui Kubernetes Secrets, bukan hardcoded.

### 2. Performance & Reliability

* **Auto-Scaling (HPA):** Layanan *Verification Gateway* dan *Issuer Agent* secara otomatis menambah jumlah replika (Pods) saat penggunaan CPU meningkat >60%.
* **Distributed Rate Limiting:** Menggunakan **Redis** untuk menyinkronkan kuota *rate limit* di seluruh replika pod. Mencegah serangan DoS (Denial of Service) global.
* **Graceful Shutdown:** Menangani sinyal `SIGTERM` dari Kubernetes untuk menutup koneksi database dan menyelesaikan request aktif sebelum pod dimatikan.

### 3. Privacy Preservation

* **Verifiable Credentials & ZKP:** Verifikasi dilakukan tanpa pertukaran data mentah, menggunakan protokol *Present Proof* dari Hyperledger Aries.
* **Sanitized Errors:** Respons API ke klien dibersihkan dari *stack trace* sensitif untuk mencegah *information leakage*.

## 📂 Struktur Proyek

```
ssi-production-kit/
│
├── k8s/                        # Infrastruktur Kubernetes (Manifests)
│   └── deployment.yaml         # Definisi lengkap: Deployments, Services, HPA, Secrets, NetworkPolicies
│
├── src/
│   ├── governance-service/     # Layanan Gatekeeper (Threshold Logic)
│   │   ├── index.js            # Logika utama: Ed25519 Verify, Redis State, JWT Auth
│   │   ├── package.json        # Dependencies: helmet, redis, express
│   │   └── Dockerfile          # Definisi Container Image
│   │
│   └── verification-gateway/   # Middleware Verifikasi & Audit
│       ├── index.js            # Logika utama: Rate Limiting, Input Validation, Trillian Log
│       ├── package.json        # Dependencies: express-validator, rate-limit-redis
│       └── Dockerfile          # Definisi Container Image
│
└── README.md                   # Dokumentasi
```

## 🏛️ Arsitektur Sistem

![SSI Architecture](image/architechture-SSI-DID.png)

### Komponen Utama & Teknologi

1. **VDR (Verifiable Data Registry)**: Menggunakan **Hyperledger Indy** (4-nodes) yang berjalan kluster lokal (VON-Network).
2. **Identity Agents**: Menggunakan **Aries Cloud Agent Python (ACA-Py)** untuk peran **Issuer**, **Holder**, dan **Verifier**.
3. **ACA-Py / AnonCreds Status**: Bukti non-revokasi CL accumulator yang otoritatif dibuat oleh holder dan diverifikasi sebagai bagian presentasi AnonCreds teracak. Accumulator kustom lama hanya dapat dipakai sebagai *migration shadow* opsional.
4. **Governance Service (Tamper Prevention)**: Layanan Node.js kustom yang mengimplementasikan otorisasi bertanda tangan **k-of-n** bagi multi-admin. Kebijakan ini berbeda dari threshold cryptography; token verifikasi ditandatangani oleh grup FROST eksternal.
5. **Verification Gateway**: Middleware Node.js yang menangani verifikasi kredensial, proteksi **Distributed Rate Limiting** (via **Redis**), dan pencatatan audit trail.
6. **Transparency Log**: Menggunakan **Sigstore Trillian** & **Rekor** untuk menyediakan log audit verifikasi yang **Immutable** (tidak dapat diubah) berbasis Merkle Tree.
7. **Databases**:
   * **PostgreSQL**: Penyimpanan Wallet aman untuk ACA-Py.
   * **MySQL 8.0**: Penyimpanan data Merkle Tree untuk Sigstore Trillian.
   * **Redis**: State management untuk Rate Limiting, Accumulator cache, dan Governance quorum.

## 🗺️ Pemetaan Arsitektur (Architecture Mapping)

| Komponen Konseptual          | Teknologi / Implementasi   | Lokasi / Namespace                   | Port                      |
| :--------------------------- | :------------------------- | :----------------------------------- | :------------------------ |
| **VDR (Ledger)**       | Hyperledger Indy (4-Node)  | `ssi-network` (von-webserver)      | 8000 (Web), 9701-9708     |
| **ZKP Accumulator**    | Fast API Accumulator       | `ssi-network/accumulator-service`  | 8080                      |
| **Issuer Agent**       | ACA-Py (Government Issuer) | `ssi-network/issuer-agent`         | 8000 (CDTP), 8001 (Admin) |
| **Verifier Agent**     | ACA-Py (Sidecar)           | `ssi-network/verification-gateway` | 8020 (CDTP), 8021 (Admin) |
| **Tamper Prevention**  | Governance Service         | `ssi-network/governance-service`   | 3000                      |
| **Verification Logic** | Verification Gateway       | `ssi-network/verification-gateway` | 4000                      |
| **Transparency Log**   | Rekor Server               | `ssi-network/rekor-server`         | 3000                      |
| **Log Backend**        | Trillian Log Server        | `ssi-network/trillian-log-server`  | 8090 (HTTP), 8091 (gRPC)  |
| **Immutable Storage**  | MySQL 8.0                  | `ssi-network/trillian-mysql`       | 3306                      |

## 🏗️ Cara Menjalankan (Setup Guide)

### 1. Prasyarat

* **Docker Desktop** (dengan Kubernetes diaktifkan).
* **kubectl** CLI.
* **Git** & **Python 3**.

### 2. Build & Deploy SSI Kit

1. **Build Local Images**:

   ```powershell
   # Accumulator Service
   cd src/accumulator-service
   docker build -t dn06/ssi:accumulator-service-v7 .

   # Governance Service
   cd ../governance-service
   docker build -t dn06/ssi:governance-service-v4 .

   # Verification Gateway
   cd ../verification-gateway
   docker build -t dn06/ssi:gateway-middleware-v5 .
   ```
2. **Making Secrets Key**:

   ```powershell
   cp k8s-secrets.template.yaml k8s-secrets.yaml
   ```

   Edit file k8s-secrets.yaml dengan keys baru (generate baru).
   Generate nilai terpisah untuk `JWT_SECRET`, `GOVERNANCE_API_KEY`, dan
   secret lainnya. Contoh:

   ```powershell
   openssl rand -base64 32
   ```

   `GOVERNANCE_API_KEY` hanya diberikan kepada Governance Service dan
   Accumulator Service. API key umum tidak dapat mengeksekusi revocation.

   Apply secrets:

   ```powershell
   kubectl apply -f k8s-secrets.yaml
   ```
3. **Deploy ke Kubernetes**:

   ```powershell
   # Kembali ke root project
   kubectl apply -f k8s-deployment.yaml
   ```

### 4. Verifikasi Status

Pastikan semua pod berstatus `Running`:

```powershell
kubectl get pods -n ssi-network
```

## 🧪 Pengujian Otomatis (End-to-End Test)

Proyek ini menyertakan skrip Python untuk melakukan simulasi siklus hidup SSI lengkap (Issuance & Verification) secara otomatis tanpa perlu Mobile Wallet eksternal:

```powershell
# 1. Buka 3 terminal terpisah dan lakukan port-forward layanan K8s
kubectl port-forward svc/governance-service 3000:3000 -n ssi-network
kubectl port-forward svc/verification-gateway 4000:4000 -n ssi-network
kubectl port-forward svc/issuer-agent 8001:8001 -n ssi-network
kubectl port-forward svc/holder-agent 8031:8031 -n ssi-network
kubectl port-forward svc/accumulator-service 8080:8080 -n ssi-network

# 2. Jalankan skrip E2E di terminal baru
python src/test_e2e.py
```

Skrip ini akan secara otomatis:

1. Mendaftarkan DID secara otomatis pada VON Network lokal.
2. Memublikasikan Schema & Credential Definition.
3. Membuat koneksi OOB DIDComm antara Issuer & simulasi Holder Agent.
4. Menerbitkan Credential dari Issuer lalu menyimpannya di Holder.
5. Mensimulasikan Verification Gateway merikues dari Holder dan mencatat audit di Rekor.

## 🎛️ Skenario Pengujian Manual (Step-by-Step)

### A. Mekanisme Threshold Revocation (Admin)

Mencegah manipulasi hapus/cabut ijazah secara sepihak.

**Langkah 1: Ajukan Proposal (Butuh JWT Admin)**

```bash
# Ganti <JWT_ADMIN_TOKEN> dengan token valid
curl -X POST http://localhost:3000/proposals \
  -H "Authorization: Bearer <JWT_ADMIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "action": "REVOKE_CREDENTIAL",
    "payload": { "cred_rev_id": "1", "rev_reg_id": "RR-123" }
  }'
```

*Output: `{"proposalId": "uuid-123...", "status": "PENDING"}`*

**Langkah 2: Voting Validator (Threshold Security)**
Validator harus memberikan persetujuan kriptografi. Ulangi untuk 3 validator berbeda.

```bash
curl -X POST http://localhost:3000/proposals/<PROPOSAL_ID>/approve \
  -H "Content-Type: application/json" \
  -d '{
    "validatorId": "validator_1",
    "signature": "<ED25519_SIGNATURE>"
  }'
```

> **Hasil:** Setelah quorum tercapai (misal 3 dari 5), Governance Service otomatis memanggil Issuer Agent untuk menulis ke Ledger.

### B. Verifikasi Aman & Audit Trail (Verifier)

**Langkah 1: Kirim Permintaan Verifikasi**

```bash
curl -X POST http://localhost:4000/verify \
  -H "Authorization: Bearer <JWT_VERIFIER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "proof_request_data": {
      "name": "Check Degree",
      "version": "1.0",
      "requested_attributes": {
        "attr1_referent": { "name": "degree", "restrictions": [] }
      }
    }
  }'
```

**Langkah 2: Cek Log Audit di Rekor (Transparency Log)**
Anda bisa memverifikasi bahwa bukti audit telah dicatat secara permanen:

```bash
# Akses API Rekor secara langsung untuk melihat entri log
curl http://localhost:3000/api/v1/log/entries?logIndex=0
```

## 🛡️ Keamanan & Privasi

* **RBAC & Network Policies**: Isolasi trafik antar pod.
* **Secret Management**: Wallet keys disimpan sebagai K8s Secrets.
* **Zero-Knowledge Proofs**: Privasi Holder tetap terjaga melalui standar Hyperledger Aries.

---

*Project ini adalah tugas akhir untuk program sarjana Teknologi Informasi, Institut Teknologi Sepuluh Nopember, Surabaya.*
