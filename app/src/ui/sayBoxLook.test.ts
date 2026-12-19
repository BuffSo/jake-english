import lineUser from "../../../contract/line-user.json";
import type { ThreeLine } from "../api/types";
import { sayBoxLook } from "./sayBoxLook";

const three = lineUser.three as ThreeLine;
const base = { current: true, open: false, three: undefined, notesOpen: false, saved: false };

test("the box of my turn has its buttons out and no small star", () => {
  expect(sayBoxLook(base)).toEqual({ buttons: true, notes: "closed", starMark: false });
  expect(sayBoxLook({ ...base, saved: true }).starMark).toBe(false); // its 「★ 모아 둠」 says it
});

test("the reading notes open in the text's place, with a note while they are made", () => {
  expect(sayBoxLook({ ...base, three, notesOpen: true }).notes).toBe("open");
  expect(sayBoxLook({ ...base, three: "loading", notesOpen: true }).notes).toBe("loading");
  // asked this moment: the request goes out with the same tap
  expect(sayBoxLook({ ...base, notesOpen: true }).notes).toBe("loading");
  expect(sayBoxLook({ ...base, three, notesOpen: false }).notes).toBe("closed");
});

test("a past box shows its sentence only, with ★ when saved, until a tap opens it", () => {
  const past = { ...base, current: false };
  expect(sayBoxLook(past)).toEqual({ buttons: false, notes: "closed", starMark: false });
  expect(sayBoxLook({ ...past, saved: true, three, notesOpen: true })).toEqual({ buttons: false, notes: "closed", starMark: true });
  expect(sayBoxLook({ ...past, open: true, saved: true, three, notesOpen: true })).toEqual({
    buttons: true,
    notes: "open",
    starMark: false,
  });
});
