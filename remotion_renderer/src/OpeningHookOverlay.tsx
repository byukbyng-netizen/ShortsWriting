import React from "react";
import { OpeningHookDisplay } from "./openingHook";

/**
 * 영상 중앙(자막 영역 밖)에 올리는 결론 카드.
 * opacity는 호출부가 프레임에 맞춰 넘기고, 0이 되면 렌더하지 않는다.
 */
export const OpeningHookOverlay: React.FC<{
  hook: OpeningHookDisplay;
  opacity: number;
}> = ({ hook, opacity }) => {
  return (
    <div className="opening-hook-overlay" style={{ opacity }}>
      <div className="opening-hook-card">
        {hook.regionLabel ? (
          <div className="opening-hook-region">{hook.regionLabel}</div>
        ) : null}
        {hook.priceLabel ? (
          <div className="opening-hook-price">{hook.priceLabel}</div>
        ) : null}
        {hook.badge ? (
          <div className="opening-hook-badge">{hook.badge}</div>
        ) : null}
        {hook.changeLabel ? (
          <div className="opening-hook-change">{hook.changeLabel}</div>
        ) : null}
      </div>
    </div>
  );
};
