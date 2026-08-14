import { continueRender, delayRender, staticFile } from "remotion";

const waitForFont = delayRender("Loading NanumGothic Bold font");

const nanumGothic = new FontFace(
  "NanumGothic",
  `url(${staticFile("fonts/NanumGothicBold.ttf")})`,
  { weight: "700 900" }
);

nanumGothic
  .load()
  .then((loadedFont) => {
    document.fonts.add(loadedFont);
    continueRender(waitForFont);
  })
  .catch((err) => {
    console.error("NanumGothic 폰트 로드 실패:", err);
    continueRender(waitForFont);
  });
