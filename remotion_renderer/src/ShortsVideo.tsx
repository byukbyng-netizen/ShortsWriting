import React from "react";
import { Audio, staticFile, interpolate } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { SceneComponent } from "./SceneComponent";
import { getSceneFrames, getSafeFadeFrames, TRANSITION_FRAMES } from "./timing";

export interface SubtitleChunk {
  start: number;
  end: number;
  text: string;
}

export interface SceneData {
  scene_id: number;
  topic?: string;
  caption?: string;
  narration?: string;
  image_file: string;
  audio_file: string;
  complex_photo: string;
  subtitle_chunks: SubtitleChunk[];
}

export interface VideoProps {
  header_title: string;
  template?: "report" | "growth";
  scenes: SceneData[];
}

export const ShortsVideo: React.FC<VideoProps> = ({ header_title, template = "report", scenes }) => {
  // props 없이 Studio에서 열었을 때 빈 화면 대신 안내를 표시
  if (!scenes || scenes.length === 0) {
    return (
      <div className="canvas empty-state">
        <div className="empty-title">시나리오 데이터가 없습니다</div>
        <div className="empty-desc">
          python -m src.main --folder &lt;리포트 폴더&gt; 로 영상을 생성하거나,
          <br />
          --props=assets/temp/input_bundle.json 을 지정해 실행하세요.
        </div>
      </div>
    );
  }

  // TransitionSeries는 자식 타입을 직접 검사하므로 Fragment로 감싸지 않고
  // 평탄한 배열로 [씬, 전환, 씬, 전환, ...] 순서를 만들어 넘긴다.
  const children: React.ReactNode[] = [];

  scenes.forEach((scene, index) => {
    if (index > 0) {
      children.push(
        <TransitionSeries.Transition
          key={`transition-${scene.scene_id}`}
          // shouldFadeOutExitingScene 없이는 이전 씬이 불투명하게 위에 남아
          // 새 씬이 밑에서 페이드인해도 가려져 결국 하드컷으로 보인다.
          presentation={fade({ shouldFadeOutExitingScene: true })}
          timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })}
        />
      );
    }

    const { audioFrames, durationInFrames } = getSceneFrames(scene);
    const audioFade = getSafeFadeFrames(audioFrames);

    children.push(
      <TransitionSeries.Sequence
        key={`scene-${scene.scene_id}`}
        durationInFrames={durationInFrames}
      >
        <SceneComponent
          scene={scene}
          header_title={header_title}
          template={template}
          isLastScene={index === scenes.length - 1}
          durationInFrames={durationInFrames}
        />
        <Audio
          src={staticFile(scene.audio_file)}
          volume={
            audioFade < 1
              ? 1
              : (f) =>
                  interpolate(
                    f,
                    [0, audioFade, audioFrames - audioFade, audioFrames],
                    [0, 1, 1, 0],
                    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                  )
          }
        />
      </TransitionSeries.Sequence>
    );
  });

  return (
    <div className="canvas">
      <TransitionSeries>{children}</TransitionSeries>
    </div>
  );
};
