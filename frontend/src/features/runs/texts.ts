/** User-facing text of the runs feature. Each string lives here. */
export const RUN_TEXTS = {
  cancel: "Dừng tạo",
  writing: (count: number): string => `Đang viết ${count} slide. Bạn vẫn sửa được các slide khác.`,
  cancelFailed: "Không dừng được. Hãy thử lại.",
} as const;
