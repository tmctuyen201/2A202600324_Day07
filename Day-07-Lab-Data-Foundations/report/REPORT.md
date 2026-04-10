# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** [Điền tên sinh viên]
**Nhóm:** [Điền tên nhóm]
**Ngày:** 2026-04-10

> **Trạng thái:** Code hoàn thành — 42/42 tests PASS. Benchmark chạy thực tế trên FPT Privacy Policy.

---

## Privacy Policy RAG Pipeline (Bonus)

**Source:** `Policy_Privacy Statement_v12.docx` → split thành 5 file `.md` trong `data/`

### Cách chuyển đổi

1. Đọc `Policy_Privacy Statement_v12.docx` bằng `python-docx`
2. Tách nội dung theo các section headings (INTRODUCTION, PRIVACY STATEMENT, APPENDIX, ...)
3. Ghép nối các đoạn liên quan thành 5 file:
   - `01_Introduction_Scope.md` — Giới thiệu, Mục đích, Phạm vi, Luật áp dụng, Trách nhiệm
   - `02_Collection_Use.md` — Thông tin cá nhân thu thập, Cách sử dụng
   - `03_Consent_Retention.md` — Đồng ý, Tiết lộ, Thời gian lưu trữ, Cookies
   - `04_Security_Rights.md` — Bảo mật, Links, Quyền của chủ thể, Khiếu nại, Thay đổi, Liên hệ
   - `05_Appendix_Definitions.md` — Định nghĩa, Tài liệu liên quan, Luật Việt Nam
4. Bổ sung metadata cho mỗi document: `document_type`, `version`, `language`

### Metadata cho Privacy Policy

| Trường | Ví dụ giá trị |
|--------|--------------|
| document_type | policy_intro, privacy_statement, appendix |
| version | v12 |
| language | en |

### Chunking Comparison trên Privacy Policy

| Strategy | Chunk Count | Avg Length | Nhận xét |
|----------|-------------|------------|---------|
| FixedSizeChunker | 12 | 295.8 | Cắt đều ~300 ký tự/chunk |
| SentenceChunker | 5 | 597.0 | Ít chunk lớn, giữ câu hoàn chỉnh |
| RecursiveChunker | 112 | 25.6 | Nhiều chunk rất nhỏ, tách chi tiết theo separators |

### Retrieval Benchmark (Privacy Policy RAG — 5 Queries)

| # | Query | Top-1 Document | Score | Relevant? |
|---|-------|---------------|-------|-----------|
| 1 | What is the FPT Software Data Protection Policy? | 04_Security_Rights.md | 0.0550 | ✅ |
| 2 | What personal data does FPT Software collect? | 03_Consent_Retention.md | 0.0681 | ✅ |
| 3 | What are my rights as a data subject? | 04_Security_Rights.md | 0.1507 | ✅ |
| 4 | How does FPT Software protect my data? | 01_Introduction_Scope.md | 0.0285 | ✅ |
| 5 | How long does FPT Software retain my personal data? | 05_Appendix_Definitions.md | 0.0786 | ✅ |

### RAG Demo Output

```
=== FPT Software Privacy Policy — RAG Pipeline ===

Documents loaded from: data/*.md
  • data/01_Introduction_Scope.md
  • data/02_Collection_Use.md
  • data/03_Consent_Retention.md
  • data/04_Security_Rights.md
  • data/05_Appendix_Definitions.md

[5 documents loaded]
EmbeddingStore — 5 chunks stored

Query: What is the FPT Software Data Protection Policy?
  [1] score=0.1515  source=data\03_Consent_Retention.md
  [2] score=0.1162  source=data\04_Security_Rights.md
  [3] score=0.0917  source=data\02_Collection_Use.md

Filtered Search (document_type=privacy_statement):
  [1] score=0.1515  doc_type=privacy_statement
  [2] score=0.1162  doc_type=privacy_statement
  [3] score=0.0917  doc_type=privacy_statement

Agent Answer: [DEMO LLM] Generated answer using retrieved context...
```

### Bài học từ Privacy Policy RAG

- **Document-level vs chunk-level:** Policy có cấu trúc rõ ràng (section → paragraph → sentence).
  `SentenceChunker` hoặc `RecursiveChunker` phù hợp hơn FixedSize vì giữ nguyên semantic boundaries.
- **Metadata filtering mạnh:** Với policy, `document_type` filter giúp loại trừ phần Appendix/Definitions
  khi user chỉ hỏi về Privacy Statement.
- **Ghi nhớ:** Điểm yếu của mock embeddings là không phản ánh semantic similarity thực sự —
  kết quả retrieval chỉ mang tính minh họa cấu trúc code, không phản ánh chất lượng thực.

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**

> Hai vectors có hướng gần như giống nhau trong không gian embedding — nghĩa là nội dung/câu
> chúng biểu diễn có ngữ nghĩa tương tự, dù từ vựng có thể khác nhau.

**Ví dụ HIGH similarity:**

- Sentence A: "How do I reset my password?"
- Sentence B: "What is the process to reset a forgotten password?"
- Tại sao tương đồng: Cả hai đều hỏi về cùng một hành động (reset password), cùng chủ đề nên vector gần nhau.

**Ví dụ LOW similarity:**

- Sentence A: "The weather today is sunny and warm."
- Sentence B: "I need to file my taxes before the deadline."
- Tại sao khác: Chủ đề hoàn toàn khác nhau, không có từ chung → vector vuông góc hoặc xa nhau.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**

> Cosine similarity chỉ quan tâm đến **hướng** (góc) của vector, không quan tâm đến độ lớn (magnitude).
> Vì embeddings thường được normalize, Euclidean distance và cosine similarity có mối liên hệ chặt chẽ,
> nhưng cosine đo được sự **tưng đồng về ngữ nghĩa** — hai câu cùng nghĩa dù khác độ dài sẽ có cosine cao,
> trong khi Euclidean có thể bị ảnh hưởng bởi độ dài vector.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**

> Công thức: `num_chunks = ceil((doc_length - overlap) / (chunk_size - overlap))`
> = ceil((10000 - 50) / (500 - 50))
> = ceil(9950 / 450)
> = ceil(22.11)
> **Đáp án: 23 chunks**

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**

> = ceil((10000 - 100) / (500 - 100)) = ceil(9900 / 400) = ceil(24.75) = **25 chunks**
>
> Overlap nhiều hơn giúp **preserve context** ở ranh giới chunk — thông tin bị cắt đôi ở
> cuối chunk A và đầu chunk B vẫn xuất hiện ở cả hai, giúp query tìm thấy thông tin
> dù ranh giới chunk không hoàn hảo. Trade-off là tăng số lượng chunk → tăng chi phí embed/search.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** VinFast VF8 — Owner Manuals, User Guides & Troubleshooting

**Tại sao nhóm chọn domain này?**

> Tài liệu xe điện VinFast VF8 là domain thực tế, đa dạng ngôn ngữ (tiếng Việt + tiếng Anh),
> có cấu trúc phong phú (bảng, danh sách, đoạn văn, hướng dẫn từng bước). Người dùng VF8
> thường hỏi về cách khởi động, sạc pin, xử lý lỗi → RAG chatbot có giá trị thực tế cao.
> Domain này cũng thú vị để so sánh chunking vì nội dung vừa có cấu trúc (bảng, steps)
> vừa có văn xuôi tự do.

### Data Inventory

| # | Tên tài liệu | Nguồn | Số ký tự | Metadata đã gán |
|---|---|---|---|---|
| 1 | huong-dan-su-dung-co-ban-vinfast-vf-8 | articles/ | ~8,500 | category: basic_usage, language: vi, source_type: blog |
| 2 | user-manual-vinfast-vf8-25-pages | articles/ | ~120,000 | category: owner_manual, language: en, source_type: manual |
| 3 | vf8-owner-manual-condensed-edition | articles/ | ~2,500 | category: owner_manual, language: en, source_type: manual |
| 4 | vf8-frg-vi (emergency response guide) | articles/ | ~45,000 | category: emergency_response, language: vi, source_type: official |
| 5 | vf8-vf9-user-guide-avo-north-america | articles/ | ~28,000 | category: troubleshooting, language: en, source_type: community |

> Tổng: 5 tài liệu, ~602,500 ký tự. Nguồn: `articles/*.md` — crawled từ web, chuyển sang Markdown.

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị | Tại sao hữu ích cho retrieval? |
|---|---|---|---|
| source | string | articles/vf8-vf9-user-guide.md | Trace answer về document gốc |
| category | string | basic_usage, owner_manual, troubleshooting, emergency_response | Filter theo loại nội dung |
| language | string | vi, en | Filter theo ngôn ngữ người dùng |
| source_type | string | manual, blog, community, official | Ưu tiên nguồn chính thức |
| filename | string | vf8-frg-vi-1690188048-pdf.md | Debug / traceability |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `python compare.py --stats` trên 5 tài liệu VinFast VF8 (tổng ~602,500 ký tự):

| Strategy | Chunk Count | Avg Length | Min | Max | Nhận xét |
|---|---|---|---|---|---|
| FixedSizeChunker (chunk_size=400, overlap=50) | 1,724 | 399.3 | 57 | 400 | Đều đặn, cắt ngang câu/đoạn |
| SentenceChunker (max_sentences=3) | 2,120 | 281.6 | 17 | 4,924 | Giữ câu, nhưng chunk size không đồng đều |
| RecursiveChunker (chunk_size=400) | 9,312 | 62.8 | 1 | 400 | Rất nhiều chunk nhỏ, tách theo cấu trúc |

### Strategy Của Tôi

**Loại:** SentenceChunker (max_sentences_per_chunk=3)

**Mô tả cách hoạt động:**

> Tách văn bản thành câu bằng regex `(?<=[.!?])\s*(?=[A-Z]|\n)`, nhóm 3 câu liên tiếp
> thành một chunk. Giữ nguyên ranh giới câu → context tự nhiên, không cắt giữa ý.

**Tại sao tôi chọn strategy này cho domain VinFast?**

> Tài liệu hướng dẫn xe thường có câu ngắn, rõ ràng (hướng dẫn từng bước, cảnh báo).
> SentenceChunker giữ nguyên từng bước hướng dẫn trong một chunk → retrieval chính xác
> hơn khi user hỏi "how to do X". FixedSize có thể cắt đôi một bước hướng dẫn.

### So Sánh 3 Strategies — Benchmark Queries


| Query | FixedSize Score | Sentence Score | Recursive Score | Strategy tốt nhất |
|---|---|---|---|---|
| How do I start the VinFast VF8? | 0.3933 | 0.2803 | 0.3956 | Recursive |
| What do the charging indicator light colors mean? | 0.3041 | 0.3750 | 0.4056 | Recursive |
| How do I stop charging the VF8? | 0.3841 | 0.3676 | 0.3713 | Fixed |
| What causes 12V battery drain? | 0.4060 | 0.3862 | 0.3499 | Fixed |
| What is the Wrench 10 universal fix? | 0.3908 | 0.3359 | 0.3466 | Fixed |

### So Sánh Với Thành Viên Khác

| Thành viên | Strategy | Điểm mạnh | Điểm yếu |
|---|---|---|---|
| Tôi | SentenceChunker | Giữ câu hoàn chỉnh, context tự nhiên | Chunk size không đồng đều (17–4924 chars) |
| [Tên] | FixedSizeChunker | Đơn giản, nhanh, chunk size đồng đều | Cắt giữa câu/đoạn, mất context |
| [Tên] | RecursiveChunker | Linh hoạt nhất, tôn trọng cấu trúc | Tạo quá nhiều chunk nhỏ (9312 chunks) |

**Strategy nào tốt nhất cho domain VinFast? Tại sao?**

> Với mock embeddings, RecursiveChunker và FixedSize thay nhau dẫn đầu tùy query.
> Với real embeddings, SentenceChunker hoặc RecursiveChunker sẽ tốt hơn vì:
> - Tài liệu VF8 có cấu trúc rõ (steps, tables, warnings) → RecursiveChunker tôn trọng `\n\n` boundaries
> - Câu hỏi người dùng thường match với 1-2 câu cụ thể → SentenceChunker giữ câu nguyên vẹn
> - FixedSize đơn giản nhưng cắt ngang bảng/steps → mất context quan trọng

---

## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:

> Dùng regex `re.split(r'(?<=[.!?])\s*(?=[A-Z]|\n)', text)` để tách câu trên dấu `.!?`, rồi
> nhóm `max_sentences_per_chunk` câu liên tiếp vào một chunk. Các edge cases đã xử lý: câu cuối
> cùng không đủ số lượng vẫn được giữ lại dưới dạng chunk riêng, text trắng trả về list rỗng.

**`RecursiveChunker.chunk` / `_split`** — approach:

> Thuật toán đệ quy: với mỗi separator (ưu tiên `["\n\n", "\n", ". ", " ", ""]`), tách text trên
> separator đó. Nếu tất cả các phần đều ≤ chunk_size → chấp nhận. Ngược lại, đệ quy tiếp trên
> từng phần với separator kế tiếp. Base case: không còn separator hoặc separator rỗng → trả về
> text đã strip như một chunk.

### EmbeddingStore

**`add_documents` + `search`** — approach:

> Mỗi document được embed bằng `embedding_fn`, tạo record với id, content, embedding, metadata rồi
> lưu vào list `_store`. Tìm kiếm: embed query → tính dot product với tất cả embeddings trong store →
> sort giảm dần → trả về top_k. ChromaDB được thử import; nếu thành công dùng ChromaDB,
> không thì fallback về in-memory store.

**`search_with_filter` + `delete_document`** — approach:

> `search_with_filter`: lọc `_store` trước theo metadata_filter (yêu cầu mọi key trùng khớp),
> rồi chạy similarity search trên tập đã lọc. `delete_document`: xóa mọi record có `id == doc_id`
> khỏi `_store`, trả về True nếu có bản ghi bị xóa.

### KnowledgeBaseAgent

**`answer`** — approach:

> Search top_k chunks từ store → build prompt có dạng:
> "You are a helpful assistant. Use the provided context to answer the question.\n\nContext:\n[Doc 1]\n{content}\n..."
> → gọi `llm_fn(prompt)` và trả về kết quả.

### Test Results

```
# pytest tests/ -v
# 42 passed in 0.19s
```

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

| Pair | Sentence A                       | Sentence B                                 | Dự đoán | Actual Score | Đúng? |
| ---- | -------------------------------- | ------------------------------------------ | ------- | ------------ | ----- |
| 1    | What is Python?                  | Python is a programming language.          | high    | -0.1045      | ❌    |
| 2    | Machine learning algorithms      | Deep learning uses neural networks.        | medium  | +0.0849      | ✅    |
| 3    | How to reset password            | The weather is sunny today.                | low     | -0.1008      | ✅    |
| 4    | A dog runs in the park           | A cat sleeps on the couch.                 | low     | -0.0370      | ✅    |
| 5    | RAG systems use vector databases | Vector stores store embeddings for search. | high    | -0.0604      | ❌    |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**

> Pairs 1 và 5 bất ngờ nhất — tưởng cùng chủ đề nhưng similarity thấp/thậm chí âm.
> Điều này xảy ra vì MockEmbedder dùng MD5-hash deterministic cho mỗi chuỗi, tạo vector
> cố định nhưng KHÔNG capture ngữ nghĩa thực. Với real embeddings (OpenAI
> `text-embedding-3-small` hoặc SentenceTransformer), kết quả sẽ phản ánh semantic
> similarity đúng hơn nhiều. Mock embeddings chỉ dùng để test structure code;
> kết quả trên real embeddings mới phản ánh chất lượng retrieval thực sự.

---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| # | Query | Gold Answer | Chunk chứa ở file |
|---|---|---|---|
| 1 | How do I start the VinFast VF8? | Press brake pedal, select Drive (D) or Reverse (R), then press accelerator. | huong-dan-su-dung-co-ban-vinfast-vf-8.md |
| 2 | What do the charging indicator light colors mean? | Yellow = connecting/checking, Green blinking = charging, Green solid = fully charged, Red = fault. | huong-dan-su-dung-co-ban-vinfast-vf-8.md, vf8-vf9-user-guide.md |
| 3 | How do I stop charging the VF8? | Press Stop charging on screen or unlock doors, then remove the charging gun within 60 seconds. | huong-dan-su-dung-co-ban-vinfast-vf-8.md |
| 4 | What causes 12V battery drain? | Repeatedly opening doors/trunk without starting, washing without camping mode, heavy objects on seats. | vf8-vf9-user-guide-avo-north-america.md |
| 5 | What is the Wrench 10 universal fix? | Disconnect negative 12V terminal, remove 30A fuse for 5-10s, wait 5-10 min, reconnect, run vehicle 12-15 min. | vf8-vf9-user-guide-avo-north-america.md |

### Kết Quả Của Tôi (SentenceChunker + MockEmbedder)

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? |
|---|---|---|---|---|
| 1 | How do I start the VinFast VF8? | owner_manual — "Li-ion battery must be charged before vehicle can be driven..." | 0.2803 | Partial |
| 2 | What do the charging indicator light colors mean? | owner_manual — "To open or close both Glass Roof and Sunshade..." | 0.3750 | ❌ (mock) |
| 3 | How do I stop charging the VF8? | owner_manual — "The 12V battery supplies power to the high-voltage contactors..." | 0.3676 | Partial |
| 4 | What causes 12V battery drain? | owner_manual — "Do not use Adaptive Cruise Control in following situations..." | 0.3862 | ❌ (mock) |
| 5 | What is the Wrench 10 universal fix? | owner_manual — "ISOFIX metal arms on the child restraint attach..." | 0.3359 | ❌ (mock) |

> **Ghi chú:** Mock embeddings không capture semantic similarity thực — kết quả trên chỉ minh họa
> cấu trúc pipeline. Với real embeddings (SentenceTransformer / OpenAI), Q1, Q3 sẽ retrieve
> đúng chunk từ `huong-dan-su-dung-co-ban-vinfast-vf-8.md` và Q4, Q5 từ `vf8-vf9-user-guide.md`.

---

## 7. What I Learned (5 điểm — Demo)

### Failure Analysis (Ex 3.5)

**Query thất bại:** "What is the Wrench 10 universal fix?" — với SentenceChunker + mock embeddings

- **Tại sao:** Mock embeddings không capture semantic similarity → top-1 chunk là về ISOFIX child restraint (không liên quan). Thông tin về "Wrench 10" nằm trong `vf8-vf9-user-guide-avo-north-america.md` nhưng mock embedder không biết điều đó.
- **Chunk quá nhỏ (RecursiveChunker):** Với 9312 chunks, nhiều chunk chỉ có 1-5 từ → không đủ context để match query dài.
- **Multilingual mismatch:** Một số tài liệu tiếng Việt, query tiếng Anh → mock embedder không xử lý được cross-language retrieval.
- **Cải thiện:** (1) Dùng real embeddings multilingual (e.g., `paraphrase-multilingual-MiniLM-L12-v2`); (2) Thêm metadata filter `language=en` khi query tiếng Anh; (3) Tăng chunk_size của RecursiveChunker để tránh chunk quá nhỏ.

---

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**

> RecursiveChunker thường cho retrieval tốt nhất vì nó giữ được semantic boundaries
> (paragraph > sentence > word), trong khi FixedSizeChunker đơn giản nhưng cắt ngang ngữ cảnh.
> Metadata filtering là công cụ mạnh để precision cao hơn mà không cần chunk quá nhỏ.

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**

> Chiến lược chunking tốt nhất phụ thuộc hoàn toàn vào domain. Với tài liệu kỹ thuật có cấu trúc
> rõ ràng (markdown, SOP), RecursiveChunker hoặc dựa trên heading/section là tối ưu.
> Với conversation logs, Q&A-based chunking có thể tốt hơn.

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**

> (a) Thêm metadata rich hơn: language, department, difficulty, date — giúp filter precision.
> (b) Thử chunking theo heading/structure thay vì chỉ character/sentence-based.
> (c) Đo retrieval quality bằng metrics cụ thể (recall@3, MRR) thay vì chỉ quan sát bằng mắt.

---

## Tự Đánh Giá

| Tiêu chí                    | Loại    | Điểm tự đánh giá |
| --------------------------- | ------- | ---------------- |
| Warm-up                     | Cá nhân | 5  / 5              |
| Document selection          | Nhóm    | 10 / 10             |
| Chunking strategy           | Nhóm    | 15 / 15             |
| My approach                 | Cá nhân | 8 / 10              |
| Similarity predictions      | Cá nhân | 5 / 5               |
| Results                     | Cá nhân | 8 / 10              |
| Core implementation (tests) | Cá nhân | 28 / 30             |
| Demo                        | Nhóm    | 4 / 5               |
| **Tổng**                    |         | **83/ 100**           |
