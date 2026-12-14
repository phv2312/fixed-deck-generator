# Tính năng học từ Genspark AI Slides

Tài liệu này liệt kê các tính năng của Genspark AI Slides có thể làm app hấp dẫn hơn. Mỗi tính năng có mô tả, use-case, tiêu chí hoàn thành, và trạng thái hiện tại của app.

Nguồn tham khảo: phiên Genspark làm deck "Consistent Hashing" 11 slides, xem lại ngày 2026-12-10.

## Tóm tắt

Thứ tự ưu tiên đề xuất: P0 làm trước, P2 làm sau. Effort tính theo quy mô: S là dưới 1 ngày, M là 2–4 ngày, L là 1 tuần trở lên.

| # | Tính năng | Ưu tiên | Effort | Có sẵn gì |
|---|---|---|---|---|
| F1 | Agent kể lại việc đang làm | P0 | S | Sự kiện `status` trong SSE |
| F2 | Slide hiện dần khi build | P0 | L | `deck_progress`, checklist build |
| F3 | Thẻ định hướng thiết kế | P1 | M | `Theme` model |
| F4 | Tự kiểm tra và tự sửa lỗi layout | P0 | M | `DeckChecker` ở backend |
| F5 | Thanh AI action trên slide | P1 | M | Endpoint AI edit cho slide |
| F6 | Speaker notes | P1 | M | Chưa có |
| F7 | Chế độ trình chiếu | P1 | S | Endpoint HTML từng slide |
| F8 | Export PDF và PPTX | P0 | L | Chưa có |
| F9 | Lịch sử và điểm lưu | P2 | M | Chưa có |
| F10 | Tin nhắn tổng kết cuối và gợi ý bước tiếp | P1 | S | Sự kiện `deck_ready` |
| F11 | Câu hỏi dạng thẻ lựa chọn | P1 | S | Sự kiện `question` |
| F12 | Đổi số slide của cả deck | P2 | M | Plan có thể sửa |

---

## F1. Agent kể lại việc đang làm

**Genspark làm gì.** Giữa các lần gọi tool, agent viết 1 câu ngắn cho người dùng. Ví dụ: "Five slides are in; writing the remaining six now." Mỗi tool có 1 nhãn dễ hiểu, như "Writing cover slide", không phải tên hàm.

**Mô tả.** Mỗi lần gọi tool có 1 nhãn bằng ngôn ngữ thường. Agent phát 1 câu trạng thái sau mỗi bước quan trọng. Câu này nằm trong luồng chat, và các bước chi tiết nằm trong khối "Thinking process" thu gọn.

**Use-cases.**
- Người dùng chờ 1–2 phút khi deck đang build. Họ đọc được agent đang làm gì, nên không nghĩ app bị treo.
- Người dùng muốn biết vì sao agent chọn 11 slides. Họ mở khối thu gọn và đọc lý do.

**Tiêu chí hoàn thành.**
- Không có khoảng im lặng nào dài quá 10 giây khi agent chạy.
- Tên tool thô, ví dụ `generate_deck`, không hiện trong UI.

**App hiện tại.** Đã có sự kiện `status` và hàm `toolLabel()`. Còn thiếu: prompt yêu cầu agent kể lại, và nhãn tool riêng cho từng tool.

## F2. Slide hiện dần khi build

**Genspark làm gì.** Từng slide xuất hiện trong danh sách bên trái ngay khi viết xong. Ô xem trước ở giữa có nhãn "Agent is working…".

**Mô tả.** Khi build, mỗi slide được lưu và hiển thị ngay khi xong, không chờ cả deck. Slide chưa xong hiện ô xám có tên slide từ plan. Người dùng có thể bấm xem slide đã xong khi các slide khác vẫn đang build.

**Use-cases.**
- Người dùng thấy slide bìa sau vài giây và biết ngay phong cách có hợp không. Nếu không hợp, họ dừng sớm và không tốn thời gian chờ.
- Deck 16 slides có 1 slide lỗi. Người dùng vẫn có 15 slide tốt, và slide lỗi được đánh dấu rõ.

**Tiêu chí hoàn thành.**
- Slide đầu tiên hiện trong vòng 15 giây sau khi bắt đầu build.
- Tải lại trang giữa chừng không mất các slide đã xong.
- Slide lỗi có dấu lỗi, không có dấu ✓.

**App hiện tại.** `DeckGenerator` chỉ commit deck khi mọi slide xong. Cần lưu từng slide, hoặc thêm endpoint render slide chưa commit. Việc này cũng sửa 2 lỗi đang có: slide lỗi vẫn hiện ✓, và mất tiến độ khi tải lại trang.

## F3. Thẻ định hướng thiết kế

**Genspark làm gì.** Trước khi build, agent nói rõ hướng thiết kế:
- Bảng màu, kèm lý do: "terminal meets editorial", và tránh xanh dương mặc định của AI.
- Font chữ cho tiêu đề, thân bài, và metadata.
- Màu cố định cho từng khái niệm, dùng chung cho mọi sơ đồ.
- Cấu trúc câu chuyện của deck.

**Mô tả.** Trước khi build, app hiện 1 thẻ gồm các mẫu màu, mẫu font, và 1 câu lý do. Người dùng có thể chấp nhận, đổi sang theme khác, hoặc nhắn "tối hơn" hay "dùng màu công ty".

**Use-cases.**
- Người dùng làm deck cho công ty, nên muốn dùng màu thương hiệu trước khi agent build 16 slides.
- Người dùng thấy deck có chủ ý thiết kế, không phải template chung chung. Đây là cảm giác "wow" chính của Genspark.

**Tiêu chí hoàn thành.**
- Thẻ hiện trước bước build và ghi lại theme đã chọn.
- Đổi theme sau khi build sẽ áp lên mọi slide, không cần build lại nội dung.

**App hiện tại.** Đã có model `Theme`. Còn thiếu: agent chọn theme có lý do, và thẻ hiển thị trong chat.

## F4. Tự kiểm tra và tự sửa lỗi layout

**Genspark làm gì.** Sau khi build, agent chạy bước "Check slide layout" và tìm lỗi, ví dụ nhãn quá mờ hoặc nhãn đè lên đường cong. Agent sửa lỗi, rồi kiểm tra lại. Trong editor có tab "Verify" và các nút "Verify content" và "Fix Layout".

**Mô tả.** Có 2 phần:
- Sau khi build, agent tự chạy `DeckChecker` và sửa các lỗi mức `error`. Chat hiện "Đã sửa 2 lỗi layout".
- Editor có tab "Kiểm tra", liệt kê lỗi theo slide. Mỗi lỗi có nút "Sửa bằng AI".

**Use-cases.**
- Chữ tràn khỏi khung ở slide 7. Agent tự phát hiện và sửa, nên người dùng không bao giờ thấy lỗi đó.
- Người dùng tự sửa nội dung và làm chữ tràn. Tab Kiểm tra báo ngay lỗi kèm gợi ý.
- Số liệu trên slide khác với plan. Checker đánh dấu, và người dùng biết cần xem lại.

**Tiêu chí hoàn thành.**
- Deck giao cho người dùng không còn lỗi mức `error`, hoặc có ghi chú vì sao còn.
- Tab Kiểm tra cập nhật sau mỗi lần sửa slide.

**App hiện tại.** `DeckChecker` đã kiểm tra tràn chữ, vượt khung, và số liệu lệch plan. Còn thiếu: vòng lặp tự sửa và UI.

## F5. Thanh AI action trên slide

**Genspark làm gì.** Bấm vào slide sẽ hiện thanh công cụ nổi gồm Select, Draw, Edit, Verify content, Fix Layout, và Polish Content.

**Mô tả.** Bấm vào slide hiện 1 thanh nhỏ với 3–4 hành động 1 chạm:
- **Làm gọn**: rút ngắn chữ.
- **Sửa layout**: chạy F4 cho riêng slide này.
- **Trau chuốt**: viết lại cho hay hơn.
- **Hỏi AI…**: mở chat với slide này đã được tham chiếu sẵn.

**Use-cases.**
- Slide có quá nhiều chữ. Người dùng bấm "Làm gọn" thay vì phải gõ prompt.
- Người dùng muốn đổi riêng 1 slide. Họ bấm "Hỏi AI…", và chat đã gắn sẵn slide đó.

**Tiêu chí hoàn thành.**
- Mỗi action là 1 lần bấm, có spinner trên slide, và có thể hoàn tác.
- Action bị khóa khi agent đang chạy, giống trạng thái khóa của editor.

**App hiện tại.** Đã có endpoint AI edit cho slide (`DeckDocs.AI_EDIT`). Chủ yếu là việc frontend và các prompt cài sẵn.

## F6. Speaker notes

**Genspark làm gì.** Dưới slide có tab "Notes" với nút "Add notes". Lời gợi ý cuối phiên cũng đề xuất "Add speaker notes to any slide".

**Mô tả.** Mỗi slide có 1 trường ghi chú cho người thuyết trình. AI có thể viết ghi chú cho 1 slide hoặc cả deck. Người dùng sửa ghi chú trực tiếp. Ghi chú hiện trong chế độ trình chiếu (F7) và đi theo file khi export PPTX (F8).

**Use-cases.**
- Người dùng phải thuyết trình ngày mai. Họ bấm "Viết ghi chú cho cả deck" và có ngay kịch bản nói.
- Giảng viên dùng deck để dạy, và cần ghi chú chi tiết hơn chữ trên slide.

**Tiêu chí hoàn thành.**
- Ghi chú được lưu theo slide và giữ lại khi đổi thứ tự hoặc nhân bản slide.
- AI viết ghi chú dựa trên nội dung slide và plan, không bịa số liệu.

**App hiện tại.** Model `Slide` chưa có trường notes. Cần thêm trường, migration, API, và UI.

## F7. Chế độ trình chiếu

**Genspark làm gì.** Có nút "Present" ở thanh trên của editor.

**Mô tả.** Toàn màn hình, chuyển slide bằng phím mũi tên, phím Esc để thoát. Có tùy chọn màn hình người trình bày: slide hiện tại, slide tiếp theo, ghi chú, và đồng hồ.

**Use-cases.**
- Người dùng trình bày thẳng từ app, không cần export.
- Người dùng xem lại cả deck như khán giả trước khi gửi đi.

**Tiêu chí hoàn thành.**
- Slide hiển thị đúng tỉ lệ 16:9 trên mọi màn hình.
- Chuyển slide không bị nháy trắng.

**App hiện tại.** Đã có endpoint HTML cho từng slide. Đây chủ yếu là việc frontend, nên effort nhỏ.

## F8. Export PDF và PPTX

**Genspark làm gì.** Hộp thoại Export cho chọn PDF, PPTX, hoặc Google Slides. Người dùng chọn tất cả trang hoặc một khoảng trang.

**Mô tả.** Export cả deck hoặc một khoảng slide:
- **PDF** giữ nguyên hình ảnh slide.
- **PPTX** cho phép người dùng sửa tiếp trong PowerPoint hoặc Keynote, và có ghi chú từ F6.

**Use-cases.**
- Người dùng phải nộp file cho sếp hoặc khách hàng. Đây là lý do số 1 người dùng quay lại app.
- Người dùng muốn chỉnh chi tiết nhỏ trong PowerPoint, việc mà app chưa hỗ trợ.

**Tiêu chí hoàn thành.**
- File PDF giống bản xem trước.
- File PPTX mở được trong PowerPoint, chữ vẫn sửa được, và không bị chuyển thành ảnh.

**App hiện tại.** Chưa có. Export PDF có thể dùng renderer HTML hiện có. PPTX cần map các element (Text, Shape, Table, Chart, Image) sang định dạng PPTX, nên effort lớn.

## F9. Lịch sử và điểm lưu

**Genspark làm gì.** Panel "History" có nút "Create save point", với mô tả "Saves every page as it is now · No credits used".

**Mô tả.** App tự lưu 1 phiên bản trước mỗi lần agent sửa deck. Người dùng cũng có thể tự tạo điểm lưu có tên. Từ panel, người dùng xem lại và khôi phục bất kỳ phiên bản nào.

**Use-cases.**
- Agent sửa hỏng 5 slides. Người dùng khôi phục bản trước đó chỉ bằng 1 lần bấm.
- Người dùng muốn thử 1 hướng thiết kế khác mà không sợ mất bản cũ.

**Tiêu chí hoàn thành.**
- Mỗi lần agent sửa deck đều có 1 phiên bản để quay lại.
- Khôi phục không làm mất bản hiện tại, vì bản hiện tại trở thành 1 phiên bản.

**App hiện tại.** Chưa có. Cần bảng phiên bản deck, API, và panel trong editor.

## F10. Tin nhắn tổng kết cuối và gợi ý bước tiếp

**Genspark làm gì.** Khi xong, agent gửi danh sách 11 slides, mỗi slide 1 dòng ý chính. Tin nhắn kèm nguồn tham khảo và 3 gợi ý bước tiếp, ví dụ "Add speaker notes" hoặc "Swap in your own branding".

**Mô tả.** Sau `deck_ready`, chat hiện:
- Mục lục deck: số, tên, và 1 dòng ý chính của từng slide. Bấm vào 1 dòng sẽ nhảy tới slide đó.
- Số slide build được, số lỗi, và cảnh báo.
- 2–3 nút gợi ý. Bấm vào 1 nút sẽ gửi prompt tương ứng.

**Use-cases.**
- Người dùng nắm cả deck mà không phải lướt từng slide.
- Người dùng chưa biết làm gì tiếp. Các nút gợi ý dẫn tới F5, F6, F7, và F8, nên tăng mức dùng tính năng.

**Tiêu chí hoàn thành.**
- Tổng kết luôn khớp với deck thật, không liệt kê slide bị lỗi như slide tốt.
- Nút gợi ý tự ẩn sau khi người dùng gửi tin nhắn mới.

**App hiện tại.** `deck_ready` đã có `built`, `failed`, và `warnings`. Còn thiếu: phần render trong chat và prompt gợi ý.

## F11. Câu hỏi dạng thẻ lựa chọn

**Genspark làm gì.** Agent hỏi "Which skill or file should I add?" kèm 4 lựa chọn, ô "Other", nút "Skip", và nút "Next". Thẻ có thanh tiến độ phần trăm.

**Mô tả.** Câu hỏi phỏng vấn hiện thành thẻ có:
- Các lựa chọn bấm được, kèm ô "Khác".
- Nút "Bỏ qua", để agent tự quyết.
- Thanh tiến độ, ví dụ "Câu 2/5".

**Use-cases.**
- Người dùng trên điện thoại trả lời bằng 1 lần chạm, không phải gõ.
- Người dùng không chắc câu trả lời. Họ bấm "Bỏ qua", và agent dùng giá trị mặc định hợp lý.

**Tiêu chí hoàn thành.**
- Mọi câu hỏi có lựa chọn đều hiện thành thẻ.
- Bấm "Bỏ qua" gửi 1 câu trả lời rõ ràng cho agent, không để trống.

**App hiện tại.** Đã có sự kiện `question` và panel câu hỏi. Cần thêm nút "Bỏ qua", thanh tiến độ, và thống nhất kiểu thẻ.

## F12. Đổi số slide của cả deck

**Genspark làm gì.** Người dùng nhắn "rút gọn lại còn 8 slides". Đây là yêu cầu cấp deck rất tự nhiên, nhưng lần này không thực hiện được vì hết credit.

**Mô tả.** Người dùng có thể yêu cầu "rút còn N slides" hoặc "mở rộng thành N slides". Agent đề xuất plan mới: gộp hoặc bỏ slide nào, và vì sao. Agent chỉ build lại các slide bị đổi.

**Use-cases.**
- Người dùng chỉ có 5 phút thuyết trình, nên cần rút deck 16 slides còn 8 slides.
- Người dùng cần bản dài hơn để làm tài liệu đọc.

**Tiêu chí hoàn thành.**
- Agent hiện plan mới để người dùng duyệt trước khi build.
- Các slide không đổi được giữ nguyên, kể cả các chỉnh sửa tay của người dùng.

**App hiện tại.** Plan đã sửa được và đã có slide ops. Cần thêm tool cấp deck cho agent, và bước so sánh plan cũ với plan mới.

---

## Không nên học

- **Toolbar có nút Draw.** Tính năng vẽ tự do không hợp với app sinh deck theo builder cố định.
- **Banner bán hàng trong ô chat**, ví dụ "Why pay for 5 AI subscriptions?". Banner này làm rối ô nhập.
- **Ẩn export sau gói trả phí ngay từ đầu.** Người dùng cần có file trong tay ít nhất 1 lần mới thấy giá trị của app.
