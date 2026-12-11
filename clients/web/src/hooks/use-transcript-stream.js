import { useTranscriptStream as useSharedTranscriptStream } from "@calc-translation/ui/hooks/use-transcript-stream";
import { clientLogger } from "../lib/client-logger.js";

export function useTranscriptStream(wsUrl, sessionId, onUnauthorized) {
  return useSharedTranscriptStream(wsUrl, sessionId, onUnauthorized, { logger: clientLogger });
}
