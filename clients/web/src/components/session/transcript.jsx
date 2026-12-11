import SharedTranscript from "@calc-translation/ui/components/session/transcript";
import { useDisplayMode } from "../../context/display-mode";

export default function Transcript(props) {
  const { displayMode } = useDisplayMode();
  return <SharedTranscript {...props} displayMode={displayMode} />;
}
