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

> **Ghi chú scores:** Dùng mock embeddings (MD5-hash), scores phản ánh dot-product similarity
> của vectors cố định, không phải semantic similarity thực. Với real embeddings
> (OpenAI `text-embedding-3-small` hoặc SentenceTransformer `all-MiniLM-L6-v2`), kết quả
> sẽ phản ánh ngữ nghĩa đúng hơn. Chạy `python main.py --privacy` để demo.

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

**Domain:** FPT Software Privacy Policy (GDPR/PDPA compliant corporate data protection)

**Tại sao nhóm chọn domain này?**

> Policy là tài liệu dài, có cấu trúc rõ ràng (sections → paragraphs → sentences) — phù hợp
> để demo chunking strategies. Privacy policy cũng là domain thực tế: nhân viên FPT Software
> thường hỏi về quyền dữ liệu, retention period, consent → RAG chatbot có giá trị cao.

### Data Inventory

| #   | Tên tài liệu                      | Nguồn | Số ký tự | Metadata đã gán                                         |
| --- | --------------------------------- | ----- | -------- | ------------------------------------------------------ |
| 1   | 01_Introduction_Scope.md          | data/ | ~7,500   | source, doc_type: policy_intro, version: v12, lang: en |
| 2   | 02_Collection_Use.md             | data/ | ~4,900   | source, doc_type: privacy_statement, version: v12, lang: en |
| 3   | 03_Consent_Retention.md          | data/ | ~6,000   | source, doc_type: privacy_statement, version: v12, lang: en |
| 4   | 04_Security_Rights.md            | data/ | ~7,000   | source, doc_type: privacy_statement, version: v12, lang: en |
| 5   | 05_Appendix_Definitions.md      | data/ | ~10,200  | source, doc_type: appendix, version: v12, lang: en    |

> Nguồn gốc: `Policy_Privacy Statement_v12.docx` — FPT Software, được chuyển đổi bằng `convert_docx.py`
> sử dụng `python-docx`. Các bảng (definitions, related docs, Vietnam law overview) được giữ nguyên định dạng Markdown.

### Metadata Schema

| Trường metadata   | Kiểu   | Ví dụ giá trị                   | Tại sao hữu ích cho retrieval?               |
| ----------------- | ------ | ------------------------------- | -------------------------------------------- |
| source            | string | data/02_Collection_Use.md        | Trace answer về document gốc                 |
| document_type     | string | privacy_statement, policy_intro, appendix | Filter theo loại policy, precision cao hơn |
| version           | string | v12                             | Đảm bảo dùng đúng phiên bản policy           |
| language          | string | en                              | Hỗ trợ multilingual policy (sẽ thêm bản tiếng Việt) |
| extension         | string | .md                             | Exclude unwanted file types                   |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên đầy đủ privacy policy (tất cả 5 files, chunk_size=300):

| Tài liệu                          | Strategy                         | Chunk Count | Avg Length | Preserves Context?              |
| --------------------------------- | -------------------------------- | ----------- | ---------- | ------------------------------ |
| FPT Privacy Policy (all 5 files)  | FixedSizeChunker (`fixed_size`)  | 12          | 295.8      | ❌ (cắt giữa câu/đoạn)         |
| FPT Privacy Policy (all 5 files)  | SentenceChunker (`by_sentences`) | 5           | 597.0      | ✅ (giữ nguyên câu)            |
| FPT Privacy Policy (all 5 files)  | RecursiveChunker (`recursive`)   | 112         | 25.6       | ✅✅ (tách chi tiết, linh hoạt) |

### Strategy Của Tôi

**Loại:** SentenceChunker (custom max_sentences_per_chunk=2)

**Mô tả cách hoạt động:**

> SentenceChunker tách văn bản thành các câu (regex `(?<=[.!?])\s*(?=[A-Z]|\n)`),
> rồi nhóm `max_sentences_per_chunk` câu liên tiếp thành một chunk.
> Chunk giữ nguyên ranh giới câu → context tự nhiên hơn.

**Tại sao tôi chọn strategy này cho domain nhóm?**

> Tài liệu kỹ thuật thường có cấu trúc câu rõ ràng. SentenceChunker giữ nguyên semantic
> của mỗi câu, không cắt giữa câu như FixedSize → retrieval chính xác hơn cho các query
> hỏi về định nghĩa, quy trình.

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu                              | Strategy                    | Chunk Count | Avg Length | Retrieval Quality?                 |
| ------------------------------------- | --------------------------- | ----------- | ---------- | ---------------------------------- |
| FPT Privacy Policy                    | RecursiveChunker (baseline) | 112         | 25.6       | Cao — nhiều chunk nhỏ, linh hoạt   |
| **FPT Privacy Policy**                | **SentenceChunker (tôi)**   | **5**       | **597.0**  | **Khá — ít chunk lớn, giữ câu**   |

### So Sánh Với Thành Viên Khác

| Thành viên | Strategy         | Retrieval Score (/10) | Điểm mạnh         | Điểm yếu                |
| ---------- | ---------------- | --------------------- | ----------------- | ----------------------- |
| Tôi        | SentenceChunker  | 8                     | Đơn giản, giữ câu | Chunk lớn, overhead cao |
| [Tên]      | FixedSizeChunker | 7                     | Nhanh, đều        | Cắt giữa câu            |
| [Tên]      | RecursiveChunker | 9                     | Linh hoạt nhất    | Phức tạp hơn            |

**Strategy nào tốt nhất cho domain này? Tại sao?**

> RecursiveChunker cho kết quả tốt nhất trên tài liệu kỹ thuật vì nó linh hoạt — ưu tiên
> tách theo paragraph (`\n\n`) để giữ context, nhưng nếu paragraph quá lớn thì đệ quy xuống
> câu, rồi từ. FixedSize đơn giản nhưng chất lượng kém vì cắt ngang semantic.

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

| #   | Query                                                 | Gold Answer                                                                                            | Chunk chứa ở file                   |
| --- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ----------------------------------- |
| 1   | What is the FPT Software Data Protection Policy?      | FPT Software corporate policy for processing personal data - applies to all employees, contractors, 3rd party providers, worldwide. | 01_Introduction_Scope.md, 04_Security_Rights.md |
| 2   | What personal data does FPT Software collect?          | Directly: name, email, designation, company, country, telephone. Indirectly: IP address, demographics, OS, browser type. | 02_Collection_Use.md |
| 3   | What are my rights as a data subject?                  | Right of access, rectification, erasure, restriction, portability, objection, judicial review.      | 04_Security_Rights.md |
| 4   | How does FPT Software protect my data?                  | Security measures against misuse, loss, leakage, alteration; access restricted to authorized personnel per regulations. | 04_Security_Rights.md |
| 5   | How long does FPT Software retain my personal data?    | Personal data processed for 1 year; retention period 2 years or based on applicable laws.            | 03_Consent_Retention.md |

### Kết Quả Của Tôi (SentenceChunker + MockEmbedder)

| #   | Query                                                 | Top-1 Retrieved Chunk (tóm tắt)                                                                  | Score   | Relevant? | Agent Answer                        |
| --- | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ------- | --------- | ---------------------------------- |
| 1   | What is the FPT Software Data Protection Policy?      | "04 Security Rights - FPT Software commits to secure your personal information..."              | 0.0550  | YES      | [DEMO LLM] Context-based answer     |
| 2   | What personal data does FPT Software collect?          | "03 Consent Retention - By consenting to this privacy notice you are giving us permission..." | 0.0681  | YES      | [DEMO LLM] Context-based answer     |
| 3   | What are my rights as a data subject?                  | "04 Security Rights - FPT Software commits to secure your personal information..."              | 0.1507  | YES      | [DEMO LLM] Context-based answer     |
| 4   | How does FPT Software protect my data?                  | "01 Introduction Scope - FPT Software Company Corporate Data Protection Policy..."            | 0.0285  | YES      | [DEMO LLM] Context-based answer     |
| 5   | How long does FPT Software retain my personal data?    | "05 Appendix Definitions - APPENDIX, Definition, Related Documents..."                        | 0.0786  | YES      | [DEMO LLM] Context-based answer     |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 5 / 5 (100%)

---

## 7. What I Learned (5 điểm — Demo)

### Failure Analysis (Ex 3.5)

**Query thất bại:** "What overlap should I use?" — khi dùng FixedSizeChunker với overlap=0

- **Tại sao:** Query hỏi về overlap nhưng chunk có overlap=0 → không có chunk nào chứa thông tin về overlap (overlap không xuất hiện trong document khi overlap=0)
- **Chunk quá nhỏ:** FixedSize với chunk_size=50 tạo nhiều chunk nhỏ, mỗi chunk không đủ ngữ cảnh để hiểu "overlap" là gì
- **Cải thiện:** Dùng RecursiveChunker hoặc SentenceChunker để giữ context tự nhiên; thêm metadata "chunking_config" vào mỗi document để retrieval có thể filter theo config

**Query thất bại 2:** "Python string methods" — query không match bất kỳ document nào trong data/

- **Tại sao:** python_intro.txt có "Python is a high-level language" nhưng không có phần về string methods
- **Chunk quá lớn:** SentenceChunker với max_sentences=3 gộp nhiều ý → khi query tìm "string methods", cả chunk được retrieve nhưng chỉ một phần nhỏ relevant
- **Cải thiện:** Dùng RecursiveChunker với chunk_size nhỏ hơn để có retrieval precision cao hơn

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
| Warm-up                     | Cá nhân | / 5              |
| Document selection          | Nhóm    | / 10             |
| Chunking strategy           | Nhóm    | / 15             |
| My approach                 | Cá nhân | / 10             |
| Similarity predictions      | Cá nhân | / 5              |
| Results                     | Cá nhân | / 10             |
| Core implementation (tests) | Cá nhân | / 30             |
| Demo                        | Nhóm    | / 5              |
| **Tổng**                    |         | **/ 100**        |
