import { useEffect, useState } from "react";
import log from "electron-log/renderer";
import { useTranscriptStream as useSharedTranscriptStream } from "@calc-translation/ui/hooks/use-transcript-stream";

export function useTranscriptStream(wsUrl, sessionId, onUnauthorized) {
  const [isOverlayOpen, setIsOverlayOpen] = useState(false);
  useEffect(() => window.electron?.onOverlayStateChanged?.(({ isOpen }) => {
    setIsOverlayOpen(isOpen);
  }), []);

  return useSharedTranscriptStream(wsUrl, sessionId, onUnauthorized, {
    logger: log,
    paused: isOverlayOpen,
  });
}
