import React from "react";
import { Audio, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { getSafeFadeFrames, getSceneFrames, TRANSITION_FRAMES } from "./timing";

export interface RegionalTop5Rank {
  rank: number;
  complex_name: string;
  primary_value: string;
  detail: string;
}

export interface RegionalTop5Scene {
  scene_id: number;
  kind: "intro" | "rank_pair" | "top_one" | "board" | "outro" | "ranking_board" | "rank_detail" | "ranking_board_outro";
  rank?: number;
  background_image_file?: string;
  isOutro?: boolean;
  rankings: RegionalTop5Rank[];
  narration: string;
  audio_file: string;
  subtitle_chunks: { start: number; end: number; text: string }[];
}

export interface RegionalTop5Props {
  template: "regional_top5";
  content_type: "regional_top5";
  header: string;
  title_line1: string;
  title_line2: string;
  region: string;
  week: string;
  rank_metric: string;
  metric_label: string;
  period_label: string;
  window_days: number;
  rankings: RegionalTop5Rank[];
  scenes: RegionalTop5Scene[];
}


const RankCard: React.FC<{ row: RegionalTop5Rank; featured?: boolean }> = ({ row, featured = false }) => (
  <div className={`top5-rank-card ${featured ? "top5-rank-featured" : ""}`}>
    <div className="top5-rank-number">{row.rank}</div>
    <div className="top5-rank-content">
      <div className="top5-complex-name">{row.complex_name}</div>
      <div className="top5-primary-value">{row.primary_value}</div>
      <div className="top5-detail">{row.detail}</div>
    </div>
  </div>
);

const RankingBoard: React.FC<{ rankings: RegionalTop5Rank[] }> = ({ rankings }) => (
  <div className="top5-board">
    {rankings.map((row) => (
      <div className={`top5-board-row ${row.rank === 1 ? "top5-board-first" : ""}`} key={row.rank}>
        <span>{row.rank}</span><b>{row.complex_name}</b><strong>{row.primary_value}</strong>
      </div>
    ))}
  </div>
);

const SatelliteRankDetail: React.FC<{ scene: RegionalTop5Scene; props: RegionalTop5Props }> = ({ scene, props }) => {
  const row = scene.rankings[0];
  return (
    <div className="top5-satellite-scene">
      {scene.background_image_file && <Img src={staticFile(scene.background_image_file)} className="top5-satellite-bg" alt="" />}
      <div className="top5-satellite-overlay" />
      <div className="top5-satellite-topbar">
        <span className="top5-series">{props.title_line1}</span>
        <span className="top5-week">{props.title_line2} · {props.week}</span>
      </div>
      <div className="top5-satellite-card">
        <div className="top5-satellite-rank">{row.rank}<small>위</small></div>
        <div className="top5-satellite-name">{row.complex_name}</div>
        <div className="top5-satellite-value">{row.primary_value}</div>
        <div className="top5-satellite-detail">{row.detail}</div>
      </div>
    </div>
  );
};

const Top5Frame: React.FC<{ scene: RegionalTop5Scene; props: RegionalTop5Props; isLast: boolean }> = ({ scene, props, isLast }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = getSceneFrames(scene as any);
  const reveal = interpolate(frame, [0, Math.min(18, durationInFrames)], [0.94, 1], { extrapolateRight: "clamp" });
  const subtitle = scene.narration;
  const top = props.rankings[0];

  if (scene.kind === "rank_detail") {
    return (
      <div className="top5-scene">
        <SatelliteRankDetail scene={scene} props={props} />
        <div className="top5-subtitle">{subtitle && <span>{subtitle}</span>}</div>
      </div>
    );
  }

  return (
    <div className="top5-scene">
      <div className="top5-grid" />
      <div className="top5-topbar">
        <span className="top5-series">{props.title_line1}</span>
        <span className="top5-week">{props.week}</span>
      </div>
      <div className="top5-heading">
        <div className="top5-region">{props.title_line1}</div>
        <div className="top5-title">{props.title_line2}</div>
        <div className="top5-period">{props.period_label} · {props.metric_label} 기준</div>
      </div>
      <div className="top5-stage" style={{ transform: `scale(${reveal})` }}>
        {scene.kind === "intro" && (
          <div className="top5-intro">
            <div className="top5-intro-label">이번 순위의 1위</div>
            <div className="top5-intro-number">#1</div>
            <div className="top5-intro-name">{top.complex_name}</div>
            <div className="top5-intro-value">{top.primary_value}</div>
            <div className="top5-intro-note">5위부터 1위까지, 지역 거래 흐름을 확인하세요</div>
          </div>
        )}
        {scene.kind === "rank_pair" && <div className="top5-pair">{scene.rankings.map((row) => <RankCard key={row.rank} row={row} />)}</div>}
        {scene.kind === "top_one" && <div className="top5-one"><div className="top5-one-label">이번 주 1위</div><RankCard row={scene.rankings[0]} featured /></div>}
        {scene.kind === "board" && <RankingBoard rankings={props.rankings} />}
        {(scene.kind === "ranking_board" || scene.kind === "ranking_board_outro") && <RankingBoard rankings={scene.rankings} />}
        {scene.kind === "outro" && <div className="top5-outro"><div>다음 주, 보고 싶은</div><strong>지역은 어디인가요?</strong></div>}
      </div>
      <div className="top5-subtitle">{subtitle && <span>{subtitle}</span>}</div>
      {isLast && scene.kind !== "outro" && <div className="top5-cta">다음 주, 보고 싶은 지역은? <b>댓글로 남겨주세요.</b></div>}
    </div>
  );
};

export const RegionalTop5Video: React.FC<RegionalTop5Props> = (props) => {
  const children: React.ReactNode[] = [];
  props.scenes.forEach((scene, index) => {
    if (index > 0) children.push(<TransitionSeries.Transition key={`transition-${scene.scene_id}`} presentation={fade({ shouldFadeOutExitingScene: true })} timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })} />);
    const { audioFrames, durationInFrames } = getSceneFrames(scene as any);
    const fadeFrames = getSafeFadeFrames(audioFrames);
    children.push(<TransitionSeries.Sequence key={scene.scene_id} durationInFrames={durationInFrames}><Top5Frame scene={scene} props={props} isLast={index === props.scenes.length - 1} /><Audio src={staticFile(scene.audio_file)} volume={fadeFrames < 1 ? 1 : (frame) => interpolate(frame, [0, fadeFrames, audioFrames - fadeFrames, audioFrames], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} /></TransitionSeries.Sequence>);
  });
  return <div className="canvas top5-canvas"><TransitionSeries>{children}</TransitionSeries></div>;
};
