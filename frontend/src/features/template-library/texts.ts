import { ApiError, errorText } from "@/shared/api";

/** User-facing text of the template library. Each string lives here. */
export const LIBRARY_TEXTS = {
  title: "Thêm slide",
  search: "Tìm mẫu",
  families: "Nhóm mẫu",
  allFamilies: "Tất cả",
  familyNames: {
    analytics: "Phân tích", body: "Văn bản và bảng", decisions: "Quyết định", diagram: "Sơ đồ",
    layout: "Bố cục", pictures: "Hình ảnh", programme: "Chương trình",
  } as Readonly<Record<string, string>>,
  list: "Mẫu",
  empty: { title: "Không có mẫu phù hợp", hint: "Hãy tìm từ khác, hoặc chọn nhóm mẫu khác." },
  pick: "Chọn một mẫu để xem nó dùng làm gì.",
  placeholder: "Slide có sẵn nội dung mẫu. Hãy thay nội dung sau khi thêm slide.",
  add: "Thêm slide",
  adding: "Đang thêm slide",
  errors: {
    TurnInProgressError: "Trợ lý đang làm việc trên bộ slide này. Hãy thêm slide khi nó xong.",
    StaleDeckRevisionError: "Bộ slide đã thay đổi ở nơi khác và đã được tải lại. Hãy thêm slide lại.",
    DeckNotReadyError: "Bộ slide chưa được tạo xong. Hãy thêm slide khi quá trình tạo kết thúc.",
    SlideNotFoundError: "Slide trước vị trí này không còn nữa. Hãy đóng cửa sổ này và thử lại.",
  } as Readonly<Record<string, string>>,
} as const;

export function addErrorText(error: unknown): string {
  const own = error instanceof ApiError ? LIBRARY_TEXTS.errors[error.code] : undefined;
  return own ?? errorText(error);
}
