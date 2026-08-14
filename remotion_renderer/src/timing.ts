import { SceneData } from "./ShortsVideo";

export const FPS = 30;

// 오디오가 끝난 뒤 다음 씬으로 넘어가기 전 여유 프레임 (~0.5초)
const TAIL_PADDING_FRAMES = 15;

// 씬 전환 시 오디오가 갑자기 끊기는(클릭/팝) 느낌을 없애기 위한 페이드 인/아웃 길이
export const AUDIO_FADE_FRAMES = 6; // 30fps 기준 약 0.2초

// 씬 간 크로스페이드 길이.
// 나레이션이 겹치지 않도록 반드시 TAIL_PADDING_FRAMES 이하로 유지한다
// (씬 끝 TAIL_PADDING_FRAMES 구간은 오디오가 이미 끝난 무음 구간이라 안전).
export const TRANSITION_FRAMES = Math.min(12, TAIL_PADDING_FRAMES);

/**
 * 씬 하나의 프레임 길이를 계산합니다.
 * Root.tsx(calculateMetadata)와 ShortsVideo.tsx가 반드시 동일한 값을 써야 하므로
 * (어긋나면 영상 뒷부분이 조용히 잘림) 이 함수를 공용으로 사용합니다.
 */
export const getSceneFrames = (scene: SceneData) => {
  const lastChunk = scene.subtitle_chunks[scene.subtitle_chunks.length - 1];
  const durationSeconds = lastChunk ? lastChunk.end : 4.0;
  const audioFrames = Math.ceil(durationSeconds * FPS);

  return {
    audioFrames,
    durationInFrames: Math.max(FPS, audioFrames + TAIL_PADDING_FRAMES),
  };
};

/**
 * 오디오 길이에 맞춰 안전한 페이드 프레임 수를 반환합니다.
 * 오디오가 짧을 때 interpolate 입력 범위가 비단조가 되어 렌더 전체가 실패하는 것을 방지.
 */
export const getSafeFadeFrames = (audioFrames: number) =>
  Math.min(AUDIO_FADE_FRAMES, Math.floor(audioFrames / 2));

/**
 * 크로스페이드 오버랩을 반영한 컴포지션 총 프레임 수.
 * TransitionSeries는 인접 씬을 TRANSITION_FRAMES만큼 겹치므로
 * 단순 합계보다 (씬 수 - 1) × TRANSITION_FRAMES 만큼 짧아진다.
 */
export const getTotalFrames = (scenes: SceneData[]) => {
  if (!scenes || scenes.length === 0) return FPS * 3;
  const sum = scenes.reduce(
    (acc, scene) => acc + getSceneFrames(scene).durationInFrames,
    0
  );
  return Math.max(FPS, sum - TRANSITION_FRAMES * (scenes.length - 1));
};
