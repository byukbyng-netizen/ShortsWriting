// 30fps 기준. 0–44프레임(1.5초)은 불투명, 60프레임(2.0초)에 완전히 사라진다.
// 피드가 첫 프레임부터 결론을 보도록 페이드 인은 없다.
// 이 값은 합성 길이에 더해지지 않는다.
export const OPENING_HOOK_HOLD_FRAMES = 45;
export const OPENING_HOOK_FADE_FRAMES = 15;
export const OPENING_HOOK_TOTAL_FRAMES =
  OPENING_HOOK_HOLD_FRAMES + OPENING_HOOK_FADE_FRAMES;

export interface OpeningHookDisplay {
  regionLabel: string;
  priceLabel: string;
  badge: string;
  changeLabel: string;
}

const textOf = (value: unknown): string =>
  typeof value === "string" ? value.trim() : "";

/**
 * 가격을 가장 크게, 그 아래에 신고가 배지 또는 직전 대비 변동을 보여 줄 표시 모델.
 * price_label이 비어 있으면 line을 큰 글씨로 쓴다. 보여줄 글자가 없으면 null.
 */
export const resolveOpeningHookDisplay = (
  hook: unknown
): OpeningHookDisplay | null => {
  if (!hook || typeof hook !== "object" || Array.isArray(hook)) {
    return null;
  }
  const record = hook as Record<string, unknown>;
  const regionLabel = textOf(record.region_label);
  const priceLabel = textOf(record.price_label) || textOf(record.line);
  const badge = textOf(record.badge);
  const changeLabel = textOf(record.change_label);
  if (!regionLabel && !priceLabel && !badge && !changeLabel) {
    return null;
  }
  return { regionLabel, priceLabel, badge, changeLabel };
};

export const openingHookOpacity = (frame: number): number => {
  if (!Number.isFinite(frame) || frame < 0) {
    return 0;
  }
  if (frame < OPENING_HOOK_HOLD_FRAMES) {
    return 1;
  }
  if (frame >= OPENING_HOOK_TOTAL_FRAMES) {
    return 0;
  }
  return (OPENING_HOOK_TOTAL_FRAMES - frame) / OPENING_HOOK_FADE_FRAMES;
};
