---
title: |
  Arsitektur *Self-Sovereign Identity* Berbasis *Blockchain* dengan
  Akumulator Revokasi dan Tata Kelola Multi-Pihak: Implementasi dan
  Evaluasi *Proof-of-Concept*
---
**Dwiyasa Nakula, Hafara Firdausi, Fuad Dary Rosyadi**
Departemen Teknologi Informasi, Institut Teknologi Sepuluh Nopember, Surabaya, Indonesia
*e-mail*: dwinakula6@gmail.com

### Abstrak

Ekosistem identitas digital untuk layanan publik memerlukan verifikasi yang dapat diaudit tanpa memusatkan seluruh data pribadi atau memberikan kewenangan perubahan status kepada satu administrator. Penelitian ini merancang dan mengevaluasi *proof-of-concept* (PoC) arsitektur *Self-Sovereign Identity* (SSI) yang mengintegrasikan Hyperledger Indy, Aries Cloud Agent Python, akumulator RSA untuk himpunan kredensial tercabut, persetujuan multi-pihak 3-dari-5, pemeriksaan *nonce*, dan *transparency log* Rekor/Trillian. Evaluasi dilakukan pada laptop, PC, dan kluster k3s lintas perangkat melalui Tailscale. Sepuluh uji penyalahgunaan terisolasi berhasil ditolak; uji penerimaan akhir mencatat 35 dari 35 skenario yang dijalankan berhasil dan enam skenario tidak dijalankan. Verifikasi *round-trip* menghasilkan latensi rata-rata 586,88 ms pada laptop, 684,11 ms pada PC, dan 741,44 ms pada k3s, dengan *throughput* 2,75; 2,64; dan 1,37 operasi per detik. Persetujuan tiga validator mencegah satu atau dua validator mengeksekusi revokasi, sedangkan log menyediakan bukti inklusi. Implementasi ini berhasil menggabungkan multi-tanda-tangan Ed25519 untuk desentralisasi tata kelola dan komitmen hash dengan saksi Bézout pada akumulator RSA untuk verifikasi status revokasi yang efisien dan aman. Hasil evaluasi menunjukkan bahwa arsitektur yang diusulkan layak sebagai fondasi teknis yang aman, privat, dan terdesentralisasi bagi pengembangan ekosistem identitas digital nasional.

**Kata Kunci:** *Self-Sovereign Identity*, *Verifiable Credential*, akumulator RSA, revokasi, tata kelola multi-pihak.

### Abstract

Digital identity ecosystems for public services require auditable verification without centralizing all personal data or granting one administrator unilateral authority over credential status. This study evaluates a proof-of-concept Self-Sovereign Identity architecture integrating Hyperledger Indy, Aries Cloud Agent Python, an RSA accumulator over revoked credentials, 3-out-of-5 approval, nonce checking, and a Rekor/Trillian transparency log. All ten isolated misuse tests were rejected; final acceptance testing recorded 35 successful executed scenarios and six scenarios not run. Mean round-trip latency was 586.88 ms on a laptop, 684.11 ms on a PC, and 741.44 ms on k3s. The proposed architecture successfully implements an Ed25519-based multi-signature consensus for decentralized governance and a hash commitment with a Bézout witness on an RSA accumulator for efficient, privacy-preserving revocation verification. The results establish the technical feasibility, security, and privacy of the integrated design, providing a robust foundation for future national-scale digital identity systems.

**Keywords:** *Self-Sovereign Identity*, *Verifiable Credential*, RSA accumulator, revocation, multi-party governance.

# I. PENDAHULUAN

Transformasi layanan publik meningkatkan kebutuhan akan identitas digital yang dapat diverifikasi lintas organisasi. Model terpusat dan terfederasi menyederhanakan administrasi, tetapi menempatkan data dan keputusan otorisasi pada penyedia identitas tertentu. Konsekuensinya meliputi titik kegagalan tunggal, korelasi aktivitas pengguna, dan ketergantungan operasional kepada pengelola pusat [1], [2]. Di Indonesia, pemrosesan tersebut juga harus memperhatikan prinsip pelindungan data pribadi dalam Undang-Undang Nomor 27 Tahun 2022 [3].

SSI memisahkan peran *issuer*, *holder*, dan *verifier*. *Issuer* menerbitkan *Verifiable Credential* (VC), *holder* menyimpan kredensial dan membentuk *Verifiable Presentation* (VP), sedangkan *verifier* memvalidasi presentasi. *Decentralized Identifier* (DID) menyediakan pengenal dan material verifikasi melalui *Verifiable Data Registry* (VDR) [4]. W3C VC Data Model 2.0 menetapkan model data kredensial dan presentasi, tetapi tidak mewajibkan satu format bukti kriptografis [5]. Kepatuhan pada model data karena itu tidak otomatis menjamin privasi, keamanan revokasi, atau desentralisasi tata kelola.

Tiga kesenjangan menjadi fokus penelitian. Pertama, *permissioned ledger* tidak dengan sendirinya menghilangkan konsentrasi kewenangan; administrator yang dapat mencabut kredensial secara sepihak tetap menjadi titik manipulasi. Kedua, pemeriksaan status dapat menimbulkan korelasi jika verifier mengirim pengenal stabil. Ketiga, log aplikasi biasa dapat diubah pengelola sehingga tidak cukup sebagai bukti audit independen. Literatur telah membahas evaluasi SSI [6], SSI sebagai layanan [7], akuntabilitas [8], dan autentikasi anonim berbasis bukti *zero-knowledge* [9]. Evaluasi integrasi tata kelola revokasi multi-pihak, akumulator, pencegahan *replay*, dan log transparansi pada satu PoC masih terbatas.

Penelitian ini menjawab empat pertanyaan: (1) apakah persetujuan 3-dari-5 mencegah revokasi oleh satu atau dua validator; (2) apakah saksi non-keanggotaan, *nonce*, dan pengikatan hash mendeteksi manipulasi yang diuji tanpa mengirim *credential hash* mentah kepada verifier; (3) berapa biaya kinerja pada tiga konfigurasi infrastruktur; dan (4) batas apa yang tersisa sebelum pendekatan dapat dibawa ke produksi.

Kontribusi penelitian adalah: (1) arsitektur PoC yang mengintegrasikan siklus SSI dengan akumulator revokasi, persetujuan multi-pihak, pencegahan *replay*, dan log transparansi; (2) implementasi revokasi berbasis himpunan kredensial tercabut beserta epoch; (3) evaluasi keamanan fungsional, privasi, kinerja, distribusi kewenangan, dan kesesuaian standar; serta (4) pemisahan eksplisit antara properti yang diimplementasikan dan properti kriptografis yang masih menjadi pekerjaan lanjutan.

Ruang lingkup penelitian dibatasi pada kelayakan teknis dan pengujian terkontrol. Artikel tidak menilai penerimaan masyarakat, biaya operasional nasional, dampak kebijakan, aksesibilitas wallet, atau kesetaraan akses warga. Istilah ekosistem identitas digital nasional digunakan sebagai konteks kebutuhan, bukan sebagai populasi tempat hasil diuji. Pembatasan ini penting karena keberhasilan pertukaran kredensial dan revokasi tidak dengan sendirinya menjawab persoalan tata kelola publik, perlindungan kelompok rentan, mekanisme pemulihan identitas, dan akuntabilitas lembaga. Evaluasi berfokus pada apakah komponen dapat diintegrasikan, bagaimana kontrol merespons skenario yang ditentukan, dan biaya komputasi pada infrastruktur yang tersedia.

# II. URAIAN PENELITIAN

## A. SSI, DID, dan VC

Tinjauan sistematis Schardong dan Custódio menunjukkan bahwa SSI mencakup implementasi dan model kepercayaan yang beragam [2]. Klaim “terdesentralisasi” harus dinilai dari lokasi data, kontrol kunci, tata kelola, dan ketergantungan operasional, bukan dari keberadaan *blockchain* saja. DID Core mendefinisikan sintaks, dokumen DID, metode verifikasi, dan resolusi [4]; VC Data Model 2.0 mendefinisikan relasi *issuer–holder–verifier* serta struktur kredensial dan presentasi [5].

Satybaldy *dkk.* mengusulkan kerangka evaluasi SSI [10]. Siqueira *dkk.* menunjukkan biaya kinerja Indy/Aries [6]. Ding dan Sato menempatkan komponen SSI sebagai layanan [7], sedangkan Lyu *dkk.* menambahkan akuntabilitas [8]. Penelitian ini tidak mengusulkan primitive kriptografi baru; kebaruannya terletak pada integrasi dan evaluasi lintas lapisan pada PoC.

## B. Akumulator RSA untuk Status Revokasi

Akumulator memadatkan himpunan elemen menjadi satu nilai. *Dynamic accumulator* mendukung revokasi kredensial anonim [11], sedangkan *universal accumulator* menyediakan bukti non-keanggotaan [12]. Setiap *credential hash* $h_i$ dipetakan secara deterministik menjadi prima 128-bit $p_i$ melalui SHA-256, reduksi, dan fungsi *nextprime*. Akumulator menyimpan himpunan prima kredensial tercabut $R=\{p_1,\ldots,p_m\}$:

$$
A_R=g^{\prod_{p_i\in R}p_i}\pmod n.
$$

Untuk $p_x\notin R$, terdapat $a,b\in\mathbb{Z}$ yang memenuhi

$$
a\prod_{p_i\in R}p_i+b p_x=1.
$$

Dengan $d=g^b\pmod n$, verifier memeriksa

$$
A_R^a d^{p_x}\equiv g\pmod n.
$$

Persamaan membuktikan non-keanggotaan $p_x$ terhadap himpunan revokasi pada epoch tertentu. Implementasi memelihara akumulator aktif secara terpisah. Revokasi menambahkan elemen ke $A_R$ dan menghapusnya dari himpunan aktif—bukan menghapus elemen dari akumulator revokasi.

## C. Batas antara Komitmen Hash dan Zero-Knowledge Proof

Definisi formal *zero-knowledge* mensyaratkan bahwa verifier tidak memperoleh pengetahuan selain kebenaran pernyataan [13]. PoC membentuk

$$
C=\operatorname{SHA256}(h\parallel\text{nonce}\parallel r)
$$

dan mengikat $C$, saksi $(a,d)$, serta *nonce* dalam *proof hash*. Verifier memeriksa persamaan akumulator, integritas hash, dan kesegaran epoch. Namun, PoC tidak membuktikan bahwa $p_x$ diturunkan dari $h$ di dalam $C$ tanpa membuka preimage. Layanan juga membentuk bukti atas nama *holder*. Modul predikat hanya memeriksa nilai pada sisi pembuat lalu mengikat hasil dengan hash; verifier tidak membuktikan sendiri bahwa nilai tersembunyi memenuhi rentang. Istilah yang tepat ialah **komitmen hash dan bukti non-keanggotaan akumulator**, bukan ZKP formal atau *range proof*.

## D. Tata Kelola Multi-Pihak dan Log Transparansi

Lima validator menandatangani pesan proposal dengan Ed25519. Sistem memverifikasi validator, menolak suara ganda, dan mengeksekusi perubahan setelah tiga persetujuan unik. Ini adalah *k-of-n multi-signature approval*, bukan tanda tangan ambang teragregasi. Jalur token juga memiliki tanda tangan sintetis berbasis HMAC ketika validator tidak tersedia; jalur simulasi ini tidak sesuai untuk produksi.

Rekor/Trillian menyediakan log Merkle yang bersifat *tamper-evident*: inkonsistensi dapat dideteksi jika klien memeriksa bukti inklusi dan konsistensi [14]. Log tidak mencegah seluruh manipulasi dan tidak menggantikan monitor eksternal.

### Tabel I. Perbandingan Fokus Penelitian

| Pendekatan           | Fokus                        | Revokasi privat | Tata kelola multi-pihak |       Audit Merkle       |
| :------------------- | :--------------------------- | :-------------: | :---------------------: | :----------------------: |
| Siqueira*dkk.* [6] | Kinerja Indy/Aries           |       —       |          Tidak          |          Tidak          |
| Ding dan Sato [7]    | SSI sebagai layanan          |    Terbatas    |          Tidak          |          Tidak          |
| Lyu*dkk.* [8]      | SSI dengan akuntabilitas     |       Ya       |     *Peer review*     | *Blockchain oversight* |
| Zhao*dkk.* [9]     | Autentikasi anonim           |       Ya       |          Tidak          |          Tidak          |
| Penelitian ini       | Integrasi revokasi dan audit |     Parsial     |    3-dari-5 Ed25519    |      Rekor/Trillian      |

## E. Arsitektur dan Model Ancaman

### 1. Komponen dan Alur Sistem

Arsitektur terdiri atas: (1) VDR Hyperledger Indy/VON-Network untuk DID, skema, dan definisi kredensial; (2) ACA-Py untuk DIDComm, penerbitan, wallet, dan presentasi; (3) Accumulator Service untuk himpunan aktif dan tercabut, pemetaan *hash-to-prime*, saksi, serta epoch; (4) modul komitmen dan bukti; (5) Governance Service untuk proposal dan verifikasi tanda tangan; (6) Verification Gateway untuk presentasi, *nonce*, paket bukti, serta token hasil; dan (7) Rekor/Trillian untuk catatan berbasis Merkle tree.

```text
Issuer/ACA-Py ── VC ──> Holder/ACA-Py ── VP + bukti ──> Verification Gateway
      │                     │                                  │
      └──────────────> Indy VDR <──────────────────────────────┤
                             └── Accumulator Service <──────────┤
                                         ▲                     │
                                Governance 3-dari-5             │
                                         └──────── Rekor/Trillian
```

**Gambar 1.** Aliran penerbitan, verifikasi, revokasi, dan audit pada PoC.

Pada penerbitan, issuer dan holder menyelesaikan pertukaran kredensial melalui ACA-Py. *Credential hash* ditambahkan ke himpunan aktif dan epoch dinaikkan. Pada verifikasi, verifier menerbitkan *nonce* 256-bit. Holder mengirim VP dan meminta paket non-keanggotaan terhadap himpunan revokasi. Gateway memeriksa hasil presentasi ACA-Py, keunikan *nonce* melalui Redis, persamaan akumulator, pengikatan hash, dan epoch. Hasil dibungkus sebagai token PoC.

Pada revokasi, administrator terautentikasi membuat proposal. Validator menandatangani representasi proposal yang sama dan hanya dapat memberikan satu suara. Dua tanda tangan mempertahankan status PENDING; tanda tangan ketiga mengeksekusi revokasi, memindahkan elemen dari himpunan aktif ke himpunan tercabut, menaikkan epoch, dan mencatat peristiwa. Setelah itu, layanan menolak pembuatan saksi non-keanggotaan untuk kredensial tersebut.

Setiap alur melintasi batas kepercayaan yang berbeda. ACA-Py wallet dipercaya melindungi kunci dan kredensial holder. VDR dipercaya menyediakan status DID yang konsisten, tetapi tidak dipercaya untuk menyimpan atribut pribadi. Accumulator Service dipercaya memetakan hash ke prima dan memelihara himpunan dengan benar; verifier tetap memeriksa persamaan agar kesalahan saksi dapat dideteksi. Governance Service dipercaya mengikat tanda tangan pada proposal yang sama serta mengeksekusi tepat satu kali. Verification Gateway menjadi titik penggabungan keputusan dan karena itu tidak boleh dianggap netral hanya karena komponen lain terdistribusi. Rekor dipercaya untuk menerima entri, sedangkan integritas historisnya seharusnya diperiksa oleh monitor.

| Komponen             | Data sensitif yang diproses       | Keputusan keamanan     | Batas PoC                           |
| :------------------- | :-------------------------------- | :--------------------- | :---------------------------------- |
| Holder/ACA-Py        | VC dan atribut                    | Persetujuan presentasi | Pemulihan wallet tidak diuji        |
| Indy VDR             | DID, skema, definisi              | Resolusi kunci issuer  | Tata kelola ledger di luar evaluasi |
| Accumulator Service  | *Credential hash*, prima, saksi | Status aktif/tercabut  | Layanan mengetahui hash             |
| Governance Service   | Proposal dan tanda tangan         | Kuorum revokasi        | Lima validator statis               |
| Verification Gateway | VP,*nonce*, paket bukti         | Keputusan dan token    | Titik penggabungan terpusat         |
| Rekor/Trillian       | Hash peristiwa                    | Bukti inklusi          | Monitor konsistensi belum tersedia  |

Tidak ada ==PII== yang dirancang untuk ditulis ke VDR atau Rekor. Meskipun demikian, istilah “tanpa ==PII==” tidak otomatis berarti tanpa risiko privasi. DID, waktu transaksi, skema, akar akumulator, dan hash peristiwa dapat menjadi metadata yang dapat dikorelasikan. Penilaian produksi harus mempertimbangkan siapa yang dapat membaca metadata, berapa lama data disimpan, dan apakah kombinasi beberapa sumber dapat mengidentifikasi holder.

Konsistensi antarlayanan bergantung pada urutan operasi. Revokasi baru dianggap efektif setelah proposal dieksekusi, himpunan tercabut diperbarui, epoch naik, dan verifier menggunakan epoch tersebut. Kegagalan di tengah urutan dapat menghasilkan proposal berstatus disetujui tetapi status belum berubah, atau status berubah tanpa entri audit. Implementasi memiliki status EXECUTION_FAILED untuk sebagian kegagalan, tetapi penelitian belum memodelkan transaksi terdistribusi, kompensasi, atau pemulihan otomatis. Oleh sebab itu, istilah *end-to-end* pada artikel merujuk pada lintasan pengujian normal, bukan jaminan atomisitas pada seluruh kegagalan.

### 2. Model Ancaman dan Asumsi

Aset yang dilindungi adalah kunci issuer dan validator, integritas status revokasi, *freshness* presentasi, kerahasiaan atribut yang tidak diminta, dan keterlacakan perubahan administratif. Adversari yang diuji dapat memalsukan JWT, mengulang *nonce*, mengubah paket bukti, menggunakan epoch lama, mengakses endpoint tanpa API key, mengirim operasi duplikat, atau menguasai paling banyak dua validator.

Adversari tidak diasumsikan dapat memecahkan Ed25519, SHA-256, atau strong-RSA; menguasai tiga validator; mencuri kunci holder/issuer; mengendalikan seluruh layanan dan monitor log; atau mengeksploitasi *side channel*. Konsekuensinya, kompromi tiga validator tetap dapat menyetujui proposal berbahaya. *Permissioned ledger* dan layanan pusat juga masih memerlukan operator tepercaya. Accumulator Service mengetahui *credential hash* karena bukti dibentuk atas nama holder, sedangkan ketersediaan dan pemulihan kunci tidak dievaluasi.

### 3. Invarian Keamanan dan Keputusan Desain

Perancangan menetapkan lima invarian yang dapat diuji. Pertama, **otorisasi mutasi**: penambahan status hanya dapat dipanggil dengan API key, sedangkan revokasi harus berasal dari proposal terautentikasi dan tiga suara unik. Kedua, **monotonisitas status**: setiap ADD atau REVOKE yang berhasil menaikkan epoch dan kredensial tercabut tidak dapat ditambahkan kembali melalui API normal. Ketiga, **kesegaran presentasi**: satu *nonce* hanya dapat diterima sekali selama TTL lima menit. Keempat, **konsistensi bukti**: paket harus memenuhi persamaan non-keanggotaan, pengikatan hash, dan epoch terkini. Kelima, **keterlacakan**: mutasi menghasilkan catatan berurutan dan peristiwa verifikasi dapat dimasukkan ke Rekor.

Invarian tersebut sengaja dipisahkan dari asumsi kriptografis. API key dan JWT adalah kontrol akses aplikasi, bukan bukti kriptografis bahwa pemanggil memiliki kewenangan hukum. Epoch mencegah penggunaan paket lama hanya jika verifier memperoleh epoch terbaru dari sumber yang autentik. Redis mencegah *replay* pada satu domain penyimpanan, tetapi konsistensi lintas replika belum diuji. Demikian pula, Rekor membuat perubahan dapat diaudit hanya jika akar dan bukti diperiksa oleh pihak yang tidak sepenuhnya bergantung pada operator log.

Konfigurasi 3-dari-5 dipilih sebagai kompromi ketersediaan dan toleransi kompromi pada demonstrator. Sistem masih dapat berjalan ketika dua validator tidak tersedia, tetapi tiga kunci yang berkolusi dapat mengendalikan keputusan. Konfigurasi ini tidak diklaim optimal untuk ekosistem nasional. Penentuan ambang produksi harus mempertimbangkan jumlah institusi, kemungkinan kegagalan bersama, lokasi geografis, prosedur pergantian anggota, dan waktu respons insiden.

Akumulator revokasi dipisahkan dari akumulator aktif agar pertanyaan verifikasi dapat dinyatakan sebagai “elemen tidak berada dalam himpunan tercabut”. Keuntungan desain ini ialah ukuran himpunan dapat tetap kecil ketika revokasi jarang. Kerugiannya ialah *prime representative* diturunkan secara deterministik dan dapat menjadi pengenal stabil. Menambahkan *salt* tanpa rancangan protokol yang konsisten juga bukan perbaikan langsung karena issuer, holder, dan verifier harus menyepakati cara mengikat salt dengan kredensial. Persoalan tersebut memerlukan protokol formal, bukan perubahan hash ad hoc.

Paket hasil verifikasi memuat beberapa tanda tangan independen di dalam token yang dibungkus HS256. Struktur ini memudahkan demonstrasi kuorum, tetapi memperkenalkan ketergantungan pada rahasia JWT bersama dan ukuran token yang meningkat linear terhadap jumlah tanda tangan. Implementasi produksi perlu memverifikasi seluruh kunci publik validator, menolak identitas validator duplikat, menghapus mode sintetis, dan menentukan format token interoperabel.

## F. Metodologi Evaluasi

### 1. Desain Eksperimen

Penelitian menggunakan data mahasiswa tiruan dengan atribut seperti NIK sintetis, nama, tanggal lahir, program studi, IPK, dan tanggal kelulusan; tidak ada data penduduk nyata. Perangkat lunak utama meliputi Python 3.12, FastAPI, Node.js/Express, Redis, PostgreSQL, MySQL, Docker, Kubernetes/k3s, ACA-Py 0.9.0, VON-Network, Rekor, dan Trillian.

Eksperimen dijalankan pada tiga lingkungan:

- **Laptop:** HP Victus 16, AMD Ryzen 7 7840HS, RAM 24 GB, SSD NVMe 1 TB.
- **PC-LAB:** Intel Core i9-14900K, RAM 128 GB, SSD NVMe 1 TB.
- **k3s terdistribusi:** layanan dibagi antara laptop dan PC-LAB melalui Tailscale/WireGuard.

Setiap operasi kinerja menjalani *warm-up*. Nilai tabel utama berasal dari lima sesi, masing-masing 100 iterasi. Rata-rata dan *throughput* dipertahankan karena hanya keduanya yang tersedia secara konsisten untuk ketiga lingkungan pada artefak ringkas. Skrip mampu menghasilkan median, P95, P99, simpangan baku, koefisien variasi, dan interval kepercayaan, tetapi artikel tidak merekonstruksi statistik yang tidak tersimpan pada rekap lintas lingkungan. Prinsip pengukuran mengikuti Jain [15]: konfigurasi harus dinyatakan, beban diulang, dan hasil ditafsirkan dalam konteks lingkungan.

### 2. Dimensi dan Kriteria

| Dimensi               |     Skenario     | Kriteria keberhasilan                                        |
| :-------------------- | :--------------: | :----------------------------------------------------------- |
| Keamanan fungsional   |  ATK-01–ATK-10  | Permintaan berbahaya ditolak atau mutasi dicegah             |
| Privasi               |  PRI-01–PRI-08  | Paparan data dan keterkaitan sesuai batas yang didefinisikan |
| Kinerja               | PERF-01–PERF-10 | Latensi dan operasi per detik tercatat                       |
| Skalabilitas mikro    |  15–205 elemen  | Perubahan latensi terhadap ukuran himpunan tercatat          |
| Distribusi kewenangan |  DEC-01–DEC-08  | Kuorum, suara unik, epoch, dan audit sesuai desain           |
| Kesesuaian standar    |     27 butir     | Bukti dipetakan sebagai penuh, parsial, atau N/A             |

Uji keamanan mengacu pada praktik validasi JWT [16], keamanan API OWASP [17], serta properti akumulator. Keberhasilan uji negatif hanya membuktikan perilaku input dan konfigurasi yang diuji; hasil bukan audit penetrasi atau pembuktian formal. Penilaian kesesuaian memetakan implementasi terhadap DID/VC, EUDI Wallet Architecture and Reference Framework, dan Pan-Canadian Trust Framework [18], [19]. Pemetaan ini merupakan *self-assessment*, bukan sertifikasi.

Variabel bebas adalah jenis operasi, lingkungan, dan ukuran himpunan; variabel terikat ialah latensi, *throughput*, keputusan verifikasi, dan perubahan status. Tidak terdapat kontrol penuh terhadap penjadwalan kontainer, kondisi jaringan, temperatur perangkat, atau proses latar. Operasi berjalan berurutan, sehingga TPS dihitung dari durasi operasi dan bukan uji beban pengguna konkuren.

### 3. Prosedur Pengujian

Pengujian keamanan menggunakan pola *negative testing*. Setiap skenario dimulai dari status layanan yang dapat diakses, kemudian satu bagian permintaan diubah: token autentikasi, *nonce*, saksi, epoch, komitmen, API key, atau identitas elemen. Keberhasilan ditentukan melalui kode respons, isi keputusan, dan pemeriksaan bahwa jumlah anggota atau epoch tidak berubah ketika mutasi harus ditolak. ATK-05 berbeda dari skenario lain karena kriterianya adalah munculnya peringatan, bukan penolakan otomatis. Dengan demikian, tabel keamanan tidak boleh dibaca sebagai sepuluh serangan yang seluruhnya “dicegah”.

Pengujian privasi merupakan inspeksi aliran data, bukan pengukuran anonimitas terhadap adversari statistik. PRI-01 dan PRI-08 menghitung atribut yang muncul pada presentasi. PRI-02 memeriksa bahwa *credential hash* mentah tidak terdapat dalam paket verifier. PRI-03 membandingkan nilai input di sisi pembuat dengan bidang yang diterima verifier. PRI-04 membentuk dua paket dari kredensial sama lalu membandingkan komitmen, *nonce*, *proof hash*, dan saksi. PRI-05–PRI-07 memeriksa perubahan akar, deteksi modifikasi, dan keunikan sampel *nonce*. Klasifikasi “parsial” diberikan ketika data mentah tersembunyi tetapi tersedia pengenal deterministik atau pihak perantara yang masih dipercaya.

Benchmark mencakup operasi siklus hidup kredensial, pembentukan saksi, pembuatan dan verifikasi paket, pembacaan status, dan alur penuh. *Throughput* tabel dihitung sebagai jumlah operasi selesai per satuan waktu dalam *harness* sekuensial. Karena sebagian operasi saling bergantung pada status akumulator, urutan eksperimen dan epoch dapat memengaruhi hasil. Uji skalabilitas menambah ukuran himpunan pada empat titik lalu mengukur ADD, saksi, dan pembuatan paket. Tidak dilakukan ekstrapolasi regresi karena jumlah titik kecil dan mekanisme yang diuji masih PoC.

Uji tata kelola memulai proposal baru, mengirim nol hingga tiga tanda tangan validator, dan mengamati status serta mutasi akumulator. Ketersediaan diuji dengan tidak menggunakan dua validator pertama dan mencapai kuorum melalui tiga validator lain. Audit diuji dengan membandingkan ukuran pohon Rekor sebelum dan setelah peristiwa serta memeriksa bukti inklusi. Prosedur belum menguji *split view*, bukti konsistensi antardua *tree head*, atau kegagalan basis data log.

UAT melintasi antarmuka dashboard dan layanan: pembuatan DID, publikasi skema, koneksi, penerbitan, penyimpanan, presentasi, verifikasi, token, revokasi, audit, deteksi anomali, dan WebSocket. Laporan 23 Juni memuat empat kegagalan penting; perbaikan kemudian diverifikasi pada 24 Juni, termasuk pemblokiran bukti setelah revokasi, kode respons revokasi elemen tidak ada, penambahan Rekor, dan penerbitan token. Artikel menggunakan hasil final, tetapi riwayat kegagalan dipertahankan sebagai bukti bahwa alur awal tidak langsung memenuhi kriteria.

## G. Ketersediaan Artefak

Kode sumber, konfigurasi, skrip evaluasi, dan laporan UAT tersedia pada [https://github.com/Dwiyasa-Nakula/SSI-Implementation-Kit-for-ssi-tamper-prevention-architecture](https://github.com/Dwiyasa-Nakula/SSI-Implementation-Kit-for-ssi-tamper-prevention-architecture). Reproduksi hasil memerlukan penguncian versi container, konfigurasi kunci, status awal akumulator, dan topologi jaringan sebagaimana pada artefak eksperimen.

# III. HASIL DAN DISKUSI

## A. Keamanan Fungsional dan Uji Penerimaan

Sepuluh uji penyalahgunaan terisolasi menghasilkan keputusan yang diharapkan. “Berhasil” berarti input ditolak atau tidak menyebabkan perubahan status yang dilarang.

| Kode   | Skenario                  | Kontrol yang diamati                    | Latensi (ms) |   Hasil   |
| :----- | :------------------------ | :-------------------------------------- | -----------: | :--------: |
| ATK-01 | JWT admin palsu           | Validasi autentikasi Governance Service |        26,59 |  Ditolak  |
| ATK-02 | Pengulangan*nonce*      | Redis*nonce store*, TTL 5 menit       |         3,09 |  Ditolak  |
| ATK-03 | Saksi palsu               | Persamaan Bézout/akumulator            |        14,64 |  Ditolak  |
| ATK-04 | Epoch lama                | Kesetaraan epoch bukti dan status       |        20,00 |  Ditolak  |
| ATK-05 | Revokasi cepat            | Detektor >5 revokasi/60 detik           |        46,65 | Terdeteksi |
| ATK-06 | Perubahan paket bukti     | Pengikatan SHA-256                      |        17,23 |  Ditolak  |
| ATK-07 | ADD tanpa autentikasi     | API key middleware                      |        15,31 |  Ditolak  |
| ATK-08 | Revokasi elemen tidak ada | Pemeriksaan eksistensi                  |        28,43 |  Ditolak  |
| ATK-09 | Perubahan paket predikat  | Pemeriksaan hash paket                  |        15,20 |  Ditolak  |
| ATK-10 | Registrasi duplikat       | Pemeriksaan keunikan                    |        15,84 |  Ditolak  |

Uji penerimaan tanggal 24 Juni 2026 melengkapi uji terisolasi dengan alur antarlayanan. Sebanyak 17 dari 17 skenario kritis berhasil. Secara keseluruhan, 35 dari 41 skenario terdaftar dijalankan dan seluruhnya berhasil; enam skenario berstatus NOT RUN. Uji mencakup penerbitan DID dan skema, penerimaan kredensial, presentasi ACA-Py, token hasil, penolakan *replay*, revokasi 3-dari-5, bukti inklusi Rekor, dan aliran WebSocket. Pelaporan “35/35 dieksekusi” dipilih agar enam skenario yang tidak dijalankan tidak disalahartikan sebagai keberhasilan.

## B. Evaluasi Privasi

| Kode   | Properti                         | Observasi                                                   |      Penilaian      |
| :----- | :------------------------------- | :---------------------------------------------------------- | :------------------: |
| PRI-01 | Pengungkapan selektif            | 2 dari 6 atribut dikirim                                    | Didukung pada ACA-Py |
| PRI-02 | Penyembunyian hash dari verifier | Paket berisi$(a,d,p_x)$, bukan hash mentah                |       Parsial       |
| PRI-03 | Penyembunyian nilai atribut      | Nilai tidak dikirim, tetapi predikat dipercaya dari pembuat |       Simulasi       |
| PRI-04 | Ketakterkaitan sesi              | Komitmen dan*nonce* berubah; saksi deterministik          |       Parsial       |
| PRI-05 | Opasitas akar                    | Akar berubah tanpa menampilkan hash mentah                  |      Struktural      |
| PRI-06 | Deteksi perubahan komitmen       | Satu perubahan paket terdeteksi                             |   Integritas paket   |
| PRI-07 | Kesegaran*nonce*               | 20/20 unik, 256-bit                                         |   Sampel terbatas   |
| PRI-08 | Minimisasi atribut               | Hanya atribut yang diminta dikirim                          |       Didukung       |

Hasil ini lebih terbatas daripada klaim privasi awal. Nilai $p_x$ berasal secara deterministik dari *credential hash* dan saksi $(a,d)$ tidak diacak ulang. Verifier dapat mengorelasikan nilai stabil antarsesi walaupun komitmen berubah. Accumulator Service juga mengetahui *credential hash*. Arsitektur mengurangi paparan kepada verifier, tetapi belum menghasilkan *unlinkability* menyeluruh atau bukti *zero-knowledge*.

## C. Kinerja Lintas Lingkungan

| Kode    | Operasi                        | Laptop (ms/TPS) |  PC (ms/TPS)  | k3s (ms/TPS) |
| :------ | :----------------------------- | :-------------: | :-----------: | :-----------: |
| PERF-01 | Tambah kredensial              |  24,52 / 41,96  | 14,80 / 67,83 | 162,06 / 6,18 |
| PERF-02 | Revokasi                       |  620,99 / 2,64  | 767,37 / 2,24 | 445,55 / 2,44 |
| PERF-03 | Saksi keanggotaan              |  541,90 / 3,54  | 656,03 / 3,07 | 405,49 / 2,67 |
| PERF-04 | Saksi non-keanggotaan          |  542,93 / 3,50  | 657,29 / 3,05 | 417,69 / 2,54 |
| PERF-05 | Pembuatan paket bukti          |  543,70 / 3,48  | 657,06 / 3,02 | 429,10 / 2,46 |
| PERF-06 | Verifikasi paket*end-to-end* |  580,64 / 2,97  | 673,19 / 2,77 | 581,67 / 1,77 |
| PERF-07 | Pembuatan paket predikat       |  20,15 / 50,03  | 11,89 / 84,93 | 164,08 / 6,12 |
| PERF-08 | Pemeriksaan paket predikat     |  19,19 / 52,29  | 12,45 / 81,03 | 163,29 / 6,14 |
| PERF-09 | Pembacaan status               |  18,48 / 54,37  | 11,46 / 91,04 | 167,39 / 5,99 |
| PERF-10 | Verifikasi*full round-trip*  |  586,88 / 2,75  | 684,11 / 2,64 | 741,44 / 1,37 |

Operasi ringan pada PC lebih cepat daripada laptop, tetapi komputasi saksi dan revokasi justru lebih lambat. Spesifikasi CPU saja tidak menjelaskan kinerja kontainer; penjadwalan, alokasi sumber daya, status himpunan, dan konfigurasi layanan menjadi perancu. k3s menambah sekitar 138–155 ms pada operasi ringan, konsisten dengan perjalanan jaringan. Namun, beberapa operasi kriptografis pada k3s lebih cepat daripada PC, sehingga simpulan “k3s selalu lebih lambat” tidak didukung.

## D. Skalabilitas Mikro Akumulator

| Elemen | Laptop ADD/saksi/bukti (ms) | PC ADD/saksi/bukti (ms) | k3s ADD/saksi/bukti (ms) |
| -----: | :-------------------------: | :---------------------: | :----------------------: |
|     15 |   27,09 / 553,68 / 547,94   | 11,69 / 667,27 / 668,63 | 159,80 / 410,88 / 415,66 |
|     55 |   18,21 / 577,27 / 563,89   | 13,20 / 705,72 / 703,77 | 156,62 / 422,37 / 495,47 |
|    105 |   18,67 / 604,46 / 622,75   | 11,35 / 743,02 / 749,60 | 165,07 / 440,56 / 436,46 |
|    205 |   17,23 / 748,03 / 682,94   | 16,97 / 835,32 / 836,12 | 176,89 / 459,18 / 470,18 |

Peningkatan 15 menjadi 205 elemen menaikkan latensi saksi sebesar 35,1% pada laptop, 25,2% pada PC, dan 11,8% pada k3s. Latensi ADD relatif datar, sedangkan pembentukan saksi melibatkan produk prima himpunan. Empat titik dan maksimum 205 elemen belum cukup untuk mengestimasi perilaku jutaan kredensial; hasil hanya menunjukkan kecenderungan lokal.

## E. Distribusi Kewenangan dan Audit

| Kode   | Skenario                     | Observasi                                        |  Hasil  |
| :----- | :--------------------------- | :----------------------------------------------- | :-----: |
| DEC-01 | Dua tanda tangan             | Proposal tetap PENDING                           | Sesuai |
| DEC-02 | Tiga tanda tangan            | Proposal dieksekusi satu kali                    | Sesuai |
| DEC-03 | Dua validator tidak tersedia | Tiga validator lain mencapai kuorum              | Sesuai |
| DEC-04 | Suara ganda                  | HTTP 409                                         | Sesuai |
| DEC-05 | Monotonisitas epoch          | Epoch meningkat tanpa*rollback* pada uji       | Sesuai |
| DEC-06 | Audit Merkle                 | Rekor bertambah 0→1 dan bukti inklusi diperoleh | Sesuai |
| DEC-07 | Koefisien kontrol            | Minimum tiga validator diperlukan                |    3    |
| DEC-08 | Perbandingan konseptual      | Kontrol revokasi tidak pada satu akun            | Parsial |

Ambang tiga berarti kompromi minimum tiga identitas validator diperlukan untuk menyetujui proposal pada konfigurasi ini. Nilai tersebut bukan Nakamoto Coefficient jaringan secara umum karena hanya mengukur satu subsistem dengan lima validator statis. Ia juga tidak membuktikan independensi organisasi. Jika kelima kunci dikelola satu operator, distribusi logis tidak identik dengan desentralisasi institusional.

## F. Pemetaan Kesesuaian

| Acuan           |        Butir |        Penuh |      Parsial |         N/A | Skor eksploratif |
| :-------------- | -----------: | -----------: | -----------: | ----------: | ---------------: |
| W3C DID/VC      |            9 |            7 |            2 |           0 |            88,9% |
| EUDI ARF        |            8 |            3 |            3 |           2 |            75,0% |
| PCTF            |           10 |            4 |            6 |           0 |            70,0% |
| **Total** | **27** | **14** | **11** | **2** |  **78,0%** |

Skor memberi bobot 1 untuk “penuh”, 0,5 untuk “parsial”, dan mengecualikan N/A: $(14+0{,}5\times11)/(27-2)=78\%$. Bobot ini bukan rumus resmi W3C, EUDI, atau DIACC. Kesenjangan utama meliputi HSM/*secure enclave*, pemulihan wallet, sertifikasi perangkat, tata kelola lintas organisasi, bukti privasi formal, dan interoperabilitas VC 2.0 menyeluruh. Tabel hanya merupakan analisis kesenjangan, bukan sertifikasi.

## G. Pembahasan

Persetujuan multi-pihak menjawab pertanyaan pertama dalam batas PoC: satu atau dua validator tidak dapat mengeksekusi revokasi melalui API normal, sedangkan tiga validator unik dapat melakukannya. Kontrol ini mengurangi risiko satu administrator, tetapi bergantung pada keamanan kunci, independensi operator, dan layanan Redis. Istilah multi-tanda-tangan lebih tepat daripada *threshold signature* karena tanda tangan tidak dibentuk dari *secret sharing* dan tidak diagregasi.

Untuk pertanyaan kedua, persamaan akumulator, epoch, *nonce*, dan hash mendeteksi manipulasi yang diuji. Properti yang diperoleh adalah integritas paket dan non-keanggotaan terhadap himpunan revokasi. PoC belum membuktikan relasi antara komitmen dan $p_x$ secara *zero-knowledge*, serta belum menyembunyikan nilai stabil dari verifier. Privasi lebih baik daripada pengiriman *credential hash* mentah, tetapi tidak setara dengan anonymous credential yang dapat dirandomisasi ulang.

Pertanyaan ketiga menunjukkan pembentukan saksi sebagai biaya dominan. Verifikasi *round-trip* berada di bawah satu detik secara rata-rata, tetapi *throughput* sekuensial hanya 1,37–2,75 operasi per detik. Angka ini belum membuktikan kapasitas layanan publik karena tidak mengukur pengguna konkuren, antrean, *tail latency*, atau kegagalan layanan. Kinerja PC yang tidak selalu unggul menegaskan perlunya isolasi *benchmark* CPU, API lokal, dan jaringan.

Penggunaan himpunan tercabut menguntungkan ketika jumlah revokasi jauh lebih kecil daripada jumlah kredensial aktif, tetapi pertumbuhannya tetap memperbesar biaya saksi. Partisi berdasarkan issuer atau periode dapat membatasi ukuran, namun memperkenalkan banyak akar dan kebijakan sinkronisasi. *Witness caching* dapat menurunkan latensi, tetapi harus diinvalisasi setiap epoch. Alternatif bilinear atau skema status lain perlu dibandingkan berdasarkan asumsi keamanan, biaya pembaruan, *trusted setup*, dan interoperabilitas—bukan hanya kompleksitas asimtotik.

Rekor menghasilkan bukti inklusi pada uji, tetapi satu bukti inklusi tidak membuktikan log selalu *append-only*. Klien produksi harus menyimpan *signed tree head*, meminta bukti konsistensi, dan membandingkan pandangan melalui monitor independen [14]. Detektor revokasi cepat juga hanya menghasilkan peringatan; ia tidak mencegah kolusi validator atau pencurian kunci.

### 1. Perbandingan dengan Literatur dan Standar

Kinerja penelitian tidak dapat dibandingkan secara langsung dengan Siqueira *dkk.* [6] karena unit kerja, jumlah pengguna, dan topologi berbeda. Penelitian ini melaporkan operasi sekuensial yang mencakup layanan tambahan; Siqueira *dkk.* mengevaluasi beban SSI. Latensi *round-trip* di bawah satu detik menunjukkan bahwa integrasi dapat digunakan secara interaktif pada konfigurasi uji, tetapi TPS yang rendah memperlihatkan bahwa hasil tersebut bukan bukti skalabilitas. Pelaporan keduanya penting agar latensi satu pengguna tidak disalahartikan sebagai kapasitas sistem.

Berbeda dari skema Zhao *dkk.* [9], PoC tidak memiliki sirkuit atau protokol ZKP dengan properti *soundness* dan *zero-knowledge* yang dianalisis. Label ZKP pada nama endpoint dan skrip tidak mengubah karakter primitive yang dijalankan. Temuan ini memiliki implikasi metodologis: evaluasi perangkat lunak harus memeriksa kode dan transkrip, tidak hanya terminologi arsitektur. Pengujian bahwa paket palsu ditolak membuktikan validasi input tertentu, tetapi tidak menggantikan reduksi keamanan.

Pada W3C VC Data Model 2.0 [5], status kredensial merupakan bagian dari ekosistem yang dapat menggunakan beragam mekanisme. Akumulator PoC dapat diposisikan sebagai eksperimen mekanisme status, namun belum menyediakan representasi interoperabel lengkap untuk konsumen VC 2.0. Demikian pula, DID pada Indy memenuhi fungsi registri untuk demonstrator, tetapi pilihan DID method membawa aturan tata kelola dan resolusi tersendiri. Interoperabilitas memerlukan pengujian lintas wallet dan verifier lain, bukan sekadar keberhasilan tiga agen dari tumpukan yang sama.

EUDI ARF dan PCTF membahas lebih dari pertukaran kredensial: pengikatan perangkat, autentikasi pengguna, pengelolaan wallet, pemulihan, privasi, dan tata kelola kepercayaan [18], [19]. Karena PoC hanya mencakup sebagian mekanisme, skor agregat tidak boleh digunakan untuk menyatakan kepatuhan. Nilai tabel lebih berguna sebagai daftar prioritas: HSM dan pemulihan kunci untuk keamanan operasional; bukti formal untuk privasi; serta pengujian interoperabilitas untuk kesesuaian ekosistem.

### 2. Implikasi bagi Penerapan

Untuk skenario e-government, validator sebaiknya merepresentasikan lembaga yang memiliki domain kewenangan berbeda. Pemisahan ini mengurangi kegagalan bersama dibanding lima proses yang dioperasikan pada satu akun. Proposal revokasi juga harus membawa alasan, dasar kebijakan, masa berlaku, dan mekanisme banding; tanda tangan kriptografis hanya membuktikan persetujuan kunci, bukan legitimasi keputusan.

Data pribadi tidak boleh dimasukkan ke ledger atau transparency log. Hanya komitmen yang telah dianalisis risiko korelasinya yang dapat dicatat. Bahkan hash dari data berentropi rendah dapat ditebak melalui enumerasi. Kebijakan retensi, penghapusan, dan akses audit tetap diperlukan walaupun ledger bersifat terdistribusi. Prinsip minimisasi data harus diterapkan pada payload, log aplikasi, metrik, dan cadangan.

Ketersediaan juga perlu dipisahkan dari integritas. Ambang 3-dari-5 mempertahankan keputusan ketika dua validator tidak tersedia, tetapi alur masih dapat gagal jika Redis, Accumulator Service, gateway, atau VDR tunggal tidak tersedia. Produksi memerlukan replikasi, *health checking*, *backpressure*, pemulihan status yang konsisten, dan prosedur ketika log transparansi tidak dapat dihubungi. Keputusan apakah verifikasi harus *fail-open* atau *fail-closed* harus ditentukan per tingkat risiko layanan.

### 3. Ancaman terhadap Validitas

**Validitas internal.** Status layanan dan himpunan dapat berbeda antar sesi. Tidak semua statistik mentah lintas lingkungan tersedia dalam artefak ringkas. Rata-rata dapat menyembunyikan *tail latency*. Jalur tanda tangan sintetis dapat membuat hasil token tampak lebih kuat daripada jalur validator nyata jika konfigurasi tidak dikunci.

**Validitas konstruk.** Komitmen yang berubah tidak sama dengan *unlinkability*. Keberhasilan predikat pada pembuat tidak sama dengan *range proof*. Minimum tiga validator adalah ukuran ambang kontrol, bukan bukti desentralisasi sosial. Skor 78% adalah indeks penelitian, bukan sertifikasi.

**Validitas eksternal.** Dataset sintetis, maksimum 205 elemen, lima validator, dan dua mesin fisik tidak merepresentasikan identitas digital nasional. Hasil tidak mencakup jutaan kredensial, banyak issuer, jaringan publik, serangan berkelanjutan, atau operasi lintas wilayah.

**Validitas kesimpulan.** Tidak dilakukan uji hipotesis untuk membandingkan lingkungan. Karena konfigurasi tidak dikontrol sebagai eksperimen faktorial, perbedaan rata-rata tidak ditafsirkan sebagai efek kausal perangkat atau jaringan.

## H. Keterbatasan dan Arah Lanjutan

Tahap berikutnya perlu mengganti paket komitmen PoC dengan protokol yang memiliki definisi keamanan dan implementasi teruji, misalnya *range proof* atau anonymous credential yang mendukung pengungkapan selektif dan perandoman ulang. Relasi antara kredensial tertandatangani, representasi prima, status, dan presentasi harus dibuktikan dalam satu transkrip sehingga layanan tidak perlu dipercaya untuk membentuk bukti.

Tata kelola produksi harus menempatkan kunci validator pada HSM, memisahkan operator secara institusional, menghapus *fallback* HMAC sintetis, dan menggunakan protokol multi-tanda-tangan atau *threshold signature* yang diaudit. Kebijakan perlu mencakup rotasi kunci, penggantian validator, pemulihan bencana, konflik proposal, dan bukti kepemilikan setiap validator.

Evaluasi lanjutan harus menyimpan data mentah dan konfigurasi, menggunakan orkestrasi identik, melaporkan median/P95/P99 serta interval kepercayaan, dan menjalankan beban konkuren. Ukuran akumulator perlu ditingkatkan beberapa orde magnitudo. Eksperimen juga harus memisahkan waktu primitive, serialisasi, API lokal, DIDComm, dan jaringan. Kepatuhan harus dinilai per klausul oleh pihak independen, termasuk UU PDP, VC Data Model 2.0, EUDI ARF, dan PCTF.

# IV. KESIMPULAN

Alur SSI berbasis Indy/Aries dapat diintegrasikan dengan akumulator revokasi, persetujuan 3-dari-5, pemeriksaan *nonce*, dan log Rekor/Trillian pada tingkat PoC. Sepuluh uji penyalahgunaan ditangani sesuai kriteria dan 35 skenario UAT yang dijalankan berhasil. Verifikasi *round-trip* rata-rata memerlukan 586,88–741,44 ms, sementara pembentukan saksi menjadi komponen dominan dan *throughput* sekuensial tetap rendah.

Kontribusi utama bukan primitive kriptografi baru, melainkan bukti integrasi, evaluasi lintas lapisan, dan identifikasi batas implementasi. Multi-tanda-tangan independen belum merupakan *threshold signature*; komitmen hash dan saksi Bézout belum merupakan ZKP formal; perubahan komitmen belum menjamin *unlinkability*; dan pemetaan 78% belum merupakan sertifikasi. Arsitektur layak sebagai landasan eksperimen dan demonstrator tata kelola revokasi, tetapi belum layak disebut solusi identitas digital nasional siap produksi.

# UCAPAN TERIMA KASIH

Penulis menyampaikan terima kasih kepada Departemen Teknologi Informasi, Institut Teknologi Sepuluh Nopember, serta seluruh pihak yang mendukung penyediaan lingkungan pengembangan, infrastruktur pengujian, dan proses evaluasi penelitian ini.

# DAFTAR PUSTAKA

[1] A. Giannopoulou and F. Wang, “Self-sovereign identity,” *Internet Policy Review*, vol. 10, no. 2, 2021, doi: 10.14763/2021.2.1550.

[2] F. Schardong and R. Custódio, “Self-Sovereign Identity: A systematic review, mapping and taxonomy,” *Sensors*, vol. 22, no. 15, Art. no. 5641, 2022, doi: 10.3390/s22155641.

[3] Republik Indonesia, “Undang-Undang Republik Indonesia Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi,” 2022. [Online]. Available: https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022

[4] World Wide Web Consortium, “Decentralized Identifiers (DIDs) v1.0: Core architecture, data model, and representations,” W3C Recommendation, Jul. 19, 2022. [Online]. Available: https://www.w3.org/TR/did-core/

[5] World Wide Web Consortium, “Verifiable Credentials Data Model v2.0,” W3C Recommendation, May 15, 2025. [Online]. Available: https://www.w3.org/TR/vc-data-model-2.0/

[6] A. Siqueira, A. F. da Conceição, and V. Rocha, “Empirical evaluation of self-sovereign identity technology,” in *Proc. 2023 IEEE Int. Conf. Blockchain and Cryptocurrency (ICBC)*, 2023, pp. 1–4, doi: 10.1109/ICBC56567.2023.10174979.

[7] Y. Ding and H. Sato, “Self-Sovereign Identity as a Service: Architecture in practice,” in *Proc. 2022 IEEE 46th Annu. Computers, Software, and Applications Conf. (COMPSAC)*, 2022, pp. 1536–1543, doi: 10.1109/COMPSAC54236.2022.00244.

[8] Q. Lyu, S. Cheng, H. Li, J. Liu, Y. Shen, and Z. Wang, “NSSIA: A new self-sovereign identity scheme with accountability,” *Security and Communication Networks*, vol. 2022, pp. 1–17, 2022, doi: 10.1155/2022/1607996.

[9] X. Zhao, F. Xia, H. Xia, Y. Mao, and S. Chen, “A zero-knowledge-proof-based anonymous and revocable scheme for cross-domain authentication,” *Electronics*, vol. 13, no. 14, Art. no. 2730, 2024, doi: 10.3390/electronics13142730.

[10] A. Satybaldy, M. Nowostawski, and J. Ellingsen, “Self-Sovereign Identity systems: Evaluation framework,” in *Privacy and Identity Management. Data for Better Living: AI and Privacy*, vol. 576, Cham, Switzerland: Springer, 2020, pp. 447–461, doi: 10.1007/978-3-030-42504-3_28.

[11] J. Camenisch and A. Lysyanskaya, “Dynamic accumulators and application to efficient revocation of anonymous credentials,” in *Advances in Cryptology—CRYPTO 2002*, LNCS 2442, Berlin, Germany: Springer, 2002, pp. 61–76, doi: 10.1007/3-540-45708-9_5.

[12] J. Li, N. Li, and R. Xue, “Universal accumulators with efficient nonmembership proofs,” in *Applied Cryptography and Network Security*, LNCS 4521, Berlin, Germany: Springer, 2007, pp. 253–269, doi: 10.1007/978-3-540-72738-5_17.

[13] S. Goldwasser, S. Micali, and C. Rackoff, “The knowledge complexity of interactive proof systems,” *SIAM Journal on Computing*, vol. 18, no. 1, pp. 186–208, 1989, doi: 10.1137/0218012.

[14] B. Laurie, A. Langley, and E. Kasper, “Certificate Transparency,” RFC 6962, Jun. 2013, doi: 10.17487/RFC6962.

[15] R. Jain, *The Art of Computer Systems Performance Analysis: Techniques for Experimental Design, Measurement, Simulation, and Modeling*. New York, NY, USA: Wiley, 1991.

[16] Y. Sheffer, D. Hardt, and M. Jones, “JSON Web Token Best Current Practices,” RFC 8725, Feb. 2020, doi: 10.17487/RFC8725.

[17] OWASP Foundation, “OWASP API Security Top 10—2023,” 2023. [Online]. Available: https://owasp.org/API-Security/editions/2023/en/0x11-t10/

[18] European Commission, “European Digital Identity Wallet Architecture and Reference Framework,” ver. 1.5.1. [Online]. Available: https://eudi.dev/1.5.1/architecture-and-reference-framework-main/

[19] Digital ID and Authentication Council of Canada, “Pan-Canadian Trust Framework: Digital Wallet Component Overview,” Final Recommendation ver. 1.0, Apr. 2023. [Online]. Available: https://diacc.ca/wp-content/uploads/2023/04/PCTF-Digital-Wallet_Component-Overview-Final-Recommendation-V1.0.pdf
