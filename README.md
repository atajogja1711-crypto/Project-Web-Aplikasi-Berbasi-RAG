# Project-Web-Aplikasi-Berbasi-RAG
1.1 Latar Belakang

Layanan akademik perguruan tinggi menghadapi kebutuhan informasi yang tinggi dan berulang, sementara isinya tersebar di dokumen resmi, portal web, surat edaran, regulasi, dan prosedur operasional [7]. Syarat kelulusan, jadwal registrasi, dan informasi beasiswa pun harus dicari mahasiswa di antara dokumen yang panjang. Di UPN "Veteran" Jawa Timur, misalnya, mahasiswa mengalami kesulitan mengakses informasi aturan akademik, dan kepastian jawaban sulit diperoleh hanya dari dokumen yang bersifat statis [9]. Kendala serupa dilaporkan pada layanan akademik lain: keterlambatan penyampaian informasi, akses layanan yang terbatas, dan beban administratif yang tinggi akibat pertanyaan yang masuk [8]. Akibatnya, pihak administrasi harus menjawab pertanyaan yang sama berulang kali, sementara mahasiswa menunggu jawaban atas hal yang sebenarnya sudah tertulis di regulasi. 
journal.widyatama.ac.id
 +3

Chatbot telah banyak dimanfaatkan di pendidikan tinggi untuk membantu mengatasi hal ini. Chatbot berperan sebagai penyedia konten edukatif yang menjawab pertanyaan mahasiswa [5], dan tinjauan sistematis yang menyaring 2.678 publikasi menemukan 74 studi yang relevan tentang penerapannya di bidang pendidikan [4]. Perannya mencakup orientasi mahasiswa baru, bimbingan akademik, dan bantuan teknis penggunaan platform pembelajaran [10]. Pada administrasi pendidikan, chatbot digunakan antara lain untuk menjawab pertanyaan yang sering diajukan, tetapi tinjauan atas 54 studi mencatat masih terbatasnya riset serta perlunya kerangka pengembangan yang komprehensif [6]. 
Next Article in Journal
 +3

Namun, chatbot berbasis model bahasa umum tidak memiliki pengetahuan tentang dokumen internal kampus dan berpotensi menghasilkan jawaban yang tidak benar (halusinasi). Model bahasa besar cenderung kekurangan pengetahuan pada domain khusus dan sering mengarang fakta [3]. Model generatif berbasis pembelajaran mendalam rentan menghasilkan teks yang tidak dimaksudkan, sehingga menurunkan kinerja sistem dan tidak memenuhi harapan pengguna pada banyak skenario nyata [2]. Model semacam ini juga tidak mudah memperbarui memorinya dan tidak dapat langsung menunjukkan dasar prediksinya [1]. Dalam konteks layanan akademik, chatbot generatif murni berisiko memberi jawaban yang tampak meyakinkan padahal tidak bersumber pada dokumen resmi, dan kesalahan informasi dapat menimbulkan risiko administratif, hukum, dan reputasi [7]. Informasi batas SKS atau syarat yudisium yang keliru, misalnya, dapat merugikan mahasiswa secara langsung. 
arxiv.org
 +3

Retrieval-Augmented Generation (RAG) menawarkan pendekatan yang lebih sesuai. Lewis dkk. menggabungkan memori parametrik model bahasa dengan memori non-parametrik berbasis pencarian, sehingga pengetahuan dapat direvisi dan diperluas, dan informasi yang diakses dapat diperiksa [1]. Model RAG terbukti menghasilkan bahasa yang lebih spesifik, beragam, dan faktual daripada baseline parametrik murni [1]. Tinjauan Gao dkk. merangkum bahwa RAG meningkatkan akurasi jawaban dan mengurangi halusinasi, terutama pada tugas yang padat pengetahuan; dengan mencantumkan sumber, pengguna dapat memverifikasi jawaban dan kepercayaan terhadap keluaran model meningkat; RAG juga memudahkan pembaruan pengetahuan dan penyisipan pengetahuan domain khusus [3]. 
arxiv.org
 +2

Di Indonesia, RAG mulai diterapkan pada layanan akademik berbahasa Indonesia. Nurlaili membangun chatbot RAG dengan model Gemma 3 berukuran 4B parameter melalui Ollama dan basis pengetahuan dari dokumen peraturan akademik UPNVJT, dan penelitian itu menyoroti tantangan dokumen PDF yang kompleks dan dinamis [9]. Penelitian lain menyusun kerangka chatbot RAG untuk meningkatkan akurasi, keterlacakan, dan keamanan layanan informasi di institusi pendidikan tinggi [7], serta membangun basis pengetahuan dari pedoman akademik, SOP layanan, kalender akademik, informasi beasiswa, dan dokumen administrasi [8]. 
repository.upnjatim.ac.id
 +3

Berdasarkan hal tersebut, penelitian ini mengembangkan UNY Smart Assistant (USA-RAG), chatbot berbasis web yang menjawab pertanyaan mahasiswa hanya dari dokumen resmi Universitas Negeri Yogyakarta. Sistem ini memilah dokumen menurut kategori regulasi (peraturan akademik, beasiswa dan UKT, panduan tugas akhir, serta informasi kemahasiswaan), menyaring hasil pencarian dengan batas jarak vektor agar pertanyaan di luar dokumen tidak dijawab sembarangan, dan menampilkan rujukan sumber beserta kutipan aslinya agar mahasiswa dapat memverifikasi jawaban. Panel admin memungkinkan dokumen diunggah dan diindeks ulang, sehingga jawaban chatbot selalu mengikuti regulasi terbaru.

1.2 Rumusan Masalah

Berdasarkan latar belakang yang telah diuraikan, rumusan masalah dalam perancangan dan pembangunan sistem ini adalah sebagai berikut:

Bagaimana merancang dan membangun chatbot berbasis Retrieval-Augmented Generation (RAG) yang mampu menjawab pertanyaan mahasiswa secara akurat berdasarkan dokumen resmi kampus serta menyertakan rujukan sumbernya?
Bagaimana menyajikan sistem chatbot tersebut ke dalam aplikasi web yang responsif dan mudah digunakan oleh mahasiswa, sekaligus menyediakan halaman administrasi yang praktis bagi pengelola untuk mengunggah dokumen dan memperbarui indeks pengetahuan?
1.3 Tujuan

Tujuan dari pelaksanaan proyek akhir ini adalah:

Membangun aplikasi web chatbot berbasis Retrieval-Augmented Generation (RAG) untuk layanan informasi akademik dan kemahasiswaan yang memberikan jawaban terarah sesuai isi dokumen resmi kampus lengkap dengan sitasi sumber dokumen.
Menyediakan antarmuka web yang ramah pengguna (user-friendly) bagi mahasiswa (dilengkapi pilihan kategori, pertanyaan cepat, dan tautan layanan kampus) serta portal admin untuk mengelola dokumen dan melakukan proses re-indexing basis pengetahuan secara mandiri.
1.4 Batasan Masalah

Agar pembahasan dan implementasi sistem tetap terfokus, proyek ini memiliki beberapa batasan sebagai berikut:

Sumber Pengetahuan Terbatas: Sistem hanya menjawab pertanyaan berdasarkan korpus dokumen yang telah diunggah dan diindeks melalui halaman admin. Apabila informasi tidak ditemukan dalam dokumen, sistem tidak akan mengarang jawaban di luar konteks tersebut.
Format Dokumen yang Didukung: Sistem hanya menerima dokumen berformat PDF berbasis teks, DOCX, dan TXT (dengan batas ukuran unggahan default maksimal 25 MB per berkas). Berkas PDF hasil pindai (scan) atau gambar tanpa lapisan teks (Optical Character Recognition/OCR) tidak didukung.
Batasan Masukan dan Trafik: Panjang pertanyaan pengguna pada antarmuka chat dibatasi maksimal 1.000 karakter, serta diterapkan pembatasan permintaan (rate limiting) sebanyak 20 permintaan per 60 detik per alamat IP untuk menjaga stabilitas server.
Cakupan Domain: Konten dan fitur cepat (quick actions dan quick links) difokuskan pada layanan informasi akademik dan kemahasiswaan di lingkungan Universitas Negeri Yogyakarta (UNY).
BAB II. Landasan Teori
2.1 Retrieval-Augmented Generation (RAG)

Retrieval-Augmented Generation (RAG) merupakan arsitektur kecerdasan buatan yang menggabungkan kemampuan sistem pencarian informasi (information retrieval) dengan model pembangkitan teks (text generation). Pada model bahasa murni tanpa basis pengetahuan eksternal, jawaban hanya bergantung pada data latih bawaan model yang berisiko mengalami keterbatasan informasi terkini maupun halusinasi (hallucination), yaitu kondisi ketika model menghasilkan jawaban yang terdengar meyakinkan namun tidak akurat secara faktual.

Dalam arsitektur RAG, alur kerja dibagi menjadi dua tahap utama:

Tahap Pengindeksan (Indexing): Dokumen sumber diekstraksi, dipecah menjadi potongan-potongan kecil, diubah menjadi representasi vektor (embedding), lalu disimpan ke dalam basis data atau indeks vektor.
Tahap Pencarian dan Pembangkitan (Retrieval & Generation): Ketika pengguna mengajukan pertanyaan, sistem terlebih dahulu mencari potongan dokumen yang paling relevan dengan pertanyaan tersebut. Potongan dokumen terpilih kemudian disisipkan ke dalam prompt sebagai konteks agar model bahasa menyusun jawaban yang sepenuhnya berpijak pada isi dokumen resmi.

Pendekatan ini secara signifikan menekan risiko halusinasi, memudahkan pembaruan informasi kampus tanpa perlu melatih ulang model (retraining), serta memungkinkan sistem menampilkan referensi dokumen sumber sebagai bukti keabsahan jawaban.

2.2 Chunking (Pemecahan Dokumen)

Dokumen akademik seperti peraturan rektor, buku panduan akademik, atau prosedur standar operasional umumnya memiliki ukuran yang panjang dan memuat banyak topik sekaligus. Dokumen utuh tersebut tidak dapat langsung dimasukkan seluruhnya ke dalam prompt model bahasa karena adanya keterbatasan panjang konteks (context window) serta potensi menurunnya ketepatan pencarian akibat tercampurnya berbagai topik dalam satu teks besar.

Oleh karena itu, dilakukan proses chunking, yaitu memecah teks dokumen menjadi segmen-segmen kecil (chunk) dengan ukuran tertentu—misalnya sekitar 300 kata per chunk—disertai irisan antar-potongan (overlap) sekitar 50 kata. Pemilihan ukuran chunk merupakan titik keseimbangan: potongan yang terlalu besar membuat fokus topik melebar, sedangkan potongan yang terlalu kecil berisiko kehilangan konteks kalimat. Kehadiran overlap berfungsi menjaga keterkaitan informasi di perbatasan dua potongan agar kalimat atau ketentuan yang terpotong di akhir satu chunk tetap terbaca utuh pada awal chunk berikutnya.

2.3 Embedding dan Pencarian Semantik

Embedding adalah proses merepresentasikan teks (kata, kalimat, atau paragraf) ke dalam bentuk vektor numerik berdimensi tetap di dalam ruang vektor. Model embedding dilatih untuk menangkap makna semantik bahasa sehingga dua teks dengan maksud yang serupa akan dipetakan ke posisi vektor yang saling berdekatan, meskipun menggunakan pilihan kata yang berbeda.

Mekanisme ini menjadi dasar dari pencarian semantik (semantic search), yang lebih unggul dibandingkan pencarian berbasis kecocokan kata kunci atau frekuensi kata seperti TF-IDF. Sebagai contoh, apabila mahasiswa menanyakan prosedur "daftar ulang", sedangkan di dalam dokumen resmi tertulis istilah "registrasi mahasiswa", metode pencocokan kata biasa bisa gagal menemukannya. Dengan embedding, sistem mampu mengenali kedekatan makna antara kedua frasa tersebut sehingga potongan dokumen yang relevan tetap berhasil ditemukan.

2.4 FAISS dan IndexFlatL2

FAISS (Facebook AI Similarity Search) adalah pustaka (library) open-source yang dirancang untuk melakukan pencarian kemiripan dan pengelompokan vektor berdimensi tinggi secara cepat dan efisien. Dalam sistem RAG, FAISS berperan menyimpan seluruh vektor chunk dokumen dan mencari k vektor terdekat (top-k) dari vektor pertanyaan pengguna.

Salah satu tipe indeks pada FAISS adalah IndexFlatL2. Indeks ini bekerja dengan cara membandingkan vektor pertanyaan terhadap seluruh vektor chunk yang tersimpan secara langsung (exact search) menggunakan metrik jarak Euclidean (L2). Semakin kecil nilai jarak L2 antara vektor pertanyaan dan vektor suatu chunk, semakin dekat pula kemiripan makna di antara keduanya. Meskipun melakukan perbandingan menyeluruh tanpa aproksimasi, penggunaan IndexFlatL2 memberikan hasil pencarian yang akurat dan konsisten serta memiliki performa komputasi yang sangat memadai untuk skala korpus dokumen kampus yang menghasilkan ratusan hingga ribuan chunk.

2.5 Large Language Model (LLM)

Large Language Model (LLM) adalah model pembelajaran mendalam (deep learning) berbasis arsitektur Transformer yang dilatih pada korpus teks berukuran sangat besar untuk memahami instruksi bahasa alami dan menghasilkan respons yang koheren. Pada sistem USA-RAG, LLM berperan sebagai komponen pembangkit jawaban (generator) yang menerima prompt terstruktur berisi instruksi peran sistem, potongan chunk hasil pencarian FAISS, riwayat percakapan sebelumnya, serta pertanyaan terbaru dari pengguna.

Kualitas dan karakteristik keluaran LLM dikendalikan melalui beberapa parameter inferensi utama, antara lain:

temperature: Mengatur tingkat keacakan atau kreativitas model. Nilai temperature yang rendah (mendekati 0) dipilih untuk tugas tanya-jawab faktual agar model memberikan jawaban yang konsisten, fokus, dan patuh pada konteks dokumen.
top_p (nucleus sampling): Membatasi pemilihan token berikutnya hanya pada himpunan kata dengan probabilitas kumulatif tertentu untuk menjaga kelancaran sekaligus relevansi kalimat.
max_tokens: Menentukan batas maksimal jumlah token yang boleh dihasilkan dalam satu respons guna mengontrol panjang jawaban dan waktu tunggu pengguna.
2.6 Flask

Flask adalah micro-framework pengembangan web berbasis bahasa pemrograman Python yang ringan, modular, dan fleksibel. Disebut micro-framework karena Flask menyediakan fondasi inti—seperti routing URL, penanganan permintaan (request) dan tanggapan (response) HTTP, serta mesin templat Jinja2—tanpa memaksakan struktur pustaka tambahan tertentu.

Karakteristik tersebut menjadikan Flask sangat sesuai untuk membangun backend aplikasi AI berbasis Python karena dapat terintegrasi langsung dengan pustaka pemrosesan dokumen, FAISS, dan klien LLM dalam satu ekosistem kode. Pada proyek ini, Flask digunakan untuk menyajikan halaman antarmuka web (/ dan /admin) sekaligus menyediakan layanan RESTful API berbasis JSON untuk interaksi percakapan (/api/chat), manajemen dokumen (/api/documents), autentikasi admin berbasis token, serta pemrosesan indeks di latar belakang (background thread) melalui /api/reindex.
