import log from "electron-log/renderer";
import DownloadVtt from "@calc-translation/ui/components/session/vtt-download";
import { useLanguage } from "../../context/language.jsx";

async function requestVtt(payload) {
  const response = await window.electron.downloadVtt(payload);
  if (response.status !== "ok") {
    throw new Error(response.message || "Download failed in main process");
  }
  const header = response.headers?.["content-disposition"];
  return {
    blob: new Blob([response.data], { type: "text/vtt" }),
    disposition: Array.isArray(header) ? header[0] : header,
  };
}

export default function DownloadVttButton(props) {
  const { targetLanguage } = useLanguage();
  return (
    <DownloadVtt {...props} language={targetLanguage} requestVtt={requestVtt} logger={log}
      onError={(error) => alert(`Download Error: ${error.message}`)} />
  );
}
