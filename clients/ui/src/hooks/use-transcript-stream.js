import { useState, useEffect, useRef } from "react";
import { mergeTranscript } from "../lib/merge-transcript.js";

/**
 * A custom hook to manage a WebSocket connection for live transcripts.
 * @param {string} wsUrl The WebSocket URL to connect to.
 * @param {string} sessionId The session ID (used for dependencies).
 * @param {function} onUnauthorized Callback to trigger when auth fails (403/1008).
 * @returns {{
 * transcripts: Array<Object>;
 * isDownloadable: boolean;
 * }}
 */
export function useTranscriptStream(wsUrl, sessionId, onUnauthorized, { logger, paused = false }) {
  const [transcripts, setTranscripts] = useState([]);
  const [isDownloadable, setIsDownloadable] = useState(false);
  const [isBackfilling, setIsBackfilling] = useState(false);
  const [sessionStatus, setSessionStatus] = useState("connecting");
  const [isSharedTwoWayMode, setIsSharedTwoWayMode] = useState(false);
  const [isStopped, setIsStopped] = useState(false);

  const ws = useRef(null);

  useEffect(() => {
    if (!wsUrl || isStopped || paused) return;

    let reconnectTimeoutId;

    function connect() {
      if (isStopped || paused || !wsUrl) return;

      if (typeof wsUrl !== "string") {
        return;
      }
      if (ws.current && ws.current.readyState !== WebSocket.CLOSED) {
        ws.current.onclose = null;
        ws.current.close();
      }

      setTranscripts([]);
      setSessionStatus("connecting");
      logger.info("Transcript Stream: Opening viewer websocket", {
        sessionId,
      });
      ws.current = new WebSocket(wsUrl);

      ws.current.onclose = (event) => {
        const code = event.code;
        logger.info("Transcript Stream: Websocket closed", {
          sessionId,
          code,
          reason: event.reason || null,
        });

        if (code === 1008 || code === 403 || code === 1006) {
          logger.warn("Transcript Stream: Authorization failed", { sessionId, code });
          setIsStopped(true);
          if (onUnauthorized) onUnauthorized();
          return;
        }

        if (code === 4004) {
          logger.warn("Transcript Stream: Session not found, marking downloadable", {
            sessionId,
            code,
          });
          setIsDownloadable(true);
          return;
        }

        if (code === 4001 || code === 4008) {
          logger.error("Transcript Stream: Permanent websocket failure", {
            sessionId,
            code,
            reason: event.reason || null,
          });
          return;
        }

        if (code === 1000) {
          logger.info("Transcript Stream: Websocket closed normally", { sessionId });
          return;
        }

        logger.warn("Transcript Stream: Reconnecting websocket after disconnect", {
          sessionId,
          code,
        });
        reconnectTimeoutId = setTimeout(connect, 3000);
      };

      ws.current.onerror = (error) => {
        logger.error("Transcript Stream: Websocket error", { sessionId, error });
        ws.current.close();
      };

      ws.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          if (data.type === "status") {
            logger.info("Transcript Stream: Received session status update", {
              sessionId,
              status: data.status,
              sharedTwoWayMode:
                typeof data.shared_two_way_mode === "boolean"
                  ? data.shared_two_way_mode
                  : null,
            });
            setSessionStatus(data.status);
            if (typeof data.shared_two_way_mode === "boolean") {
              setIsSharedTwoWayMode(data.shared_two_way_mode);
            }
            return;
          }

          if (data.type === "session_start") {
            logger.info("Transcript Stream: Session start received", { sessionId });
            setSessionStatus("active");
            return;
          }

          if (data.type === "session_end") {
            logger.info("Transcript Stream: Session end received", { sessionId });
            setIsDownloadable(true);
            return;
          }

          if (data.type === "backfill_start") {
            logger.info("Transcript Stream: Backfill started", { sessionId });
            setIsBackfilling(true);
            return;
          }
          if (data.type === "backfill_end") {
            logger.info("Transcript Stream: Backfill ended", { sessionId });
            setIsBackfilling(false);
            return;
          }

          if (!data.message_id || !data.type) return;

          setTranscripts((current) => mergeTranscript(current, data));
        } catch (error) {
          logger.error("Transcript Stream: Failed to parse websocket message", error);
        }
      };
    }

    connect();

    return () => {
      clearTimeout(reconnectTimeoutId);
      if (ws.current) {
        ws.current.onclose = null;
        ws.current.close();
      }
      logger.info("Transcript Stream: Cleaned up viewer websocket", { sessionId });
    };
  }, [wsUrl, sessionId, onUnauthorized, isStopped, logger, paused]);

  return {
    transcripts,
    isDownloadable,
    isBackfilling,
    sessionStatus,
    isSharedTwoWayMode,
  };
}
