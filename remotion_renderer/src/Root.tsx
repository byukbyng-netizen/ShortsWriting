import React from "react";
import { Composition } from "remotion";
import { ShortsVideo } from "./ShortsVideo";
import { RegionalTop5Video } from "./RegionalTop5Video";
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
        calculateMetadata={({ props }) => ({
          durationInFrames: getTotalFrames((props?.scenes ?? []) as any),
        })}
        defaultProps={{
          header_title: "아파트 단지명 | 평형 | 실거래가",
          template: "report",
          scenes: [],
        } as any}
      />
      <Composition
        id="RegionalTop5Video"
        component={RegionalTop5Video}
        fps={FPS}
        width={1080}
        height={1920}
        calculateMetadata={({ props }) => ({
          durationInFrames: getTotalFrames((props?.scenes ?? []) as any),
        })}
        defaultProps={{
          template: "regional_top5",
          content_type: "regional_top5",
          header: "지역별 TOP5",
          title_line1: "강남·용인·수원·동탄 통합",
          title_line2: "이번 주 전세 보증금 강세 Top5",
          region: "지역",
          week: "2026-W00",
          rank_metric: "transaction_amount",
          metric_label: "거래금액",
          period_label: "집계 기간",
          window_days: 7,
          rankings: [],
          scenes: [],
        } as any}
      />
    </>
  );
};
