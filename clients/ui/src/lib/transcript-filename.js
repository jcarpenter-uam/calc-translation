export function transcriptFilename(disposition, language) {
  const fallback = `meeting_transcript_${language}.vtt`;
  const match = disposition?.match(/filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/i);
  if (!match) return fallback;
  try {
    return decodeURIComponent(match[1] || match[2]) || fallback;
  } catch {
    return fallback;
  }
}
