/** User-facing text of the pages layer. Each string lives here. */
export const PAGE_TEXTS = {
  backToDecks: "Tất cả bộ slide",
  unknownProject: "Không tìm thấy bộ slide",
  openChat: "Mở khung trò chuyện",
  collapseChat: "Thu gọn khung trò chuyện",
  rightPane: "Không gian làm việc",
  buildDeckMessage: "Kế hoạch đã được duyệt. Hãy tạo bộ slide.",
  deck: {
    approved: { title: "Đã duyệt kế hoạch", hint: "Trợ lý sẽ tạo bộ slide tiếp theo. Theo dõi trong khung trò chuyện." },
    generating: { title: "Đang tạo bộ slide", progress: (built: number, total: number): string => `Đã tạo ${built}/${total} slide` },
    generated: { title: "Bộ slide đã sẵn sàng", hint: "Trình chỉnh sửa slide sẽ có ở bước tiếp theo.", slides: (count: number): string => `Đã tạo ${count} slide.` },
    working: "Đang bắt đầu tạo",
  },
} as const;
