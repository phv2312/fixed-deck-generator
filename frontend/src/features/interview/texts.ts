/** User-facing text of the interview feature. Each string lives here. */
export const INTERVIEW_TEXTS = {
  question: {
    heading: "Trợ lý có một câu hỏi",
    other: "Khác",
    answer: "Câu trả lời của bạn",
    send: "Gửi câu trả lời",
    pickOne: "Chọn một đáp án để tiếp tục.",
    pickMany: "Chọn một hoặc nhiều đáp án để tiếp tục.",
    typeAnswer: "Nhập câu trả lời để tiếp tục.",
    waiting: "Trợ lý đang làm việc. Bạn trả lời được khi nó xong.",
  },
  working: { title: "Trợ lý đang làm việc" },
  start: {
    title: "Slide đầu tiên bắt đầu từ lời kể của bạn",
    hint: "Bộ slide sẽ hiện ở đây. Hãy mô tả chủ đề và người xem trong khung chat, trợ lý sẽ hỏi thêm phần còn thiếu.",
  },
  plan: {
    heading: "Xem lại kế hoạch",
    summary: (count: number): string => `Đã lên kế hoạch ${count} slide.`,
    metaHeading: "Những gì trợ lý đã biết",
    slidesHeading: "Các slide",
    theme: "Giao diện",
    noSummary: "Chưa có tóm tắt.",
    missing: (items: string[]): string => `Còn thiếu: ${items.join(", ")}.`,
    approve: "Duyệt kế hoạch",
    approving: "Đang duyệt kế hoạch",
    requestChanges: "Yêu cầu chỉnh sửa",
    cancelChanges: "Hủy chỉnh sửa",
    changesLabel: "Cần chỉnh sửa gì?",
    sendChanges: "Gửi chỉnh sửa",
    approved: "Đã duyệt kế hoạch",
    waiting: "Trợ lý đang làm việc. Bạn trả lời được khi nó xong.",
  },
  build: {
    label: "Các slide của bộ slide",
    status: { built: "Đã tạo", waiting: "Đang chờ" },
  },
} as const;
