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

[Tambahkan 1–2 kalimat konteks UNY dari sumber resmi, misalnya ragam dokumen regulasi akademik dan layanan kemahasiswaan yang dikelola Rektorat, BAAK, Kemahasiswaan, dan fakultas. Saya tidak menemukan sumber khusus tentang UNY, jadi jangan diisi tanpa rujukan.]

Berdasarkan hal tersebut, penelitian ini mengembangkan UNY Smart Assistant (USA-RAG), chatbot berbasis web yang menjawab pertanyaan mahasiswa hanya dari dokumen resmi Universitas Negeri Yogyakarta. Sistem ini memilah dokumen menurut kategori regulasi (peraturan akademik, beasiswa dan UKT, panduan tugas akhir, serta informasi kemahasiswaan), menyaring hasil pencarian dengan batas jarak vektor agar pertanyaan di luar dokumen tidak dijawab sembarangan, dan menampilkan rujukan sumber beserta kutipan aslinya agar mahasiswa dapat memverifikasi jawaban. Panel admin memungkinkan dokumen diunggah dan diindeks ulang, sehingga jawaban chatbot selalu mengikuti regulasi terbaru.
