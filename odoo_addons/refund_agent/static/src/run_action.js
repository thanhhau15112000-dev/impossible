/**
 * Chạy một hàm của màn hình, đi cùng đường với việc bấm nút: Odoo lưu nội dung
 * đang gõ rồi mới gọi.
 */
export function runAction(env, record, name) {
    return env.onClickViewButton({
        clickParams: { name, type: "object" },
        getResParams: () => ({
            context: record.context,
            evalContext: record.evalContext,
            resModel: record.resModel,
            resId: record.resId,
            resIds: record.resIds,
        }),
    });
}
