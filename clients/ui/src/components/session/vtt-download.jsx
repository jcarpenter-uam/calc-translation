import { useState } from "react";
import { useTranslation } from "react-i18next";
import { transcriptFilename } from "../../lib/transcript-filename.js";

function DownloadVttButton({ isDownloadable, integration, sessionId, token, language, requestVtt, logger, onError }) {
  const [isLoading, setIsLoading] = useState(false);
  const { t } = useTranslation();

  const handleDownload = async () => {
    if (isLoading || !isDownloadable || !integration || !sessionId) return;

    setIsLoading(true);
    const context = { integration, sessionId, language };
    logger.info("Transcript Download: Starting VTT download", context);
    try {
      const { blob, disposition } = await requestVtt({ ...context, token });
      const fileName = transcriptFilename(disposition, language);
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      try {
        link.href = blobUrl;
        link.download = fileName;
        document.body.appendChild(link);
        link.click();
      } finally {
        link.remove();
        URL.revokeObjectURL(blobUrl);
      }
      logger.info("Transcript Download: Completed VTT download", { ...context, fileName });
    } catch (error) {
      // Do not log a failed fetch URL, which can contain the session token.
      logger.error("Transcript Download: Download failed", { ...context, name: error?.name });
      onError?.(error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <button
      onClick={handleDownload}
      disabled={isLoading || !isDownloadable}
      className={`
        px-3 py-2 text-xs font-medium rounded-md shadow-sm
        focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 dark:focus:ring-offset-zinc-900
        transition-colors cursor-pointer
        ${
          isLoading
            ? "bg-green-500 text-white opacity-75 cursor-wait"
            : "bg-green-600 text-white hover:bg-green-700"
        }
      `}
    >
      {isLoading ? t("downloading") : t("download_transcript")}
    </button>
  );
}

export default DownloadVttButton;
