/** User-facing text of the deck editor. Each string lives here. */
export const EDITOR_TEXTS = {
  loading: "Đang tải bộ slide",
  empty: { title: "Bộ slide này chưa có slide nào", body: "Hãy duyệt kế hoạch để trợ lý tạo các slide." },
  slides: "Các slide",
  slideActions: (n: number): string => `Thao tác với slide ${n}`,
  addAfter: "Thêm slide phía sau",
  moveUp: "Đưa lên trên",
  moveDown: "Đưa xuống dưới",
  deleteSlide: "Xóa slide",
  deleting: "Đang xóa",
  deleteTitle: (n: number): string => `Xóa slide ${n}?`,
  deleteBody: "Nội dung của slide sẽ bị xóa khỏi bộ slide và kế hoạch, kể cả các chỉnh sửa của bạn. Không thể hoàn tác.",
  deleteFailed: {
    TurnInProgressError: "Trợ lý đang làm việc trên bộ slide này. Hãy xóa slide khi nó xong.",
    StaleDeckRevisionError: "Bộ slide đã thay đổi ở nơi khác và đã được tải lại. Hãy thử lại.",
  } as Readonly<Record<string, string>>,
  slideLabel: (n: number): string => `Slide ${n}`,
  stageLabel: "Trình chỉnh sửa slide",
  stageHint: "Di chuột để xem từng khối. Bấm vào chữ hoặc ô bảng để sửa nội dung, bấm vào khối khác để chọn.",
  bar: {
    undo: "Hoàn tác", redo: "Làm lại", delete: "Xóa khối", duplicate: "Nhân đôi khối",
    askAi: "Sửa bằng AI", assistant: "Trợ lý", table: "Bảng",
    saving: "Đang lưu", saved: "Đã lưu",
    tableOps: {
      addRow: "Thêm hàng", removeRow: "Xóa hàng", addColumn: "Thêm cột", removeColumn: "Xóa cột",
    },
  },
  ai: {
    title: { selection: "Sửa khối đã chọn bằng AI", slide: "Sửa slide bằng AI" },
    field: "Cần thay đổi gì?",
    hint: { selection: "AI chỉ thay đổi khối đã chọn.", slide: "Chưa chọn khối nào, nên AI có thể thay đổi cả slide." },
    submit: "Sửa", cancel: "Hủy", working: "AI đang xử lý. Việc này có thể mất vài giây.",
    failed: "AI không thực hiện được thay đổi này. Hãy diễn đạt cách khác, hoặc tự sửa.",
  },
  add: {
    title: "Thêm slide",
    modes: { blank: "Slide trống", duplicate: "Nhân đôi slide liền trước", ai: "Để AI soạn slide" },
    instruction: "AI cần soạn nội dung gì?",
    submit: "Thêm", working: "Đang thêm slide",
    failed: "Chưa thêm được slide. Hãy thử lại.",
  },
  notice: {
    stale: "Bộ slide đã thay đổi ở nơi khác và đã được tải lại. Hãy sửa lại.",
    busy: "Trợ lý đang làm việc trên bộ slide này. Hãy sửa lại khi nó xong.",
    failed: "Chỉnh sửa chưa được lưu và đã được hoàn lại. Hãy thử lại.",
    invalid: "Slide cần có tiêu đề và dòng kết luận, nên không xóa được khối này. Nếu cần, hãy sửa nội dung của nó.",
  },
} as const;
