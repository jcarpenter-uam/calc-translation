import { strict as assert } from "node:assert";
import { test } from "node:test";
import { mergeTranscript } from "../src/lib/merge-transcript.js";
import { transcriptFilename } from "../src/lib/transcript-filename.js";

test("live partials, replay and finals merge by caption ID in utterance order", () => {
  const first = mergeTranscript([], {
    message_id: "10_en", type: "partial", speaker: "Speaker", transcription: "hel",
  });
  const replayed = mergeTranscript(first, {
    message_id: "2_en", type: "final", isfinalize: true, is_backfill: true,
    transcription: "Earlier caption",
  });
  const finished = mergeTranscript(replayed, {
    message_id: "10_en", type: "final", isfinalize: true, transcription: "hello",
    translation: "hola",
  });

  assert.deepEqual(finished.map(({ id }) => id), ["2_en", "10_en"]);
  assert.equal(finished[0].isBackfill, true);
  assert.equal(finished[1].isFinalized, true);
  assert.equal(finished[1].speaker, "Speaker");
  assert.equal(finished[1].translation, "hola");
  assert.equal(first[0].transcription, "hel");
});

test("VTT download names accept the server's plain and encoded names", () => {
  assert.equal(transcriptFilename('attachment; filename="captions.vtt"', "en"), "captions.vtt");
  assert.equal(transcriptFilename("attachment; filename*=UTF-8''meeting%20notes.vtt", "en"), "meeting notes.vtt");
  assert.equal(transcriptFilename(null, "id"), "meeting_transcript_id.vtt");
  assert.equal(transcriptFilename("attachment; filename*=UTF-8''bad%zz.vtt", "id"), "meeting_transcript_id.vtt");
});
