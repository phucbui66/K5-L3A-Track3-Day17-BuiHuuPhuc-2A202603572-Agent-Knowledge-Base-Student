# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Bùi Hữu Phúc · **MSSV:** 2A202603572 · **Ngày:** 02/12/2026
**Môi trường:** Python 3.12, BM25, không embedding; Gemini API tương thích OpenAI; hai tier cùng `gemini-3.5-flash-lite`.
**Công bố hỗ trợ:** Báo cáo được biên tập với trợ lý AI; phần đối chiếu 5 câu dưới đây do trợ lý thực hiện trên đáp án, câu trả lời và corpus, không phải xác nhận người học đã kiểm tra độc lập.
**Trạng thái:** 20/20 test pass; wiki/graph đầy đủ; benchmark **125/150**. Thiếu graph q23 và hybrid q02–q25 vì hết quota 500 yêu cầu/ngày/model. Đây chưa phải bản thực nghiệm cuối.

## 0. Đọc repo

Sáu hệ thống dùng chung generator, prompt, model và cache; khác nhau ở ngữ cảnh truy hồi. `Usage` tách theo thread; `imap` cộng usage worker về thread gọi qua `_merge` có lock. Benchmark loại chi phí judge khỏi chi phí trả lời; cache replay token/thời gian LLM gốc. Metadata gồm `url`, `title`, `section`, `prev`, `next`, `links`, `symbols`; khi đọc thêm `slug`, `markdown`. `next` hỗ trợ NEXT/follow-links, `links` hỗ trợ LINKS_TO/duyệt trang, `symbols` tạo MENTIONS/MEMBER_OF; `prev` chưa tạo cạnh PREV.

25 câu gồm 13 single_hop, 4 multi_hop, 2 aggregation, 3 cross_component, 1 conflict, 2 unanswerable. Giả thuyết ban đầu là flat khó hơn ở aggregation/conflict vì bằng chứng rải nhiều đoạn; kết quả dưới đây chỉ ủng hộ một phần giả thuyết đó.

## 1. Khám phá corpus

| Section | Trang | Section | Trang |
|---|---:|---|---:|
| examples | 13 | about | 5 |
| graph-nexus | 3 | basics | 8 |
| best-practices | 7 | features | 12 |
| installing | 10 | integrations | 6 |
| timeline-js | 24 | timeline-react | 21 |
| site | 1 | **Tổng** | **110** |

Dài nhất: `graph-nexus-timeline-js-api`, 41.246 ký tự body; ngắn nhất: `examples-teammessages`, 105 ký tự. Jaccard shingle 5 từ ≥0,5, chỉ so khác section: 16 cặp/16 trang gần trùng. Top symbol theo số trang: Chart.load 12, Chart.layout 10, Chart.foreground 8; Graph.neighbours, Chart.setProperties, Chart.expand, Chart.merge, Chart.options đều 6.

Các trang JS/React gần trùng có thể chiếm nhiều chỗ top-k nhưng ít thêm bằng chứng. API dài làm mô tả bị tách khỏi tên hàm; thông tin PDF mâu thuẫn giữa nhiều trang khiến một đoạn đúng cục bộ vẫn chưa đủ để trả lời.

## 2. Chunking, BM25, flat RAG

Fixed dùng size 1.200/overlap 200; heading dùng max_chars 2.000, giữ code fence và breadcrumb. Đo top-6 trên 25 câu; recall trung bình chỉ tính 23 câu có gold.

| Câu | Gold slug (bỏ tiền tố graph-nexus-) | Fixed recall | Heading recall |
|---|---|---:|---:|
| q01 | integrations-webgl | 1 | 1 |
| q02 | integrations-webgl | 1 | 1 |
| q03 | basics-layout-basics | 1 | 1 |
| q04 | basics-combos; basics-layout-basics | 1 | 1 |
| q05 | features-self-links | 1 | 1 |
| q11 | features-pdf-export; about-security; integrations-third-party-libraries | 2/3 | 1 |

Fixed: 499 chunk, mean recall 92,03%, đủ mọi gold ở 19/23 câu. Heading: 808 chunk, 93,48%, đủ gold ở 20/23; cả hai có ít nhất một gold ở 23/23. Mức tăng 1,45 điểm phần trăm là cải thiện retrieval, chưa tự chứng minh accuracy tăng. Breadcrumb bổ sung chủ đề; tokenizer giữ tên API và tách camelCase/dotted names để khớp cả tên hàm lẫn từ tự nhiên. RRF kết hợp thứ hạng các danh sách thay vì cộng điểm BM25 và embedding khác thang; lượt này chỉ bật BM25.

## 3. Agentic loop

Judge parse JSON có kiểm kiểu/fallback; loop dedupe evidence, chống lặp action và dừng khi đủ context, hết budget hoặc không thêm bằng chứng. Context giới hạn 14.000 ký tự. Đã replay đủ 25 trace từ cache, không gọi model thêm:

| Câu | Bước | Hành động controller | Dừng |
|---|---:|---|---|
| q01 | 1 | answer | sufficient=true |
| q02 | 3 | search → search → answer | sufficient=true |
| q24 | 2 | search → search | sufficient=false; không thêm evidence |

Không trace nào chọn `follow_links`; chưa có trace thực cho yêu cầu này, không thay bằng dữ liệu giả. Flat trung bình 1 call, 1.056,60 token vào/65,48 ra; agentic 2,24 call, 2.067,24 vào/104,24 ra: tăng 1,24 call và 1.049,40 token tổng/câu, nhưng cùng mean score 96%. Agentic q11 báo sufficient ngay bước 1 trong khi benchmark chỉ chấm 0,5: sufficiency judge có thể chấp nhận context/câu trả lời chưa giải quyết mâu thuẫn.

## 4. Compiled wiki

Compiler xử lý 110 trang, 22 topic, 16 duplicate, 22 dòng được lint đánh dấu conflict; 132 call, 181.147 token vào/43.085 ra. `graph-nexus-about-performance` có notes thiếu summary/facts sau parse: fallback an toàn không đồng nghĩa bảo toàn nội dung.

Dòng trong topic export:

> CONFLICT: The PDF writer is built into Nexus and requires no extra dependencies [graph-nexus-features-pdf-export] vs Using PDF chart export requires importing PDFKit and optionally SVG-to-PDFKit as third-party plugins [graph-nexus-about-security].

Đối chiếu [PDF Export](data/raw/graph-nexus-features-pdf-export.md) với [Security](data/raw/graph-nexus-about-security.md) và [Platforms and Dependencies](data/raw/graph-nexus-integrations-third-party-libraries.md) xác nhận hai phát biểu đối lập. Wiki q11 đạt 1 trong khi flat/agentic/graph đều 0,5: đánh dấu xung đột ngay trong ngữ cảnh hữu ích ở câu này. Tuy nhiên wiki q03/q04 có recall 1 nhưng score 0, nên việc có trích nguồn không bảo đảm giữ đủ chi tiết để trả lời.

## 5. Knowledge graph

Graph đầy đủ có **657 node/2.415 cạnh**. Node: Page 110, Section 11, Symbol 266, Object 11, Option 85, Feature 54, Method 30, Component 28, Value 23, Library 22, Event 11, Mode 6.

| Lớp | Quan hệ và số lượng | Tổng cạnh |
|---|---|---:|
| deterministic | IN_SECTION 110; NEXT 95; LINKS_TO 347; MENTIONS 434; MEMBER_OF 256 | 1.242 |
| LLM | REQUIRES 87; CONFIGURED_BY 108; DEFAULT_IS 26; ALTERNATIVE_TO 6; REPLACED_BY 7; INCOMPATIBLE_WITH 8; IGNORES 5; PART_OF 103 | 350 |
| derived | MENTIONED_IN 485; RELATED 338 | 823 |

Trích 110 trang: 110 call, 146.983 token vào/27.724 ra. Đối chiếu cache: 110 phản hồi parse được, 350 triple; loại vì ontology **0/350**, vì evidence **0/350**. Ba triple có ích đã kiểm nguồn: `map mode —REQUIRES→ Leaflet` ([Security](data/raw/graph-nexus-about-security.md)); `map mode —IGNORES→ view3d` ([3D View](data/raw/graph-nexus-features-3d-view.md)); `bind() —REPLACED_BY→ on()` ([Events](data/raw/graph-nexus-basics-events-basics.md)). Chúng thể hiện dependency, giới hạn kết hợp và chuyển API.

Triple sai lọt: `chart.export —INCOMPATIBLE_WITH→ same-origin policy`, nguồn [CORS](data/raw/graph-nexus-best-practices-cross-origin-images-cors.md). Trang chỉ nói ảnh khác origin có thể bị chặn và đưa cách sửa bằng header/proxy; quan hệ đã khái quát thành bất tương thích toàn bộ. Evidence còn dùng dấu `...` thay một đoạn có phủ định. Nhánh kiểm overlap từ chấp nhận vì từ vựng trùng, không kiểm tính nguyên văn hay quan hệ được suy ra. Do đó tỷ lệ loại 0% chưa phải bằng chứng extraction chính xác.

## 6. GraphRAG

Seed kết hợp entity khớp câu hỏi với BM25; mở rộng hai chiều 2 hop, bỏ loại cạnh không phù hợp và hạn chế mở rộng hub. Trên graph có LLM, q11 có **90 node/254 cạnh**, gồm PDF Export, Security và Third-party Libraries; flat heading top-6 cũng chứa đủ ba gold (fixed chỉ 2/3). Textualize giới hạn 6 passage/40 fact: việc gold có mặt trong subgraph chưa bảo đảm mọi phát biểu đối lập tới được generator. Graph q11 recall 1 nhưng score 0,5, phù hợp với giới hạn đó; chưa đủ để quy lỗi riêng cho một bước.

Bỏ hub cut-off tăng thành **204 node/524 cạnh** (2,27 lần node, 2,06 lần cạnh). Chưa đo câu trả lời của ablation vì hết quota, nên không kết luận chất lượng tăng/giảm. Mốc graph không LLM là 398 node/1.398 cạnh; q11 22/35 và không cutoff 122/181, tách biệt với phép đo graph đầy đủ.

## 7. Benchmark và kiểm tra đối chiếu

Kết quả từ [benchmark](out/benchmark.md); accuracy là **trung bình score 0/0,5/1**, không phải tỷ lệ câu hoàn toàn đúng. Mỗi nhóm đủ dữ liệu có 25 câu; graph/hybrid thiếu dữ liệu, không dùng để xếp hạng chung. Năm lần lỗi quota được giữ riêng, không tính thành lỗi chất lượng, và sẽ chạy lại từ checkpoint.

| system | n | accuracy | page recall | latency s | calls/q | token vào/ra mỗi câu |
|---|---:|---:|---:|---:|---:|---:|
| closed_book | 25 | 28% | 0% | 2,36 | 1,0 | 41/80 |
| flat | 25 | 96% | 93% | 2,90 | 1,0 | 1.057/65 |
| agentic | 25 | 96% | 92% | 6,24 | 2,2 | 2.067/104 |
| wiki | 25 | 58% | 94% | 3,21 | 1,0 | 2.002/33 |
| graph | 24 | 83% | 95% | 4,65 | 1,0 | 2.628/49 |
| hybrid | 1 | 100% | 100% | 6,00 | 1,0 | 1.765/35 |

Trong bốn nhóm đủ 25 câu, flat/agentic cùng đạt 100% ở single_hop, multi_hop, cross_component, unanswerable và 75% ở aggregation. Wiki chỉ vượt ở conflict: 100% so với 50% (q11); ở aggregation là 0%. q07 flat bỏ betweenness dù có gold, cho thấy page recall không đo đủ các ý trong trang. q11 flat chỉ khẳng định cần PDFKit, không nêu phát biểu “không dependency”; recall 1 vẫn chưa giải thích được accuracy.

**Kiểm tra 5 câu do trợ lý đối chiếu trực tiếp, không chạy thêm judge:**

| Câu | Điểm hiện có | Đồng ý? | Bằng chứng |
|---|---:|---|---|
| q01 | 1 | Có | Đúng `GraphNexus.webGLSupport()` trong [WebGL](data/raw/graph-nexus-integrations-webgl.md). |
| q07 | 0,5 | Có | Đúng PageRank/eigencentrality nhưng thiếu betweenness `directed:true`, có trong [Centrality](data/raw/graph-nexus-features-graph-centrality.md). |
| q11 | 0,5 | Có | Chọn PDFKit, bỏ nguồn PDF Export nói không dependency; chưa giải quyết mâu thuẫn. |
| q24 | 1 | Có | Từ chối báo giá; đáp án tham chiếu và tìm corpus không cung cấp giá license/seat. Các số tiền thấy trong ví dụ là nhãn giao dịch, không phải giá SDK. |
| q25 | 1 | Có | Từ chối phù hợp: không tìm thấy Svelte trong corpus và không có guide Svelte trong danh mục. |

Đồng ý **5/5**, nhưng mẫu nhỏ và chọn có chủ đích, không suy ra judge đúng 100%. q24/q25 được code chấm bằng shortcut từ chối, không phải lời gọi LLM-as-judge. Generator và judge cùng model có thể cùng bỏ sót hoặc ưu ái lối diễn đạt; cần đánh giá độc lập lớn hơn.

**Hòa vốn:** `N = I/(Cf−Cn)`, chỉ hữu hạn khi `Cf>Cn`. Chi phí ghi nhận đều 0 USD do cấu hình Free Tier; không xác định N từ 0/0. Minh họa thuần giả định **1 USD/triệu token cho cả vào/ra**, không phải giá Gemini: Iwiki=0,224232 USD, Igraph=0,174707; Cf=0,00112208 USD/câu; Cwiki=0,00203552; Cgraph=0,002677 (n=24). Cn>Cf nên không có hòa vốn tiết kiệm tiền theo giả định này. Giá thật với hai mức vào/ra khác nhau phải tính lại; chất lượng được cải thiện có thể vẫn là lý do đầu tư.

Giới hạn: 25 câu, một lần chạy/model; graph/hybrid chưa đủ; retry 429 làm latency biến động; cache replay thời gian gốc; giá 0 không phải hóa đơn xác nhận; chưa có trace follow_links và chưa chấm câu trả lời ablation. Không tuyên bố hoàn tất 150 trường hợp hay đạt bonus.

## 8. Khuyến nghị và tái lập

Với corpus SDK này, ưu tiên **heading BM25 + flat RAG** làm mốc: mean score 96%, ngang agentic nhưng ít call/token và latency thấp hơn trong lượt chạy. Dùng wiki có đánh dấu conflict như nguồn bổ sung cho các câu mâu thuẫn; chưa thay flat bằng wiki vì score chung chỉ 58%. Chưa chọn graph/hybrid làm mặc định khi thiếu dữ liệu và graph q17/q18 vẫn thất bại. Sau khi quota được cấp lại cần chạy nốt 25 trường hợp, đánh giá ablation và cập nhật kết luận.

`python -m tools.analyze` tái lập offline; `python -m pytest -q` đạt 20 passed. Giữ key trong `.env`, không commit. Index đã dựng; dùng cùng môi trường/model chạy `python -m kb.benchmark` rồi `python -m kb.benchmark --report` để tiếp tục. Không sửa tests hoặc `data/questions.json`.
