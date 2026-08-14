import React from "react";
import { Composition } from "remotion";
import { ShortsVideo } from "./ShortsVideo";
import { FPS, getTotalFrames } from "./timing";
import "./style.css";

export const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="ShortsVideo"
        component={ShortsVideo}
        fps={FPS}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => {
          // 크로스페이드 오버랩까지 반영된 총 길이 (ShortsVideo와 동일한 timing.ts 사용)
          return {
            durationInFrames: getTotalFrames(props?.scenes ?? []),
          };
        }}
        defaultProps={{
          header_title: "아파트 단지명 | 평형 | 실거래가",
          scenes: []
        }}
      />
    </>
  );
};
