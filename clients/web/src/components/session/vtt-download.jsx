import DownloadVtt from "@calc-translation/ui/components/session/vtt-download";
import { useLanguage } from "../../context/language.jsx";
import { clientLogger } from "../../lib/client-logger.js";

async function requestVtt({ integration, sessionId, token, language }) {
  const encodedSessionId = encodeURIComponent(sessionId);
  const query = new URLSearchParams({ token, language });
  const response = await fetch(`/api/session/${integration}/${encodedSessionId}/download/vtt?${query}`);
  if (!response.ok) throw new Error(`Transcript download failed (${response.status})`);
  return { blob: await response.blob(), disposition: response.headers.get("content-disposition") };
}

export default function DownloadVttButton(props) {
  const { targetLanguage } = useLanguage();
  return <DownloadVtt {...props} language={targetLanguage} requestVtt={requestVtt} logger={clientLogger} />;
}
