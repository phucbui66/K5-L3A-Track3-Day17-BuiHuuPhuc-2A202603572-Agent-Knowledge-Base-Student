# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Bùi Hữu Phúc · **MSSV:** 2A202603572
**Môi trường đã chạy:** Python 3.12, BM25 offline, không embedding.
**Provider / model hiện tại:** Gemini API qua endpoint tương thích OpenAI; `MODEL_STRONG=gemini-3.5-flash-lite`, `MODEL_FAST=gemini-3.5-flash-lite`.
**Trạng thái ngày 02/12/2026:** 20/20 test offline pass. Đã tạo wiki và graph LLM đầy đủ; benchmark có 125/150 kết quả thành công. Còn graph q23 và hybrid q02–q25 do hết quota Gemini Free Tier 500 yêu cầu/ngày/model. API yêu cầu chờ khoảng 13 giờ 27 phút tại thời điểm kiểm tra. Chưa đủ điều kiện nộp bản cuối; không dùng điểm stub hoặc lỗi quota làm kết quả chất lượng.

## 0. Đọc repo

Các hệ thống dùng chung `flat_rag.generate`, prompt trả lời, client LLM, model và cache; khác nhau ở cách lấy ngữ cảnh. `Usage` lưu riêng theo thread; `imap` cộng usage của worker vào usage của thread gọi qua `_merge` dưới lock. Benchmark tách usage của hệ thống khỏi usage của judge; cache hit giữ token và thời gian LLM gốc để so sánh.

Metadata mỗi trang gồm `url`, `title`, `section`, `prev`, `next`, `links`, `symbols`; khi đọc bổ sung `slug`, `markdown`. `next` tạo cạnh NEXT và hỗ trợ follow-links; `links` dùng cho duyệt trang và LINKS_TO; `symbols` tạo MENTIONS/MEMBER_OF. `prev` được giữ trong metadata, bản hiện tại không tạo cạnh PREV.

25 câu gồm 13 single_hop, 4 multi_hop, 2 aggregation, 3 cross_component, 1 conflict, 2 unanswerable. Giả thuyết trước benchmark: flat khó hơn ở câu tổng hợp, nối nhiều trang và mâu thuẫn vì top-k có thể bỏ sót một phần bằng chứng. Chưa thể kết luận accuracy khi chưa gọi model.

## 1. Khám phá corpus

| Section | Số trang |
|---|---:|
| examples | 13 |
| about | 5 |
| graph-nexus | 3 |
| basics | 8 |
| best-practices | 7 |
| features | 12 |
| installing | 10 |
| integrations | 6 |
| timeline-js | 24 |
| timeline-react | 21 |
| site | 1 |

Tổng **110 trang**. Dài nhất: `graph-nexus-timeline-js-api`, **41.246 ký tự** body; ngắn nhất: `examples-teammessages`, **105 ký tự**. Jaccard shingle 5 từ ≥0,5, chỉ so khác section: **16 cặp / 16 trang trùng**. Top symbol theo số trang có nhắc: Chart.load (12), Chart.layout (10), Chart.foreground (8); Graph.neighbours, Chart.setProperties, Chart.expand, Chart.merge, Chart.options đều 6 trang.

Tài liệu Timeline JS/React gần trùng có thể chiếm nhiều vị trí top-k mà ít thêm thông tin. Trang API dài có thông tin trải qua nhiều section; cắt cố định có thể tách tên API khỏi mô tả. Các trang PDF còn có tuyên bố mâu thuẫn, nên tìm được một trang chưa đảm bảo câu trả lời đầy đủ.

## 2. Chunking, BM25, flat RAG

Đo top-6 chunk cho toàn bộ 25 câu; trung bình recall chỉ tính 23 câu có gold. Fixed: size 1.200, overlap 200; heading: max_chars 2.000, giữ nguyên code fence, gắn breadcrumb.

| Câu | Gold (slug rút gọn) | Fixed recall | Heading recall |
|---|---|---:|---:|
| q01 | integrations-webgl | 1 | 1 |
| q02 | integrations-webgl | 1 | 1 |
| q03 | xem gold gốc | 1 | 1 |
| q04 | xem gold gốc | 1 | 1 |
| q05 | features-self-links | 1 | 1 |
| q11 | features-pdf-export; about-security; integrations-third-party-libraries | 2/3 | 1 |

Fixed sinh **499 chunk**, recall trung bình **92,03%**; heading sinh **808 chunk**, recall **93,48%**. Cả hai có ít nhất một trang gold cho **23/23** câu; đủ mọi trang gold: fixed **19/23**, heading **20/23**. Heading tăng khoảng **1,45 điểm phần trăm**, chưa phải bằng chứng tăng accuracy. Breadcrumb bổ sung tên chủ đề vào đoạn vốn chỉ có mô tả; tokenizer giữ tên API đầy đủ đồng thời tách camelCase và dotted names, giúp khớp cả tên hàm lẫn từ ngữ tự nhiên.

## 3. Agentic loop

Judge dùng tier fast, parse JSON có kiểm kiểu; `sufficient=true` buộc action answer. Dữ liệu sai có fallback search an toàn. Loop khởi đầu bằng search, chống lặp action, dedupe evidence theo id, dừng khi đủ ngữ cảnh, hết ngân sách hoặc không thêm evidence; context tối đa 14.000 ký tự.

Test offline xác minh kịch bản search → answer qua 2 bước và dừng khi open_page không tồn tại. Đã lưu 25 trace model thực tại `out/agentic_traces.json`, khôi phục hoàn toàn từ cache:

| Câu | Bước | Hành động controller | sufficient cuối |
|---|---:|---|---|
| q01 | 1 | answer | true |
| q02 | 3 | search → search → answer | true |
| q24 | 2 | search → search | false |

Không có trace nào trong 25 câu chọn `follow_links`; chưa có ví dụ model thực cho nhánh này. Trung bình flat: 1 lời gọi, 1.056,60 token vào / 65,48 ra mỗi câu; agentic: 2,24 lời gọi, 2.067,24 token vào / 104,24 ra. Các số này loại trừ judge chấm điểm benchmark.

## 4. Compiled wiki

Đã chạy compiler trên 110 trang với `gemini-3.5-flash-lite`: 22 bài wiki, 16 trang gần trùng, 22 dòng conflict theo lint; 132 lời gọi, 181.147 token vào và 43.085 token ra. Một trang (`graph-nexus-about-performance`) có notes thiếu summary/facts sau parse. Chi phí ghi nhận 0 USD theo cấu hình Free Tier; đây không phải phép đo giá trị kinh tế của token.

Dòng compiler tạo trong topic `export`: “CONFLICT: The PDF writer is built into Nexus and requires no extra dependencies [graph-nexus-features-pdf-export] vs Using PDF chart export requires importing PDFKit and optionally SVG-to-PDFKit as third-party plugins [graph-nexus-about-security].”

Kiểm tra trực tiếp nguồn xác nhận mâu thuẫn: [PDF Export](data/raw/graph-nexus-features-pdf-export.md) mô tả export không cần thêm dependency; [Platforms and Dependencies](data/raw/graph-nexus-integrations-third-party-libraries.md) nói PDF export dùng PDFKit và có thể dùng SVG-to-PDFKit. Phải giữ cả hai nguồn khi trả lời thay vì tự chọn một bên.

## 5. Knowledge graph

Đã chạy deterministic + derived, không gọi LLM:

| Loại | Số lượng | Lớp |
|---|---:|---|
| Page / Section / Symbol / Object | 110 / 11 / 266 / 11 | node |
| IN_SECTION / NEXT / LINKS_TO | 110 / 95 / 347 | deterministic |
| MENTIONS / MEMBER_OF | 434 / 256 | deterministic |
| RELATED | 156 | derived |

Tổng **398 node, 1.398 cạnh**: 1.242 deterministic, 156 derived. Bộ trích triple kiểm ontology, head/tail và evidence; type lạ chuyển Feature theo đặc tả. Đã triển khai cả stretch SIMILAR_TO nhưng không bật trong graph mặc định.

Lượt graph có LLM ngày 02/12/2026: **657 node, 2.415 cạnh**, gồm 1.242 deterministic, 350 LLM và 823 derived. Trích trên 110 trang bằng 110 lời gọi, 146.983 token vào, 27.724 token ra. Đối chiếu phản hồi thô trong cache: 350 triple, 0 bị loại vì ontology, 0 vì evidence; cả 110 phản hồi parse được thành danh sách. Ba triple hữu ích và một triple sai lọt bộ lọc cần người học tự kiểm tra và phân tích. Thử nghiệm offline trước đó cho thấy đảo thứ tự 15 từ đầu một trang vẫn vượt `evidence_ok`.

## 6. GraphRAG

Trên graph không LLM, q11 có **22 node / 35 cạnh** sau mở rộng 2 hop. Có tới trang PDF Export và Platforms and Dependencies; danh sách đầy đủ lưu trong `out/offline_analysis.json`. Flat heading top-6 chứa đủ 3 gold; fixed chỉ có 2/3. Sự có mặt của trang trong subgraph hoặc một cạnh dẫn tới trang không đồng nghĩa generator đã nhận đoạn văn giải thích mâu thuẫn: textualize chỉ chọn tối đa 6 passage và 40 fact.

Bỏ hub cut-off làm q11 tăng thành **122 node / 181 cạnh**, so với 22/35 ban đầu. Đây là số đo độ rộng truy hồi, chưa phải chất lượng câu trả lời; không kết luận graph tốt hơn khi chưa chạy generator và judge.

Đo lại trên graph có LLM: q11 có **90 node / 254 cạnh**; bỏ hub cut-off có **204 node / 524 cạnh**. Dữ liệu kiểm tra lưu tại `out/validation_evidence.json`. Kết quả này tách biệt với graph không LLM ở trên.

## 7. Benchmark

**125/150 kết quả thành công, chưa có benchmark đầy đủ.** Lượt thử cũ đã lưu riêng; lượt hiện tại dùng cùng `gemini-3.5-flash-lite`. Closed-book, flat, agentic và wiki đủ 25 câu; graph mới có 24, hybrid mới có 1. Không so sánh điểm tổng hợp của graph/hybrid với các nhóm đủ 25 câu. Năm dòng lỗi quota đã được lưu riêng và bỏ khỏi checkpoint để lần chạy tiếp thực hiện lại; không chọn lọc theo score. `out/index_costs.json` đã có cả wiki và graph. Giá token cấu hình bằng 0 theo Free Tier; không suy ra điểm hòa vốn tiền tệ từ phép chia 0/0.

| system | số câu | accuracy | gold-page recall | latency (s) | LLM calls/q | tokens in / out mỗi câu |
|---|---:|---:|---:|---:|---:|---:|
| closed_book | 25 | 28% | 0% | 2,36 | 1,0 | 41 / 80 |
| flat | 25 | 96% | 93% | 2,90 | 1,0 | 1.057 / 65 |
| agentic | 25 | 96% | 92% | 6,24 | 2,2 | 2.067 / 104 |
| wiki | 25 | 58% | 94% | 3,21 | 1,0 | 2.002 / 33 |
| graph (thiếu q23) | 24 | 83% | 95% | 4,65 | 1,0 | 2.628 / 49 |
| hybrid (chỉ q01) | 1 | 100% | 100% | 6,00 | 1,0 | 1.765 / 35 |

Đã chuẩn bị 5 kết quả thật cùng đáp án tham chiếu và lý do judge trong `out/judge_review.json` (q01, q07, q11, q24, q25); phần đồng ý/không đồng ý đang để trống để người học tự kiểm tra. Ví dụ cần xem lại: flat q07 và q11 đều recall 100% nhưng score 0,5. Phân tích theo loại câu, ba triple hữu ích, một triple sai, đánh giá ablation hub cut-off bằng câu trả lời và khuyến nghị cuối còn cần người học hoàn thành.

Sau khi quota được cấp lại, giữ nguyên model và chạy tiếp từ gốc repo (wiki và graph đã tạo; hai lệnh đầu chỉ dùng khi cần dựng lại index):

```powershell
.venv/Scripts/python.exe -m kb.compile_wiki
.venv/Scripts/python.exe -m kb.graph_build
.venv/Scripts/python.exe -m kb.benchmark
.venv/Scripts/python.exe -m kb.benchmark --report
```

Sau đó cập nhật bảng benchmark đầy đủ và hoàn thành phân tích của người học. Nếu index có chi phí I, query flat tốn Cf và query phương án mới tốn Cn thì hòa vốn N = I/(Cf−Cn), chỉ hữu hạn khi Cf>Cn. Khi dùng giá token trả phí để tính tình huống giả định, phải ghi rõ không phải chi phí đã thanh toán. Judge cùng model với generator có thể ưu ái cách diễn đạt quen thuộc; 25 câu, một lần chạy không đủ cho kết luận tổng quát.

## 8. Khuyến nghị tạm thời

Tôi chọn heading BM25 làm mốc ban đầu vì đã đạt recall 93,48% trên 23 câu có gold mà không cần API để lập chỉ mục. Chỉ số này chưa chứng minh chất lượng trả lời, đặc biệt với câu mâu thuẫn. Cần đo accuracy, latency và chi phí thật của cả 6 hệ thống trước khi quyết định đầu tư wiki hoặc graph LLM cho tài liệu công ty.

**Tái lập số liệu offline:** `.venv/Scripts/python.exe -m tools.analyze`. Kiểm tra code: `.venv/Scripts/python.exe -m pytest -q` → **20 passed**. Không sửa tests hoặc dữ liệu câu hỏi.
