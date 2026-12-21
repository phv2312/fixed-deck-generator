/** User-facing text of the memory feature. Each string lives here. */
export const MEMORY_TEXTS = {
  open: "Ghi nhớ",
  title: "Quy tắc và kiến thức của bộ slide",
  directives: {
    label: "Quy tắc cho mọi slide, mỗi dòng một quy tắc",
    hint: "Áp dụng cho các slide viết sau này. Slide đã viết không bị viết lại.",
    save: "Lưu quy tắc",
  },
  knowledge: {
    title: "Kiến thức",
    hint: "Trợ lý tra cứu khi cần. Mỗi mục phải có nguồn.",
    text: "Nội dung",
    source: "Nguồn",
    add: "Thêm",
    remove: (source: string): string => `Xóa mục từ ${source}`,
    empty: "Chưa có mục nào.",
  },
  close: "Đóng",
} as const;
