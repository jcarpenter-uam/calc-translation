/** Merge live and replayed captions without changing arrival semantics. */
export function mergeTranscript(prevTranscripts, data) {
  const newTranscripts = [...prevTranscripts];
  const existingIndex = newTranscripts.findIndex(
    (t) => t.id === data.message_id,
  );

  if (existingIndex === -1) {
    const newTranscript = {
      id: data.message_id,
      speaker: data.speaker,
      translation: data.translation,
      transcription: data.transcription,
      source_language: data.source_language,
      target_language: data.target_language,
      isFinalized: data.isfinalize,
      type: data.type,
      isBackfill: data.is_backfill || false,
    };
    newTranscripts.push(newTranscript);
  } else {
    const originalTranscript = newTranscripts[existingIndex];
    const updatedTranscript = {
      ...originalTranscript,
      transcription: data.transcription,
      translation: data.translation,
      source_language: data.source_language,
      target_language: data.target_language,
      isFinalized: data.isfinalize,
      type: data.type,
    };
    newTranscripts[existingIndex] = updatedTranscript;
  }

  newTranscripts.sort((a, b) => {
    const numA = parseInt(a.id.split("_")[0], 10) || 0;
    const numB = parseInt(b.id.split("_")[0], 10) || 0;
    return numA - numB;
  });

  return newTranscripts;
}
