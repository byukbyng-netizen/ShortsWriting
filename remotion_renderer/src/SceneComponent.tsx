import React from "react";
import { Img, interpolate, useCurrentFrame, useVideoConfig, staticFile } from "remotion";
import { SceneData } from "./ShortsVideo";

interface SceneComponentProps {
  scene: SceneData;
  header_title: string;
  durationInFrames: number;
}

export const SceneComponent: React.FC<SceneComponentProps> = ({ 
  scene, 
  header_title, 
  durationInFrames 
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // 1. 2줄 타이틀 텍스트 파싱 및 가격/평형 컬러 강조
  // 예: "성복역롯데캐슬골드타운 | 35평형 | 16.5억" -> ["성복역롯데캐슬골드타운", "35평형", "16.5억"]
  const parts = header_title.split("|").map(p => p.trim());
  const complexName = parts[0] || "아파트 단지";
  const pyeongInfo = parts[1] || "";
  const priceInfo = parts[2] || "";

  // 2. 중앙 3/5 인포그래픽 카드 줌아웃 & 틸트(회전) 모션 계산
  const scale = interpolate(frame, [0, durationInFrames], [1.0, 0.88], {
    extrapolateRight: "clamp",
  });
  const angle = interpolate(frame, [0, durationInFrames], [2.5, 0], {
    extrapolateRight: "clamp",
  });

  const currentTime = frame / fps;

  // 3. 자막 매핑
  const activeSubtitle = scene.subtitle_chunks.find(
    (chunk) => currentTime >= chunk.start && currentTime <= chunk.end
  )?.text || "";

  return (
    <div className="scene-container">
      {/* ================= 상단 1/5 영역 (Black 바탕 & 2줄 컬러 타이틀) ================= */}
      <div className="top-header-area">
        <div className="title-line-1">{complexName}</div>
        <div className="title-line-2">
          <span className="accent-pyeong">{pyeongInfo}</span>
          <span className="divider">∙</span>
          <span className="label">실거래가 </span>
          <span className="accent-price">{priceInfo}</span>
        </div>
      </div>

      {/* ================= 중앙 3/5 영역 (Main Frame & 크롭 블러 배경) ================= */}
      <div className="middle-frame-area">
        {/* 크롭 블러 배경 (중앙 영역 내부에만 렌더링) */}
        {/* 네이티브 <img> 대신 Remotion <Img> 사용:
            이미지 로딩이 끝날 때까지 delayRender로 프레임 캡처를 지연시켜,
            씬 전환 시 이미지가 아직 안 실린 프레임이 찍히는 깜빡임을 방지한다. */}
        <div className="background-wrapper">
          <Img src={staticFile(scene.complex_photo)} className="bg-photo" alt="Background" />
          <div className="bg-overlay" />
        </div>
        {/* 중앙 인포그래픽 이미지 카드 */}
        <div className="center-card-container">
          <Img
            src={staticFile(scene.image_file)}
            className="info-card"
            style={{ transform: `scale(${scale}) rotate(${angle}deg)` }}
            alt="Scene Infographic"
          />
        </div>
      </div>

      {/* ================= 하단 1/5 영역 (Black 바탕 & 동적 자막/CTA) ================= */}
      <div className="bottom-footer-area">
        {/* 동적 자막 디스플레이 */}
        <div className="subtitle-container">
          {activeSubtitle && (
            <span className="subtitle-text">{activeSubtitle}</span>
          )}
        </div>
        {/* 최하단 상시 고정 CTA */}
        <div className="cta-container">
          <span className="cta-highlight">📊 상세 분석 리포트 확인 ➔</span>
          <span className="cta-url">roh-web.com</span>
        </div>
      </div>
    </div>
  );
};
