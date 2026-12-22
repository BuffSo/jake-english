import { circleFace, laterPictures } from "./faces";

test("Jake's face while his suggestion waits for the learner's pick", () => {
  expect(circleFace("confirm", "listening", true)).toBe("jake");
});

test("Ryan's listening face when Ryan asks or waits for the situation", () => {
  expect(circleFace("describe", "jake", true)).toBe("listening");
  expect(circleFace("topic", "jake", true)).toBe("listening");
  expect(circleFace("how", "listening", true)).toBe("listening");
  expect(circleFace("askRecommend", "listening", true)).toBe("listening");
});

test("Ryan stays when Jake's picture is missing or failed to load", () => {
  expect(circleFace("confirm", "listening", false)).toBe("listening");
});

test("a wait keeps the face it started with until the thinking face takes over", () => {
  // 「이걸로 할게요」 or 「다른 걸로요」: Jake's face must not turn into Ryan's for the first moment of the wait
  expect(circleFace("working", "jake", true)).toBe("jake");
  expect(circleFace("working", "listening", true)).toBe("listening");
});

const home = {
  front: "/assets/ryan-front.png",
  listening: "/assets/ryan-listening.png",
  jake: "/assets/jake-front.png",
  thinking: { jake: ["/j1.png", "/j2.png"], ryan: ["/r1.png", "/r2.png"] },
};

test("the pictures shown later are loaded as soon as /home is back", () => {
  // the home screen's own picture is on screen already; the others would first show as an empty circle
  expect(laterPictures(home)).toEqual(["/assets/ryan-listening.png", "/assets/jake-front.png", "/j1.png", "/j2.png", "/r1.png", "/r2.png"]);
});

test("an older server's missing pictures are skipped", () => {
  expect(laterPictures({ front: "/f.png", listening: "/l.png" } as never)).toEqual(["/l.png"]);
});

test("Sohee's thinking faces, face and whisper face are loaded; an older server has none", () => {
  const withSohee = {
    ...home,
    thinking: { ...home.thinking, sohee: ["/s1.png", "/s2.png"] },
    sohee: { face: "/sf.png", whisper: "/sw.png" },
  };
  expect(laterPictures(withSohee)).toEqual([...laterPictures(home), "/s1.png", "/s2.png", "/sf.png", "/sw.png"]);
});
