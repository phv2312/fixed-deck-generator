/** User-facing text of the shared layer. Each string lives here. */
export const SHARED_TEXTS = {
  loading: "Đang tải",
  retry: "Thử lại",
  cancel: "Hủy",
  error: {
    title: "Đã xảy ra lỗi",
    unknown: "Yêu cầu không thành công. Hãy thử lại sau ít phút.",
    network: "Không kết nối được tới máy chủ. Kiểm tra kết nối rồi thử lại.",
    byCode: {
      ProjectNotFoundError: "Bộ slide này không còn tồn tại.",
      TokenBudgetExceededError: "Bộ slide này đã dùng hết ngân sách token. Tăng ngân sách để tiếp tục.",
      TurnInProgressError: "Trợ lý vẫn đang xử lý tin nhắn trước.",
      PlanLockedError: "Kế hoạch đã được duyệt. Hãy yêu cầu chỉnh sửa trong khung trò chuyện.",
      PlanMissingError: "Chưa có kế hoạch để duyệt.",
      PlanIncompleteError: "Kế hoạch chưa đầy đủ. Hãy trả lời các câu hỏi còn lại trước.",
      ToolCallNotFoundError: "Giá trị này không còn khả dụng.",
      ToolFieldNotFoundError: "Giá trị này không còn khả dụng.",
      UploadTooLargeError: "Tệp quá lớn. Hãy dùng ảnh tối đa 10 MB.",
      UnsupportedMediaError: "Không dùng được tệp này. Hãy chọn ảnh PNG, JPEG hoặc WebP.",
      UploadLimitError: "Bộ slide này đã đạt số ảnh tối đa.",
    } as Readonly<Record<string, string>>,
  },
} as const;
